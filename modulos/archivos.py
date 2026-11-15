import os
import re
from pathlib import Path

from config import settings

NOMBRES_RESERVADOS = {"con", "prn", "aux", "nul"} | {f"com{i}" for i in range(1, 10)} | {f"lpt{i}" for i in range(1, 10)}
EXTENSIONES_PERMITIDAS = (".txt", ".md")


def _limpiar(nombre):
    nombre = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", nombre or "").strip().strip(".").strip()[:80]
    if not nombre or nombre.lower() in NOMBRES_RESERVADOS:
        return None
    return nombre


def _abrir(ruta):
    try:
        os.startfile(ruta)
    except Exception:
        pass


def _sin_repetir(ruta):
    if not ruta.exists():
        return ruta
    for i in range(2, 200):
        candidata = ruta.with_name(f"{ruta.stem} ({i}){ruta.suffix}")
        if not candidata.exists():
            return candidata
    raise FileExistsError("Demasiados archivos con ese nombre")


def crear_carpeta(nombre):
    limpio = _limpiar(nombre)
    if not limpio:
        return "No he entendido el nombre de la carpeta."
    try:
        base = Path(settings.CARPETA_BASE)
        base.mkdir(parents=True, exist_ok=True)
        ruta = base / limpio
        if ruta.exists():
            _abrir(ruta)
            return f"La carpeta {limpio} ya existía, te la abro."
        ruta.mkdir()
        _abrir(ruta)
        return f"Carpeta {limpio} creada."
    except Exception as e:
        print(f"Error creando carpeta: {e}")
        return "No he podido crear la carpeta."


def crear_documento(nombre, contenido="", carpeta=""):
    limpio = _limpiar(nombre)
    if not limpio:
        return "No he entendido el nombre del documento."

    if Path(limpio).suffix.lower() not in EXTENSIONES_PERMITIDAS:
        limpio += ".txt"

    try:
        base = Path(settings.CARPETA_BASE)
        destino = base
        if carpeta:
            limpia_carpeta = _limpiar(carpeta)
            if limpia_carpeta:
                destino = base / limpia_carpeta
        destino.mkdir(parents=True, exist_ok=True)

        ruta = _sin_repetir(destino / limpio)
        ruta.write_text((contenido or "")[:20000], encoding="utf-8")
        _abrir(ruta)

        donde = f" en la carpeta {destino.name}" if destino != base else ""
        return f"Documento {ruta.name} creado{donde}."
    except Exception as e:
        print(f"Error creando documento: {e}")
        return "No he podido crear el documento."