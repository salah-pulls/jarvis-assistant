# herramientas/copia_seguridad.py
"""Copia de seguridad del proyecto en el USB.

    python herramientas/copia_seguridad.py                     # copia ahora en E:\\Copias Jarvis
    python herramientas/copia_seguridad.py --destino D:\\pruebas --mantener 5

Genera un ZIP con el código, la configuración y los datos (incluido .env), y deja las
últimas MANTENER_COPIAS copias, borrando las más antiguas.

Se programa para que se ejecute sola al mediodía con:
    python herramientas/programar_copia.py
"""
import argparse
import os
import sys
import zipfile
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from config import settings  # noqa: E402

# Carpetas y archivos que no merece la pena copiar (se regeneran solos).
CARPETAS_EXCLUIDAS = {"__pycache__", ".git", ".idea", "logs", ".verify_tmp",
                      ".venv", "venv", ".pytest_cache", ".mypy_cache", "_modelos_prueba"}
SUFIJOS_EXCLUIDOS = {".pyc", ".tmp", ".parcial"}
# .cache (sesión de Spotify) SÍ se copia: así el restore es completo y no hay que
# volver a autorizar Spotify. El USB es de confianza y el .env con las claves ya va dentro.
ARCHIVOS_EXCLUIDOS = set()

PREFIJO = "JarvisAssistant_"


def _log(mensaje):
    """Escribe en consola y en logs/copias/copias-AAAA-MM-DD.log."""
    linea = f"{datetime.now():%Y-%m-%d %H:%M:%S} {mensaje}"
    print(linea)
    try:
        carpeta = RAIZ / "logs" / "copias"
        carpeta.mkdir(parents=True, exist_ok=True)
        with open(carpeta / f"copias-{datetime.now():%Y-%m-%d}.log", "a", encoding="utf-8") as f:
            f.write(linea + "\n")
    except Exception:  # noqa: BLE001
        pass


def _archivos(excluir=None):
    """Recorre el proyecto saltándose lo que no hay que copiar."""
    for carpeta, subcarpetas, ficheros in os.walk(RAIZ):
        subcarpetas[:] = [s for s in subcarpetas if s not in CARPETAS_EXCLUIDAS]
        for nombre in ficheros:
            ruta = Path(carpeta) / nombre
            if nombre in ARCHIVOS_EXCLUIDOS or ruta.suffix in SUFIJOS_EXCLUIDOS:
                continue
            if excluir is not None and excluir in ruta.resolve().parents:
                continue  # la propia carpeta de copias, si está dentro del proyecto
            yield ruta


def crear_copia(destino: Path, mantener: int):
    """Crea el ZIP y rota las copias viejas. Devuelve la ruta del ZIP o None."""
    unidad = destino.drive or ""
    if unidad and not Path(unidad + os.sep).exists():
        _log(f"El USB ({destino}) no está conectado; no hago la copia.")
        return None

    try:
        destino.mkdir(parents=True, exist_ok=True)
    except Exception as e:  # noqa: BLE001
        _log(f"No puedo crear la carpeta de copias {destino}: {e}")
        return None

    nombre = f"{PREFIJO}{datetime.now():%Y-%m-%d_%H%M}.zip"
    temporal = destino / (nombre + ".parcial")
    final = destino / nombre

    cuenta = 0
    omitidos = 0
    try:
        with zipfile.ZipFile(temporal, "w", zipfile.ZIP_DEFLATED) as paquete:
            for ruta in _archivos(destino.resolve()):
                try:
                    paquete.write(ruta, ruta.relative_to(RAIZ))
                    cuenta += 1
                except (PermissionError, OSError) as e:
                    # Un archivo bloqueado no puede tumbar la copia entera.
                    omitidos += 1
                    _log(f"Omito {ruta.name}: {e}")
        os.replace(temporal, final)  # solo aparece cuando está completo
    except Exception as e:  # noqa: BLE001
        _log(f"Error creando la copia: {e}")
        try:
            temporal.unlink(missing_ok=True)
        except Exception:  # noqa: BLE001
            pass
        return None

    tamaño = final.stat().st_size / (1024 * 1024)
    _log(f"Copia creada: {final} ({cuenta} archivos, {tamaño:.1f} MB)")
    if omitidos:
        _log(f"({omitidos} archivo(s) no se pudieron leer y quedaron fuera)")

    if mantener > 0:
        copias = sorted(destino.glob(f"{PREFIJO}*.zip"))
        for vieja in copias[:-mantener]:
            try:
                vieja.unlink()
                _log(f"Borrada copia antigua: {vieja.name}")
            except Exception as e:  # noqa: BLE001
                _log(f"No pude borrar {vieja.name}: {e}")
    return final


def main():
    analizador = argparse.ArgumentParser(description="Copia de seguridad de JarvisAssistant")
    analizador.add_argument("--destino", help="carpeta donde dejar las copias")
    analizador.add_argument("--mantener", type=int, help="cuántas copias conservar")
    opciones = analizador.parse_args()

    destino = Path(opciones.destino) if opciones.destino else settings.DESTINO_COPIAS
    mantener = opciones.mantener if opciones.mantener is not None else int(settings.MANTENER_COPIAS)

    resultado = crear_copia(destino, mantener)
    return 0 if resultado else 1


if __name__ == "__main__":
    sys.exit(main())
