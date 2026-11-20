"""Leer lo que hay en pantalla (OCR con Tesseract) y pulsar sobre un texto.

Sirve para juegos y programas que no exponen sus botones: se lee lo que está dibujado y se
hace clic en el centro de la palabra encontrada.

Detalles que importan:
  - Por defecto se lee **solo la ventana activa** (más rápido y más privado que el escritorio).
  - Se reduce la imagen para ir rápido; si no encuentra el texto, reintenta a tamaño completo.
  - Las coordenadas que devuelve son **de la pantalla**, no de la ventana recortada.
"""
from __future__ import annotations

import difflib
import os
from pathlib import Path

from modulos import diagnostico

RAIZ = Path(__file__).resolve().parent.parent
TESSDATA = RAIZ / "tessdata"

POSIBLES_TESSERACT = [
    Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
    Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
    Path(os.path.expanduser(r"~\AppData\Local\Programs\Tesseract-OCR\tesseract.exe")),
]

ESCALA_RAPIDA = 0.75  # primero a esta escala; si falla, a tamaño completo


def ejecutable():
    """Ruta del ejecutable de Tesseract, o None si no está instalado."""
    for ruta in POSIBLES_TESSERACT:
        if ruta.exists():
            return ruta
    return None


def disponible():
    try:
        import pytesseract  # noqa: F401
    except Exception:  # noqa: BLE001
        return False
    return ejecutable() is not None


def _motor():
    """pytesseract configurado con el idioma y la carpeta tessdata del proyecto."""
    import pytesseract

    ruta = ejecutable()
    if ruta:
        pytesseract.pytesseract.tesseract_cmd = str(ruta)
    # Por variable de entorno: la ruta del proyecto lleva un espacio y Tesseract corta
    # ahí si se pasa como --tessdata-dir.
    if TESSDATA.is_dir():
        os.environ["TESSDATA_PREFIX"] = str(TESSDATA)
    return pytesseract


def idiomas():
    """'spa+eng' si hay español, 'eng' si no."""
    if (TESSDATA / "spa.traineddata").exists():
        return "spa+eng"
    return "eng"


def ventana_activa():
    """(título, (x, y, ancho, alto)) de la ventana que tiene el foco."""
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return "", None
        largo = user32.GetWindowTextLengthW(hwnd)
        buffer = ctypes.create_unicode_buffer(largo + 1)
        user32.GetWindowTextW(hwnd, buffer, largo + 1)
        rect = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        ancho = rect.right - rect.left
        alto = rect.bottom - rect.top
        if ancho <= 0 or alto <= 0:
            return buffer.value, None
        return buffer.value, (rect.left, rect.top, ancho, alto)
    except Exception as e:  # noqa: BLE001
        print(f"[pantalla] no pude saber la ventana activa: {e}")
        return "", None


def _es_negra(imagen):
    """True si la captura salió en negro (pasa con la pantalla completa exclusiva)."""
    try:
        minimo, maximo = imagen.convert("L").getextrema()
        return maximo <= 8
    except Exception:  # noqa: BLE001
        return False


def _capturar_ventana(hwnd, rect):
    """Intenta capturar la ventana con PrintWindow (funciona aunque esté tapada)."""
    try:
        import ctypes
        from ctypes import wintypes

        from PIL import Image

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)

        ancho, alto = rect[2], rect[3]
        if ancho <= 0 or alto <= 0:
            return None

        hdc = user32.GetWindowDC(hwnd)
        if not hdc:
            return None
        memoria = gdi32.CreateCompatibleDC(hdc)
        mapa = gdi32.CreateCompatibleBitmap(hdc, ancho, alto)
        anterior = gdi32.SelectObject(memoria, mapa)
        try:
            # 2 = PW_RENDERFULLCONTENT (incluye lo dibujado por la GPU)
            if not user32.PrintWindow(hwnd, memoria, 2):
                return None

            class _BITMAPINFOHEADER(ctypes.Structure):
                _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG),
                            ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
                            ("biBitCount", wintypes.WORD),
                            ("biCompression", wintypes.DWORD),
                            ("biSizeImage", wintypes.DWORD),
                            ("biXPelsPerMeter", wintypes.LONG),
                            ("biYPelsPerMeter", wintypes.LONG),
                            ("biClrUsed", wintypes.DWORD),
                            ("biClrImportant", wintypes.DWORD)]

            cabecera = _BITMAPINFOHEADER()
            cabecera.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
            cabecera.biWidth = ancho
            cabecera.biHeight = -alto  # negativo = de arriba abajo
            cabecera.biPlanes = 1
            cabecera.biBitCount = 32
            cabecera.biCompression = 0  # BI_RGB

            tamano = ancho * alto * 4
            bufer = ctypes.create_string_buffer(tamano)
            copiado = gdi32.GetDIBits(memoria, mapa, 0, alto, bufer,
                                      ctypes.byref(cabecera), 0)
            if copiado == 0:
                return None
            return Image.frombuffer("RGB", (ancho, alto), bufer, "raw", "BGRX", 0, 1)
        finally:
            gdi32.SelectObject(memoria, anterior)
            gdi32.DeleteObject(mapa)
            gdi32.DeleteDC(memoria)
            user32.ReleaseDC(hwnd, hdc)
    except Exception as e:  # noqa: BLE001
        print(f"[pantalla] PrintWindow no sirvió: {e}")
        return None


