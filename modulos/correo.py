"""Correo: resumen de los no leídos y búsqueda, por IMAP (sin dependencias nuevas).

Solo LEE: usa ``BODY.PEEK`` para no marcar nada como leído sin querer.
Se configura en el .env con EMAIL_DIRECCION y EMAIL_APP_PASSWORD (contraseña de
aplicación de Gmail, no la normal).
"""
from __future__ import annotations

import email
import imaplib
import os
import re
import unicodedata
from datetime import datetime
from email.header import decode_header
from email.utils import parsedate_to_datetime

from config import settings
from modulos import diagnostico

TIMEOUT = 15


def direccion():
    return (os.getenv("EMAIL_DIRECCION") or "").strip()


def clave():
    return (os.getenv("EMAIL_APP_PASSWORD") or "").replace(" ", "").strip()


def servidor():
    return (os.getenv("EMAIL_IMAP") or getattr(settings, "CORREO_IMAP", "imap.gmail.com")).strip()


def configurado():
    return bool(getattr(settings, "CORREO_ACTIVADO", True) and direccion() and clave())


def _decodificar(valor):
    """Cabecera MIME -> texto normal (con tildes)."""
    if not valor:
        return ""
    trozos = []
    for texto, codificacion in decode_header(str(valor)):
        if isinstance(texto, bytes):
            try:
                trozos.append(texto.decode(codificacion or "utf-8", errors="replace"))
            except LookupError:
                trozos.append(texto.decode("utf-8", errors="replace"))
        else:
            trozos.append(texto)
    return unicodedata.normalize("NFC", re.sub(r"\s+", " ", "".join(trozos)).strip())


def _remitente(cabecera):
    """'Ana Pérez <ana@x.com>' -> 'Ana Pérez'."""
    nombre = re.sub(r"<[^>]+>", "", str(cabecera or "")).strip().strip('"')
    return nombre or _decodificar(cabecera)


def _fecha(cabecera):
    try:
        return parsedate_to_datetime(str(cabecera))
    except Exception:  # noqa: BLE001
        return None


def _importante(de, asunto):
    vip = [str(v).lower() for v in getattr(settings, "CORREO_VIP", ()) or ()]
    claves = [str(c).lower() for c in getattr(settings, "CORREO_ASUNTOS_IMPORTANTES", ()) or ()]
    texto = f"{de} {asunto}".lower()
    if vip and any(v in texto for v in vip):
        return True
    return any(clave in texto for clave in claves)


def _conectar():
    conexion = imaplib.IMAP4_SSL(servidor(), 993, timeout=TIMEOUT)
    conexion.login(direccion(), clave())
    return conexion


def _ids_no_leidos(conexion, limite):
    carpeta = getattr(settings, "CORREO_CARPETA", "INBOX")
    conexion.select(carpeta, readonly=True)  # readonly: no cambia nada
    estado, datos = conexion.search(None, "UNSEEN")
    if estado != "OK" or not datos or not datos[0]:
        return []
    identificadores = datos[0].split()
    return identificadores[-limite:]


def _leer_cabeceras(conexion, identificador):
    estado, partes = conexion.fetch(
        identificador, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])")
    if estado != "OK" or not partes:
        return None
    crudo = b""
    for parte in partes:
        if isinstance(parte, tuple) and len(parte) > 1:
            crudo = parte[1]
            break
    if not crudo:
        return None
    mensaje = email.message_from_bytes(crudo)
    de = _remitente(mensaje.get("From"))
    asunto = _decodificar(mensaje.get("Subject")) or "(sin asunto)"
    fecha = _fecha(mensaje.get("Date"))
    return {"de": de, "asunto": asunto, "fecha": fecha,
            "importante": _importante(de, asunto)}


def no_leidos(limite=None):
    """Lista de correos sin leer (los más recientes). [] si no se puede."""
    if not configurado():
        return []
    limite = int(limite or getattr(settings, "CORREO_MAXIMO", 6))
    conexion = None
    try:
        conexion = _conectar()
        correos = []
        for identificador in _ids_no_leidos(conexion, limite):
            datos = _leer_cabeceras(conexion, identificador)
            if datos:
                correos.append(datos)
        correos.reverse()  # el más reciente primero
        return correos
    except Exception as e:  # noqa: BLE001
        print(f"[correo] no pude leer el correo: {e}")
        try:
            diagnostico.anotar(f"correo: {e}")
        except Exception:  # noqa: BLE001
            pass
        return []
    finally:
        if conexion is not None:
            try:
                conexion.logout()
            except Exception:  # noqa: BLE001
                pass


