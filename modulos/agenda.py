"""Agenda: "¿qué tengo mañana?" y "apunta al dentista el viernes a las 10".

Funciona sola (guarda en datos/agenda.json) y, si Google Calendar está autorizado, además
crea los eventos allí y lee los que ya tengas.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta

from config import settings
from modulos import diagnostico
from modulos.texto import normalizar

ARCHIVO = settings.CARPETA_DATOS / "agenda.json"

_DIAS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
_MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6,
          "julio": 7, "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10,
          "noviembre": 11, "diciembre": 12}
_ETIQUETAS = ["hoy", "mañana", "pasado mañana"]


# ------------------------------------------------------------------ guardar / leer
def _cargar():
    try:
        datos = json.loads(ARCHIVO.read_text(encoding="utf-8"))
        eventos = datos.get("eventos") if isinstance(datos, dict) else None
        return eventos if isinstance(eventos, list) else []
    except Exception:  # noqa: BLE001
        return []


def _guardar(eventos):
    ARCHIVO.parent.mkdir(parents=True, exist_ok=True)
    ARCHIVO.write_text(json.dumps({"eventos": eventos}, ensure_ascii=False, indent=2),
                       encoding="utf-8")


# ------------------------------------------------------------------ entender el cuándo
def cuando(texto, ahora=None):
    """'el viernes a las 10' -> (datetime inicio, datetime fin) o (None, None)."""
    ahora = ahora or datetime.now()
    limpio = normalizar(texto)
    if not limpio:
        return None, None

    # Hora
    hora, minuto = None, 0
    encontrada = (re.search(r"a las (\d{1,2})(?:[:.](\d{2}))?", limpio)
                  or re.search(r"\b(\d{1,2})[:.](\d{2})\b", limpio))
    if encontrada:
        hora = int(encontrada.group(1))
        minuto = int(encontrada.group(2) or 0)
    elif "mediodia" in limpio:
        hora = 12
    elif "medianoche" in limpio:
        hora = 0
    if hora is not None and not (0 <= hora <= 23 and 0 <= minuto <= 59):
        return None, None

    # Día
    dia = ahora.day
    mes = ahora.month
    anio = ahora.year
    dicho_dia = False

    if "pasado manana" in limpio:
        base = ahora + timedelta(days=2)
        dia, mes, anio = base.day, base.month, base.year
        dicho_dia = True
    elif "manana" in limpio:
        base = ahora + timedelta(days=1)
        dia, mes, anio = base.day, base.month, base.year
        dicho_dia = True
    elif "hoy" in limpio:
        dicho_dia = True
    else:
        for indice, nombre in enumerate(_DIAS):
            if nombre in limpio:
                dias = (indice - ahora.weekday()) % 7 or 7
                base = ahora + timedelta(days=dias)
                dia, mes, anio = base.day, base.month, base.year
                dicho_dia = True
                break

        if not dicho_dia:
            con_mes = re.search(r"(\d{1,2}) de (" + "|".join(_MESES) + ")", limpio)
            con_barra = re.search(r"\b(\d{1,2})/(\d{1,2})\b", limpio)
            if con_mes:
                dia, mes = int(con_mes.group(1)), _MESES[con_mes.group(2)]
                dicho_dia = True
            elif con_barra:
                dia, mes = int(con_barra.group(1)), int(con_barra.group(2))
                dicho_dia = True

    if not dicho_dia and hora is None:
        return None, None  # ni día ni hora: no sé cuándo

    if hora is None:
        hora = 9  # sin hora: a las 9 de la mañana

    try:
        inicio = datetime(anio, mes, dia, hora, minuto)
    except ValueError:
        return None, None

    # Si se quedó en el pasado (y no dijo fecha), pasa al día siguiente.
    if inicio < ahora and not dicho_dia:
        inicio += timedelta(days=1)
    elif inicio < ahora - timedelta(minutes=5) and dicho_dia:
        # "hoy a las 10" dicho a las 18: se mantiene (el usuario sabrá), no se cambia.
        pass

    return inicio, inicio + timedelta(hours=1)


def _dia_pedido(texto, ahora=None):
    """Rango (inicio, fin) del día que pregunta: hoy, mañana, un día de la semana..."""
    ahora = ahora or datetime.now()
    limpio = normalizar(texto)

    base = ahora
    if "pasado manana" in limpio:
        base = ahora + timedelta(days=2)
    elif "manana" in limpio:
        base = ahora + timedelta(days=1)
    else:
        for indice, nombre in enumerate(_DIAS):
            if nombre in limpio:
                base = ahora + timedelta(days=(indice - ahora.weekday()) % 7 or 7)
                break

    inicio = base.replace(hour=0, minute=0, second=0, microsecond=0)
    return inicio, inicio + timedelta(days=1)


def _etiqueta(inicio, ahora=None):
    ahora = ahora or datetime.now()
    diferencia = (inicio.date() - ahora.date()).days
    if 0 <= diferencia < len(_ETIQUETAS):
        return _ETIQUETAS[diferencia]
    return f"el {_DIAS[inicio.weekday()]} {inicio.strftime('%d/%m')}"


# ------------------------------------------------------------------ acciones
def anotar(titulo, cuando_texto):
    """Apunta un evento (y lo manda a Google si está conectado)."""
    titulo = (titulo or "").strip()
    if not titulo:
        return "¿Qué quieres que apunte?"

    inicio, fin = cuando(cuando_texto)
    if inicio is None:
        return "No he entendido cuándo. Prueba: «mañana a las 10» o «el viernes a las 17:30»."

    eventos = _cargar()
    evento = {
        "id": datetime.now().strftime("%Y%m%d%H%M%S%f"),
        "titulo": titulo[:200],
        "inicio": inicio.isoformat(timespec="minutes"),
        "fin": fin.isoformat(timespec="minutes"),
        "google_id": None,
        "creado": datetime.now().isoformat(timespec="seconds"),
    }
    eventos.append(evento)
    _guardar(eventos)
    diagnostico.anotar(f"agenda: {titulo} {evento['inicio']}")

    cuando_dicho = f"{_etiqueta(inicio)} a las {inicio.strftime('%H:%M')}"
    enviado = False
    try:
        from modulos import google_calendar
        if google_calendar.configurado() and google_calendar.autorizado():
            identificador = google_calendar.crear_evento(titulo, inicio, fin)
            if identificador:
                evento["google_id"] = identificador
                _guardar(eventos)
                enviado = True
    except Exception as e:  # noqa: BLE001
        print(f"[agenda] no pude mandarlo a Google: {e}")

    if enviado:
        return f"Apuntado: {titulo}, {cuando_dicho}. También en tu Google Calendar."
    if _hay_google_sin_autorizar():
        return f"Apuntado: {titulo}, {cuando_dicho}. (Para que aparezca en Google, autorízalo una vez.)"
    return f"Apuntado: {titulo}, {cuando_dicho}."


def _hay_google_sin_autorizar():
    try:
        from modulos import google_calendar
        return google_calendar.configurado() and not google_calendar.autorizado()
    except Exception:  # noqa: BLE001
        return False


def _planes(texto="", maximo=15):
    """Eventos del día pedido, ordenados y sin repetidos: [(datetime, título)]."""
    inicio_dia, fin_dia = _dia_pedido(texto)

    planes = []
    for evento in _cargar():
        try:
            comienzo = datetime.fromisoformat(evento["inicio"])
        except Exception:  # noqa: BLE001
            continue
        if inicio_dia <= comienzo < fin_dia:
            planes.append((comienzo, evento.get("titulo", "(sin título)")))

    try:
        from modulos import google_calendar
        if google_calendar.configurado() and google_calendar.autorizado():
            for evento in google_calendar.listar_eventos(inicio_dia, fin_dia, maximo=maximo):
                comienzo = (evento.get("start") or {}).get("dateTime")
                if not comienzo:
                    continue
                try:
                    momento = datetime.fromisoformat(comienzo).replace(tzinfo=None)
                except Exception:  # noqa: BLE001
                    continue
                planes.append((momento, evento.get("summary") or "(sin título)"))
    except Exception as e:  # noqa: BLE001
        print(f"[agenda] no pude leer Google: {e}")

    planes.sort(key=lambda par: par[0])
    limpios = []
    vistos = set()
    for momento, titulo in planes:
        clave = (momento.strftime("%H:%M"), titulo.lower())
        if clave in vistos:
            continue
        vistos.add(clave)
        limpios.append((momento, titulo))
    return limpios


def planes_del_dia(texto="hoy"):
    """['10:00 dentista', '17:30 gimnasio'] para poder usarlo en el briefing."""
    return [f"{momento.strftime('%H:%M')} {titulo}" for momento, titulo in _planes(texto)]


def que_tengo(texto=""):
    """Qué hay apuntado ese día (local + Google)."""
    inicio_dia, fin_dia = _dia_pedido(texto)
    etiqueta = _etiqueta(inicio_dia)
    planes = _planes(texto)

    if not planes:
        return f"No tienes nada apuntado {etiqueta}."

    trozos = [f"{momento.strftime('%H:%M')} {titulo}" for momento, titulo in planes]
    return f"{etiqueta.capitalize()} tienes: " + "; ".join(trozos[:10]) + "."


def sincronizar():
    """Manda a Google los eventos locales que aún no están allí."""
    eventos = _cargar()
    pendientes = [e for e in eventos if not e.get("google_id")]
    if not pendientes:
        return "Todo lo de la agenda ya está en Google."

    try:
        from modulos import google_calendar
        if not google_calendar.autorizado():
            return "Google Calendar no está autorizado todavía."
    except Exception:  # noqa: BLE001
        return "No puedo usar Google Calendar."

    enviados = 0
    for evento in pendientes:
        try:
            inicio = datetime.fromisoformat(evento["inicio"])
            fin = datetime.fromisoformat(evento.get("fin") or evento["inicio"])
        except Exception:  # noqa: BLE001
            continue
        identificador = google_calendar.crear_evento(evento.get("titulo", ""), inicio, fin)
        if identificador:
            evento["google_id"] = identificador
            enviados += 1

    if enviados:
        _guardar(eventos)
    return f"He mandado {enviados} evento(s) a Google Calendar."