def captura(region=None):
    """Imagen de la ventana activa (por defecto) o de una zona concreta.

    Con ``region="pantalla"`` captura todo el escritorio. Devuelve None si no hay forma
    (por ejemplo, un juego en pantalla completa exclusiva).
    """
    origen = (0, 0)
    if region == "pantalla":
        region = None
    elif region is None:
        _, rect = ventana_activa()
        if rect:
            region = rect
            origen = (rect[0], rect[1])
    elif isinstance(region, tuple) and len(region) == 4:
        origen = (region[0], region[1])

    # 1) PrintWindow: vale incluso si la ventana está tapada por otra
    hwnd = None
    try:
        import ctypes

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        hwnd = user32.GetForegroundWindow()
    except Exception:  # noqa: BLE001
        hwnd = None

    if hwnd and region is not None:
        imagen = _capturar_ventana(hwnd, region)
        if imagen is not None and not _es_negra(imagen):
            return imagen, origen

    # 2) Captura normal del escritorio
    try:
        import pyautogui
        imagen = pyautogui.screenshot(region=region)
    except Exception as e:  # noqa: BLE001
        print(f"[pantalla] no pude capturar: {e}")
        return None, origen

    if _es_negra(imagen):
        print("[pantalla] la captura salió en negro (pantalla completa exclusiva).")
        diagnostico.anotar("ocr: captura en negro (¿pantalla completa exclusiva?)")
        return None, origen
    return imagen, origen


def _datos(imagen, origen=(0, 0), escala=1.0):
    """Palabras detectadas: [{texto, x, y, ancho, alto, confianza, linea}] en coordenadas
    de pantalla (ya se suma el origen y se deshace el reescalado)."""
    motor = _motor()
    # psm 11 = "texto disperso": rápido y el que mejor va con menús e interfaces.
    crudo = motor.image_to_data(imagen, lang=idiomas(), output_type=motor.Output.DICT,
                                config="--psm 11")
    encontradas = []
    for indice, texto in enumerate(crudo.get("text", [])):
        limpio = (texto or "").strip()
        if not limpio:
            continue
        try:
            confianza = float(crudo["conf"][indice])
        except (TypeError, ValueError):
            confianza = 0.0
        if confianza < 30:
            continue
        encontradas.append({
            "texto": limpio,
            "x": origen[0] + int(crudo["left"][indice] / escala),
            "y": origen[1] + int(crudo["top"][indice] / escala),
            "ancho": int(crudo["width"][indice] / escala),
            "alto": int(crudo["height"][indice] / escala),
            "confianza": confianza,
            "linea": (crudo["block_num"][indice], crudo["par_num"][indice],
                      crudo["line_num"][indice]),
        })
    return encontradas


def _detectar(region=None, escala=1.0):
    imagen, origen = captura(region)
    if imagen is None:
        return []
    if escala != 1.0:
        chica = imagen.resize((max(1, int(imagen.width * escala)),
                               max(1, int(imagen.height * escala))))
    else:
        chica = imagen
    try:
        return _datos(chica, origen=origen, escala=escala)
    except Exception as e:  # noqa: BLE001
        print(f"[pantalla] el OCR falló: {e}")
        diagnostico.anotar(f"ocr: {e}")
        return []


