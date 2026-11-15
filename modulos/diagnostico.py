"""Registro de actividad y de fallos, ordenado por carpetas.

Estructura:

    logs/
    ├── actividad/   actividad-AAAA-MM-DD.log    qué va haciendo el asistente
    └── fallos/
        ├── excepciones-AAAA-MM-DD.log           errores de Python, con su traza
        └── nativos-AAAA-MM-DD.log               volcado si muere por un driver

Un archivo por día: el registro no crece sin fin y se borra uno por uno sin tocar nada más.
"""
from __future__ import annotations

import faulthandler
import os
import sys
import threading
import traceback
from datetime import date, datetime

_MAXIMO_BYTES = 1_000_000

_RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARPETA = os.path.join(_RAIZ, "logs")
CARPETA_ACTIVIDAD = os.path.join(CARPETA, "actividad")
CARPETA_FALLOS = os.path.join(CARPETA, "fallos")

_ARCHIVOS: dict = {}
_ACTIVO = False


def ruta() -> str:
    """Carpeta de los registros (para avisar al usuario dónde mirar)."""
    return CARPETA_FALLOS


def _hoy() -> str:
    return date.today().isoformat()


def _abrir(ruta_archivo: str):
    """Abre un registro en modo añadir, creando su carpeta si hace falta."""
    if ruta_archivo in _ARCHIVOS:
        return _ARCHIVOS[ruta_archivo]
    try:
        os.makedirs(os.path.dirname(ruta_archivo), exist_ok=True)
        if os.path.exists(ruta_archivo) and os.path.getsize(ruta_archivo) > _MAXIMO_BYTES:
            open(ruta_archivo, "w").close()  # el registro no crece sin fin
        archivo = open(ruta_archivo, "a", encoding="utf-8", buffering=1)
        _ARCHIVOS[ruta_archivo] = archivo
        return archivo
    except Exception:  # noqa: BLE001
        return None


def _ruta_actividad() -> str:
    return os.path.join(CARPETA_ACTIVIDAD, f"actividad-{_hoy()}.log")


def _ruta_excepciones() -> str:
    return os.path.join(CARPETA_FALLOS, f"excepciones-{_hoy()}.log")


def _ruta_nativos() -> str:
    return os.path.join(CARPETA_FALLOS, f"nativos-{_hoy()}.log")


def anotar(mensaje: str) -> None:
    """Apunta una línea con la hora en el registro de actividad del día."""
    if not _ACTIVO:
        return
    archivo = _abrir(_ruta_actividad())
    if archivo is None:
        return
    try:
        archivo.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {mensaje}\n")
    except Exception:  # noqa: BLE001
        pass


def activar() -> None:
    """Empieza a registrar. Si no se puede escribir, el asistente sigue funcionando igual."""
    global _ACTIVO
    if _ACTIVO:
        return

    try:
        os.makedirs(CARPETA_ACTIVIDAD, exist_ok=True)
        os.makedirs(CARPETA_FALLOS, exist_ok=True)
    except Exception:  # noqa: BLE001
        pass

    _ACTIVO = True

    # Volcado de todos los hilos si el proceso muere por un fallo nativo (driver de audio,
    # OpenGL...). Va a su propia carpeta porque los drivers de vídeo lanzan excepciones que
    # SDL captura sin problema y llenarían la actividad de ruido.
    try:
        archivo_nativo = _abrir(_ruta_nativos())
        if archivo_nativo is not None:
            faulthandler.enable(file=archivo_nativo, all_threads=True)
    except Exception:  # noqa: BLE001
        pass

    def _registrar(tipo, valor, tb):
        try:
            archivo = _abrir(_ruta_excepciones())
            if archivo is not None:
                archivo.write(f"\n----- {datetime.now():%Y-%m-%d %H:%M:%S} error -----\n")
                traceback.print_exception(tipo, valor, tb, file=archivo)
        except Exception:  # noqa: BLE001
            pass
        traceback.print_exception(tipo, valor, tb)

    sys.excepthook = _registrar
    threading.excepthook = lambda args: _registrar(args.exc_type, args.exc_value, args.exc_traceback)