def _cuantos_sin_leer():
    """Número total de no leídos (para el resumen). None si no se puede."""
    if not configurado():
        return None
    conexion = None
    try:
        conexion = _conectar()
        carpeta = getattr(settings, "CORREO_CARPETA", "INBOX")
        conexion.select(carpeta, readonly=True)
        estado, datos = conexion.search(None, "UNSEEN")
        if estado != "OK" or not datos or not datos[0]:
            return 0
        return len(datos[0].split())
    except Exception:  # noqa: BLE001
        return None
    finally:
        if conexion is not None:
            try:
                conexion.logout()
            except Exception:  # noqa: BLE001
                pass


def resumen(limite=None):
    """Frase con los correos sin leer, destacando los importantes."""
    if not configurado():
        return ("El correo no está configurado. Añade EMAIL_DIRECCION y "
                "EMAIL_APP_PASSWORD al .env (contraseña de aplicación).")

    correos = no_leidos(limite)
    total = _cuantos_sin_leer()

    if not correos:
        if total == 0:
            return "No tienes ningún correo sin leer."
        return "No he podido leer la bandeja de entrada ahora mismo."

    importantes = [c for c in correos if c["importante"]]
    partes = [f"Tienes {total if total is not None else len(correos)} correos sin leer."]
    if importantes:
        partes.append("Importantes: " + "; ".join(
            f"{c['de']}, {c['asunto']}" for c in importantes[:3]) + ".")
    resto = [c for c in correos if not c["importante"]][:max(0, 3 - len(importantes))]
    if resto:
        partes.append("Otros: " + "; ".join(f"{c['de']}, {c['asunto']}" for c in resto) + ".")
    return " ".join(partes)


def buscar(texto, limite=5):
    """Busca correos por asunto o remitente (sin leer el cuerpo)."""
    if not configurado():
        return "El correo no está configurado todavía."
    consulta = (texto or "").strip()
    if not consulta:
        return "¿Qué correo busco?"

    conexion = None
    try:
        conexion = _conectar()
        conexion.select(getattr(settings, "CORREO_CARPETA", "INBOX"), readonly=True)
        encontrados = {}
        for campo in ("SUBJECT", "FROM"):
            try:
                estado, datos = conexion.search(None, campo, f'"{consulta}"')
            except Exception:  # noqa: BLE001
                continue
            if estado == "OK" and datos and datos[0]:
                for identificador in datos[0].split()[-limite:]:
                    encontrados[identificador] = True
        if not encontrados:
            return f"No encuentro correos de «{consulta}»."

        correos = []
        for identificador in list(encontrados)[-limite:]:
            datos = _leer_cabeceras(conexion, identificador)
            if datos:
                correos.append(datos)
        return "Encontrados: " + "; ".join(
            f"{c['de']}, {c['asunto']} ({c['fecha']:%d/%m})" if c["fecha"]
            else f"{c['de']}, {c['asunto']}" for c in correos)
    except Exception as e:  # noqa: BLE001
        print(f"[correo] búsqueda fallida: {e}")
        return "No he podido buscar en el correo."
    finally:
        if conexion is not None:
            try:
                conexion.logout()
            except Exception:  # noqa: BLE001
                pass


def linea_para_briefing():
    """'Tienes 3 correos sin leer' para el resumen del día (o '')."""
    if not configurado() or not getattr(settings, "CORREO_BRIEFING", True):
        return ""
    total = _cuantos_sin_leer()
    if not total:
        return ""
    return f"{total} correo{'s' if total != 1 else ''} sin leer"


def ejecutar(accion, parametro=""):
    if accion in ("correos", "leer_correos", "resumen_correos"):
        return resumen()
    if accion in ("buscar_correo", "correos_buscar"):
        return buscar(parametro)
    return ""