def palabras(region=None, rapido=True):
    """Lista de palabras visibles, con posición de pantalla."""
    detectadas = _detectar(region, escala=ESCALA_RAPIDA if rapido else 1.0)
    if not detectadas and rapido:
        detectadas = _detectar(region, escala=1.0)  # segundo intento, más lento y preciso
    return detectadas


def _lineas(detectadas):
    """Agrupa palabras por línea: [{'texto': 'nueva partida', 'x': ..., ...}]."""
    grupos = {}
    for palabra in detectadas:
        grupos.setdefault(palabra["linea"], []).append(palabra)

    lineas = []
    for palabras_linea in grupos.values():
        palabras_linea.sort(key=lambda p: p["x"])
        izquierda = min(p["x"] for p in palabras_linea)
        arriba = min(p["y"] for p in palabras_linea)
        derecha = max(p["x"] + p["ancho"] for p in palabras_linea)
        abajo = max(p["y"] + p["alto"] for p in palabras_linea)
        lineas.append({
            "texto": " ".join(p["texto"] for p in palabras_linea),
            "x": izquierda,
            "y": arriba,
            "ancho": derecha - izquierda,
            "alto": abajo - arriba,
            "confianza": max(p["confianza"] for p in palabras_linea),
        })
    return lineas


def leer(region=None, limite=900):
    """Todo el texto de la pantalla, tal cual."""
    detectadas = palabras(region)
    if not detectadas:
        return ""
    texto = " ".join(linea["texto"] for linea in _lineas(detectadas))
    return texto[:limite]


def _normalizar(texto):
    from modulos.texto import normalizar
    return normalizar(texto or "")


def _buscar_en(detectadas, texto):
    objetivo = _normalizar(texto).strip()
    if not objetivo or not detectadas:
        return None

    # 1) la misma palabra
    for palabra in detectadas:
        if _normalizar(palabra["texto"]) == objetivo:
            return palabra

    # 2) una línea que la contenga ("nueva partida")
    for linea in _lineas(detectadas):
        if objetivo in _normalizar(linea["texto"]):
            return linea

    # 3) parecido (por si el OCR lee "P1ay" o "Ajuste5")
    candidatos = [(linea["texto"], linea) for linea in _lineas(detectadas)]
    candidatos += [(p["texto"], p) for p in detectadas]
    mejor, puntuacion = None, 0.0
    for candidato, dato in candidatos:
        parecido = difflib.SequenceMatcher(None, objetivo,
                                           _normalizar(candidato)).ratio()
        if parecido > puntuacion:
            mejor, puntuacion = dato, parecido
    return mejor if puntuacion >= 0.75 else None


def buscar(texto, region=None):
    """Busca un texto en pantalla. Devuelve la palabra o línea encontrada, o None."""
    detectadas = palabras(region, rapido=True)
    encontrado = _buscar_en(detectadas, texto)
    if encontrado:
        return encontrado
    # Solo si el OCR apenas ha leído nada (texto pequeño) merece la pena reintentar a
    # tamaño completo: si ha leído bien, es que el texto no está.
    if len(detectadas) < 5:
        return _buscar_en(palabras(region, rapido=False), texto)
    return None


def pulsar(texto, region=None):
    """Busca ese texto en pantalla y hace clic en su centro."""
    from modulos import control

    if not disponible():
        return "No puedo leer la pantalla: falta Tesseract (o pytesseract)."

    encontrado = buscar(texto, region=region)
    if not encontrado:
        return f"No veo «{texto}» en pantalla."

    x = encontrado["x"] + encontrado["ancho"] // 2
    y = encontrado["y"] + encontrado["alto"] // 2
    control.clic(f"{x},{y}")
    return f"He pulsado «{encontrado['texto'][:40]}»."


def leer_en_voz(region=None):
    """Frase para decir lo que hay en pantalla."""
    if not disponible():
        return ("No puedo leer la pantalla: falta Tesseract. "
                "Instálalo con winget install UB-Mannheim.TesseractOCR.")
    texto = leer(region)
    if not texto:
        return "No veo texto en la pantalla (o no puedo leerla)."
    return f"En pantalla pone: {texto}"


def ejecutar(accion, parametro=""):
    if accion in ("pulsar_texto", "pulsar_en_pantalla"):
        return pulsar(parametro)
    if accion in ("leer_pantalla", "leer_pantalla_voz"):
        return leer_en_voz()
    return "No sé leer eso de la pantalla."
