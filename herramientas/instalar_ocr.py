"""Prepara el OCR: comprueba Tesseract y descarga los idiomas que faltan.

    python herramientas/instalar_ocr.py

Los datos de idioma se guardan en la carpeta `tessdata/` del proyecto (no hace falta
administrador ni tocar Archivos de programa).
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

TESSDATA = RAIZ / "tessdata"
BASE = "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/{}.traineddata"

IDIOMAS = {"spa": "español", "eng": "inglés"}

POSIBLES_TESSERACT = [
    Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
    Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
    Path.home() / "AppData/Local/Programs/Tesseract-OCR/tesseract.exe",
]


def ejecutable():
    for ruta in POSIBLES_TESSERACT:
        if ruta.exists():
            return ruta
    return None


def descargar(idioma):
    import requests

    destino = TESSDATA / f"{idioma}.traineddata"
    if destino.exists():
        print(f"  {idioma}: ya estaba ({destino.stat().st_size // 1024} KB)")
        return True
    print(f"  {idioma}: descargando…")
    try:
        respuesta = requests.get(BASE.format(idioma), timeout=(10, 60))
        respuesta.raise_for_status()
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(respuesta.content)
        print(f"  {idioma}: listo ({len(respuesta.content) // 1024} KB)")
        return True
    except Exception as e:  # noqa: BLE001
        print(f"  {idioma}: no pude descargarlo ({e})")
        return False


def main():
    print("OCR de pantalla")
    print("=" * 50)

    ruta = ejecutable()
    if ruta is None:
        print("Tesseract NO está instalado. Instálalo con:")
        print("   winget install UB-Mannheim.TesseractOCR")
        print("Después vuelve a ejecutar este script.")
        return 1
    print(f"Tesseract: {ruta}")

    try:
        import pytesseract

        print(f"pytesseract: {pytesseract.__version__}")
    except Exception:  # noqa: BLE001
        print("Falta pytesseract:  pip install -r requirements.txt")
        return 1

    print(f"Idiomas en {TESSDATA}:")
    faltan = [idioma for idioma in IDIOMAS if not descargar(idioma)]
    if faltan:
        print("No he podido preparar:", ", ".join(faltan))
        return 1

    print("\nComprobando que lee de verdad…")
    try:
        import pyautogui

        from modulos import pantalla

        imagen = pyautogui.screenshot(region=(0, 0, 600, 200))
        palabras = pantalla._datos(imagen)
        print(f"  he leído {len(palabras)} palabras de una esquina de la pantalla.")
    except Exception as e:  # noqa: BLE001
        print(f"  no pude probar la lectura ({e}); pero el OCR está instalado.")

    print("\nTodo listo. Prueba a decir: «Jarvis, léeme lo que pone en pantalla».")
    return 0


if __name__ == "__main__":
    sys.exit(main())
