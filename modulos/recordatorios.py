"""Recordatorios: "Jarvis, recuérdame sacar la basura en 10 minutos".

Se guardan en datos/recordatorios.json y un hilo los vigila cada 10 segundos. Cuando toca,
avisa hablando (y el orbe pasa a cian mientras habla, como siempre).

Acepta expresiones sencillas de tiempo en español:
    "en 10 minutos", "en media hora", "en 2 horas", "a las 18:30", "mañana a las 7".
"""
from __future__ import annotations

import json
import re
import threading
import time
import unicodedata
import uuid
from datetime import datetime, timedelta

from config import settings

ARCHIVO = settings.ARCHIVO_RECORDATORIOS

_lock = threading.Lock()
_hilo = None
_hablar = None

_NUMEROS = {
    "un": 1, "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6,
    "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13,
    "catorce": 14, "quince": 15, "veinte": 20, "treinta": 30, "cuarenta": 40,
    "cincuenta": 50, "sesenta": 60,
}


# ------------------------------------------------------------------ utilidades
def _normalizar(texto):
    descompuesto = unicodedata.normalize("NFKD", (texto or "").lower())
    return "".join(c for c in descompuesto if not unicodedata.combining(c)).strip()


def _numero(palabra):
    if palabra.isdigit():
        return int(palabra)
    return _NUMEROS.get(palabra)


def _cargar():
    try:
        datos = json.loads(ARCHIVO.read_text(encoding="utf-8"))
        return datos if isinstance(datos, list) else []
    except Exception:
        return []


def _guardar(lista):
    ARCHIVO.parent.mkdir(parents=True, exist_ok=True)
    ARCHIVO.write_text(json.dumps(lista, ensure_ascii=False, indent=2), encoding="utf-8")


def _frase_tiempo(momento):
    """'hoy a las 18:00' / 'mañana a las 07:30' / 'el 05/11 a las 09:00'."""
    hoy = datetime.now().date()
    if momento.date() == hoy:
        return f"hoy a las {momento:%H:%M}"
    if momento.date() == hoy + timedelta(days=1):
        return f"mañana a las {momento:%H:%M}"
    return f"el {momento:%d/%m} a las {momento:%H:%M}"


# ------------------------------------------------------------------ interpretar el tiempo
def _parsear(cuando):
    """Devuelve un datetime, o None si no se entiende la expresión."""
    texto = _normalizar(cuando)
    if not texto:
        return None
    ahora = datetime.now()

    # "en media hora" / "en un cuarto de hora"
    if re.search(r"\b(media hora)\b", texto):
        return ahora + timedelta(minutes=30)
    if re.search(r"\b(cuarto de hora)\b", texto):
        return ahora + timedelta(minutes=15)

    # "en 10 minutos", "dentro de 2 horas", "en 30 segundos"
    m = re.search(r"\b(?:en|dentro de)\s+(\w+)\s*(minutos?|mins?|horas?|h|segundos?|segs?)\b", texto)
    if m:
        cantidad = _numero(m.group(1))
        if cantidad:
            unidad = m.group(2)
            if unidad.startswith("seg"):
                return ahora + timedelta(seconds=cantidad)
            if unidad.startswith("h"):
                return ahora + timedelta(hours=cantidad)
            return ahora + timedelta(minutes=cantidad)

    # "a las 18:30", "a las 7", "mañana a las 9"
    m = re.search(r"\ba las?\s+(\d{1,2})(?:[:.](\d{2}))?", texto)
    if m:
        hora = int(m.group(1))
        minuto = int(m.group(2) or 0)
        if 0 <= hora <= 23 and 0 <= minuto <= 59:
            momento = ahora.replace(hour=hora, minute=minuto, second=0, microsecond=0)
            if "manana" in texto:
                momento += timedelta(days=1)
            elif momento <= ahora:
                momento += timedelta(days=1)  # esa hora ya pasó hoy
            return momento

    return None


# ------------------------------------------------------------------ API pública
def crear(que, cuando):
    """Crea un recordatorio y devuelve la confirmación para decir en voz alta."""
    que = (que or "").strip()
    if not que:
        return "No he entendido qué tengo que recordarte."

    momento = _parsear(cuando)
    aviso = ""
    if momento is None:
        minutos = max(1, int(getattr(settings, "RECORDATORIO_POR_DEFECTO_MIN", 5)))
        momento = datetime.now() + timedelta(minutes=minutos)
        aviso = f" No he entendido la hora, así que te aviso en {minutos} minutos."

    try:
        with _lock:
            lista = _cargar()
            lista.append({
                "id": uuid.uuid4().hex[:8],
                "que": que,
                "cuando": momento.isoformat(timespec="seconds"),
                "creado": datetime.now().isoformat(timespec="seconds"),
            })
            _guardar(lista)
    except Exception as e:  # noqa: BLE001
        print(f"No he podido guardar el recordatorio: {e}")
        return "No he podido guardar el recordatorio."

    return f"Vale, te lo recuerdo {_frase_tiempo(momento)}.{aviso}"


def pendientes():
    """Lista de recordatorios que quedan (ordenados por hora)."""
    try:
        with _lock:
            lista = _cargar()
    except Exception:
        return []
    lista.sort(key=lambda r: r.get("cuando", ""))
    return lista


def descripcion():
    """Frase con los recordatorios pendientes (para decir o mostrar)."""
    lista = pendientes()
    if not lista:
        return "No tienes ningún recordatorio pendiente."
    partes = []
    for recordatorio in lista[:5]:
        try:
            momento = datetime.fromisoformat(recordatorio["cuando"])
            partes.append(f"{recordatorio['que']} {_frase_tiempo(momento)}")
        except Exception:
            continue
    return "Tienes " + ", ".join(partes) + "."


def _recoger_vencidos():
    """Quita de la lista los que ya tocan y los devuelve."""
    ahora = datetime.now()
    vencidos, quedan = [], []
    with _lock:
        for recordatorio in _cargar():
            try:
                momento = datetime.fromisoformat(recordatorio.get("cuando", ""))
            except Exception:
                continue  # entrada rota: se descarta
            (vencidos if momento <= ahora else quedan).append(recordatorio)
        if vencidos:
            _guardar(quedan)
    return vencidos


def _vigilar():
    while True:
        try:
            for recordatorio in _recoger_vencidos():
                mensaje = f"Recordatorio: {recordatorio.get('que', '')}."
                print(f"[recordatorio] {mensaje}")
                try:
                    from modulos import diagnostico
                    diagnostico.anotar(f"recordatorio: {recordatorio.get('que', '')}")
                except Exception:  # noqa: BLE001
                    pass
                if _hablar is not None:
                    try:
                        _hablar(mensaje)
                    except Exception as e:  # noqa: BLE001
                        print(f"[recordatorio] no he podido avisar: {e}")
                try:  # también al móvil, si Telegram está configurado
                    from modulos import telegram
                    telegram.enviar(mensaje)
                except Exception:  # noqa: BLE001
                    pass
        except Exception as e:  # noqa: BLE001
            print(f"[recordatorio] error vigilando: {e}")
        time.sleep(10)


def iniciar(hablar):
    """Arranca el vigilante (una sola vez). 'hablar' es la función que dice el aviso."""
    global _hilo, _hablar
    if not getattr(settings, "RECORDATORIOS_ACTIVADOS", True):
        return
    _hablar = hablar
    if _hilo is not None and _hilo.is_alive():
        return
    _hilo = threading.Thread(target=_vigilar, name="Recordatorios", daemon=True)
    _hilo.start()
