# herramientas/restaurar_copia.py
"""Lista las copias de seguridad del USB y restaura la que elijas.

    python herramientas/restaurar_copia.py                 # lista las copias disponibles
    python herramientas/restaurar_copia.py 2               # restaura la nº 2 en una carpeta nueva
    python herramientas/restaurar_copia.py 2 --aqui        # restaura encima del proyecto actual
    python herramientas/restaurar_copia.py --archivo E:\\Copias Jarvis\\x.zip --destino D:\\prueba

Por defecto restaura en una carpeta nueva al lado del proyecto (no toca nada de lo actual),
así puedes comparar antes de sustituir. Con --aqui sobrescribe el proyecto, y pide confirmación.
"""
import argparse
import os
import sys
import zipfile
from datetime import datetime
from pathlib import Path

RUTA_RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RUTA_RAIZ))

from config import settings  # noqa: E402

PREFIJO = "JarvisAssistant_"


def copias_disponibles(destino):
    """ZIPs encontrados, del más reciente al más antiguo."""
    if not destino.exists():
        return []
    return sorted(destino.glob(f"{PREFIJO}*.zip"), reverse=True)


def mostrar(copias, destino):
    print(f"Carpeta de copias: {destino}")
    if not copias:
        print("No hay ninguna copia (¿está el USB conectado?).")
        return
    print()
    print("  #   Fecha               Tamaño      Archivo")
    print("  --  ------------------  ----------  --------------------------------")
    for indice, ruta in enumerate(copias, 1):
        datos = ruta.stat()
        cuando = datetime.fromtimestamp(datos.st_mtime)
        print(f"  {indice:<2}  {cuando:%d/%m/%Y %H:%M}      {datos.st_size / 1024 / 1024:6.1f} MB  {ruta.name}")
    print()
    print("Para restaurar una:  python herramientas/restaurar_copia.py <número>")


def _ruta_segura(destino, nombre):
    """Evita que un ZIP con rutas raras escriba fuera de la carpeta destino."""
    final = (destino / nombre).resolve()
    return final.is_relative_to(destino.resolve())


def restaurar(ruta_zip, destino):
    """Extrae el ZIP en destino. Devuelve True si todo fue bien."""
    if not ruta_zip.exists():
        print(f"No encuentro la copia: {ruta_zip}")
        return False
    if not zipfile.is_zipfile(ruta_zip):
        print(f"Ese archivo no es una copia válida: {ruta_zip}")
        return False

    try:
        destino.mkdir(parents=True, exist_ok=True)
        restaurados = 0
        with zipfile.ZipFile(ruta_zip) as paquete:
            for elemento in paquete.infolist():
                if not _ruta_segura(destino, elemento.filename):
                    print(f"  aviso: se ignora una ruta sospechosa ({elemento.filename})")
                    continue
                paquete.extract(elemento, destino)
                restaurados += 1
    except Exception as e:  # noqa: BLE001
        print(f"Error restaurando: {e}")
        return False

    print(f"Restaurados {restaurados} archivos de {ruta_zip.name} en:")
    print(f"  {destino}")
    return True


def main():
    analizador = argparse.ArgumentParser(description="Restaurar una copia de seguridad de Jarvis")
    analizador.add_argument("numero", nargs="?", type=int, help="número de la copia (según la lista)")
    analizador.add_argument("--archivo", help="ruta a un ZIP concreto")
    analizador.add_argument("--carpeta", help="carpeta donde están las copias (por defecto la del USB)")
    analizador.add_argument("--destino", help="carpeta donde restaurar")
    analizador.add_argument("--lista", action="store_true", help="solo mostrar las copias")
    analizador.add_argument("--aqui", action="store_true", help="restaurar encima del proyecto actual")
    opciones = analizador.parse_args()

    carpeta = (Path(opciones.carpeta) if opciones.carpeta
               else Path(getattr(settings, "DESTINO_COPIAS", "E:/Copias Jarvis")))
    copias = copias_disponibles(carpeta)

    if opciones.lista or (opciones.numero is None and not opciones.archivo):
        mostrar(copias, carpeta)
        return 0

    if opciones.archivo:
        ruta_zip = Path(opciones.archivo)
    elif opciones.numero is not None:
        if not 1 <= opciones.numero <= len(copias):
            print(f"No hay una copia con el número {opciones.numero}.")
            mostrar(copias, carpeta)
            return 1
        ruta_zip = copias[opciones.numero - 1]
    else:
        mostrar(copias, carpeta)
        return 1

    if opciones.aqui:
        destino = RUTA_RAIZ
        print(f"Vas a sobrescribir los archivos del proyecto actual:\n  {destino}")
        try:
            respuesta = input("Escribe SI para continuar: ").strip().upper()
        except EOFError:
            respuesta = ""
        if respuesta != "SI":
            print("Cancelado. No se ha tocado nada.")
            return 1
    elif opciones.destino:
        destino = Path(opciones.destino)
    else:
        sello = datetime.now().strftime("%Y-%m-%d_%H%M")
        destino = RUTA_RAIZ.parent / f"JarvisAssistant_restaurado_{sello}"

    if not restaurar(ruta_zip, destino):
        return 1

    print()
    print("Siguientes pasos:")
    if not opciones.aqui:
        print(f"  1) Entra en la carpeta restaurada:  cd \"{destino}\"")
        print("  2) Instala las dependencias:        pip install -r requirements.txt")
        print("  3) Arranca:                         python main.py")
        print("  (El .env y la sesión de Spotify ya vienen dentro.)")
    else:
        print("  Arranca el asistente: python main.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
