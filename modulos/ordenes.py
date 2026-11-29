"""Órdenes personalizadas: «cuando diga modo trabajo, abre Chrome y Discord».

Se guardan en datos/ordenes.json y se ejecutan de golpe, por voz o por Telegram.
"""
from __future__ import annotations

import json
import re
import threading

from config import settings

ARCHIVO = settings.CARPETA_DATOS / "ordenes.json"
_lock = threading.Lock()

# Cómo se puede pedir que aprenda una orden nueva.
_FORMAS = re.compile(
    r"(?:cuando|si)\s+(?:te\s+)?(?:diga|digo|le\s+diga)\s+(?P<nombre>.+?)\s*[:,]\s*(?P<hacer>.+)",
    re.IGNORECASE | re.DOTALL,
)


def _normalizar(texto):
    from modulos.texto import normalizar
    return " ".join(normalizar(texto or "").split())


def _limpiar_nombre(nombre):
    limpio = (nombre or "").strip().strip("«»\"'“”").strip()
    limpio = re.sub(r"^(que|el|la)\s+", "", limpio, flags=re.IGNORECASE)
    return limpio


def _cargar():
    try:
        datos = json.loads(ARCHIVO.read_text(encoding="utf-8"))
        return datos if isinstance(datos, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _guardar(datos):
    try:
        ARCHIVO.parent.mkdir(parents=True, exist_ok=True)
        ARCHIVO.write_text(json.dumps(datos, ensure_ascii=False, indent=2),
                           encoding="utf-8")
        return True
    except Exception as e:  # noqa: BLE001
        print(f"[órdenes] no pude guardar: {e}")
        return False


def _separar_acciones(texto):
    """'abre chrome, discord y spotify' -> ['abre chrome', 'discord', 'spotify']."""
    trozos = re.split(r"\s*(?:,|;|\by\s+|\+|\bluego\b|\bdespués\b|\bdespues\b)\s*",
                      texto or "", flags=re.IGNORECASE)
    return [t.strip(" .") for t in trozos if t and t.strip(" .")]


_VERBOS = re.compile(
    r"\b(abre|abrir|abreme|cierra|cerrar|pon|pausa|reproduce|sube|baja|apaga|enciende|busca)\b",
    re.IGNORECASE)


def interpretar_acciones(texto):
    """Convierte la frase en una lista de acciones del cerebro."""
    from modulos import cerebro

    acciones = []
    ultimo_abrir = None
    for trozo in _separar_acciones(texto):
        if not trozo:
            continue

        # "abre chrome, discord y spotify": los trozos siguientes son más apps
        if ultimo_abrir and len(trozo.split()) <= 4 and not _VERBOS.search(trozo):
            acciones.append({"accion": "abrir_app", "parametro": trozo})
            continue

        interpretada = cerebro.interpretar_orden(trozo)
        tipo = (interpretada or {}).get("accion", "")
        if tipo in ("desconocido", "ignorar", ""):
            continue
        acciones.append(dict(interpretada))
        ultimo_abrir = trozo if tipo == "abrir_app" else None
    return acciones


def aprender(frase):
    """Crea o actualiza una orden a partir de «cuando diga X, haz Y»."""
    coincidencia = _FORMAS.search(frase or "")
    if not coincidencia:
        return ("Para enseñarme una orden dime: «cuando diga modo trabajo, "
                "abre Chrome y Discord».")

    nombre = _limpiar_nombre(coincidencia.group("nombre"))
    hacer = coincidencia.group("hacer").strip()
    if not nombre or not hacer:
        return "No he entendido el nombre o lo que tiene que hacer."

    acciones = interpretar_acciones(hacer)
    if not acciones:
        return f"No he sabido qué hacer con «{hacer}»."

    clave = _normalizar(nombre)
    orden = {"nombre": nombre, "acciones": acciones}
    with _lock:
        datos = _cargar()
        datos[clave] = orden
        _guardar(datos)

    resumen = ", ".join(_describir(a) for a in acciones[:4])
    return f"Orden «{nombre}» guardada: {resumen}."


def _describir(accion):
    tipo = accion.get("accion", "")
    parametro = accion.get("parametro", "")
    return f"{tipo}: {parametro}".strip(": ")


def listar():
    with _lock:
        datos = _cargar()
    if not datos:
        return "No tienes ninguna orden propia todavía."
    nombres = [orden.get("nombre", clave) for clave, orden in sorted(datos.items())]
    return "Tus órdenes: " + ", ".join(nombres[:12]) + "."


def borrar(nombre):
    clave = _normalizar(nombre)
    with _lock:
        datos = _cargar()
        if clave not in datos:
            return f"No tengo ninguna orden que se llame «{nombre}»."
        quitada = datos.pop(clave).get("nombre", clave)
        _guardar(datos)
    return f"Orden «{quitada}» borrada."


def coincide(texto):
    """Devuelve la orden si lo dicho coincide con su nombre (o lo contiene)."""
    limpio = _normalizar(texto)
    if not limpio:
        return None
    with _lock:
        datos = _cargar()
    mejor, largo = None, 0
    for clave, orden in datos.items():
        if not clave:
            continue
        if clave == limpio or f" {clave} " in f" {limpio} ":
            if len(clave) > largo:
                mejor, largo = orden, len(clave)
    return mejor


def ejecutar(orden):
    """Ejecuta todas sus acciones y devuelve un resumen corto."""
    from modulos import cerebro

    respuestas = []
    anterior = getattr(cerebro, "_responder", None)
    cerebro._responder = respuestas.append
    try:
        for accion in orden.get("acciones") or []:
            try:
                cerebro.ejecutar_accion(dict(accion), confirmado=True)
            except Exception as e:  # noqa: BLE001
                print(f"[órdenes] falló {accion}: {e}")
    finally:
        # Siempre se devuelve como estaba: si no, por voz Jarvis se quedaría mudo.
        cerebro._responder = anterior

    return _resumen(orden, respuestas)


def _resumen(orden, respuestas):
    limpio = [r.strip().rstrip(".") for r in respuestas if r and r.strip()]
    if limpio:
        texto = "; ".join(limpio[:4])
        return f"{texto}."
    return f"{orden.get('nombre', 'Orden').capitalize()}: hecho."


def ejecutar_por_nombre(texto):
    """Atajo: si lo dicho es una orden guardada, la ejecuta. Devuelve el texto o None."""
    orden = coincide(texto)
    if not orden:
        return None
    return ejecutar(orden)


def ejecutar_accion(tipo, parametro=""):
    if tipo in ("crear_orden", "aprender_orden"):
        return aprender(parametro)
    if tipo in ("listar_ordenes", "mis_ordenes"):
        return listar()
    if tipo in ("borrar_orden", "olvidar_orden"):
        return borrar(parametro)
    if tipo in ("usar_orden", "ejecutar_orden"):
        orden = coincide(parametro)
        return ejecutar(orden) if orden else f"No tengo ninguna orden «{parametro}»."
    return None
