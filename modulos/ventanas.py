"""Control de la ventana activa con la API de Windows (sin dependencias).

Se usa para "maximiza", "minimiza", "cierra la ventana", "mándala a la otra pantalla".
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes

user32 = ctypes.windll.user32

SW_MAXIMIZE = 3
SW_MINIMIZE = 6
SW_RESTORE = 9
WM_CLOSE = 0x0010
SWP_NOSIZE = 0x0001
SWP_NOZORDER = 0x0004
SWP_SHOWWINDOW = 0x0040


class RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", RECT),
                ("rcWork", RECT), ("dwFlags", wintypes.DWORD)]


def _activa():
    """Handle de la ventana en primer plano (o None)."""
    hwnd = user32.GetForegroundWindow()
    return hwnd or None


def _titulo(hwnd):
    largo = user32.GetWindowTextLengthW(hwnd)
    if largo <= 0:
        return ""
    bufer = ctypes.create_unicode_buffer(largo + 1)
    user32.GetWindowTextW(hwnd, bufer, largo + 1)
    return bufer.value


def maximizar():
    hwnd = _activa()
    if not hwnd:
        return "No veo ninguna ventana activa."
    user32.ShowWindow(hwnd, SW_MAXIMIZE)
    return "Maximizada."


def minimizar():
    hwnd = _activa()
    if not hwnd:
        return "No veo ninguna ventana activa."
    user32.ShowWindow(hwnd, SW_MINIMIZE)
    return "Minimizada."


def restaurar():
    hwnd = _activa()
    if not hwnd:
        return "No veo ninguna ventana activa."
    user32.ShowWindow(hwnd, SW_RESTORE)
    return "Restaurada."


def cerrar():
    hwnd = _activa()
    if not hwnd:
        return "No veo ninguna ventana activa."
    titulo = _titulo(hwnd)
    user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
    return f"Cerrando {titulo}." if titulo else "Cerrando la ventana activa."


# ------------------------------------------------------------------ monitores
def _monitores():
    """Lista de rectángulos (left, top, right, bottom) de cada monitor."""
    encontrados = []

    def visita(hmonitor, hdc, lprect, datos):
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        if user32.GetMonitorInfoW(hmonitor, ctypes.byref(info)):
            r = info.rcMonitor
            encontrados.append((r.left, r.top, r.right, r.bottom))
        return True

    prototipo = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC,
                                   ctypes.POINTER(RECT), wintypes.LPARAM)
    user32.EnumDisplayMonitors(None, None, prototipo(visita), 0)
    return sorted(encontrados)


def mover_a_otra_pantalla():
    """Mueve la ventana activa al siguiente monitor (si hay más de uno)."""
    hwnd = _activa()
    if not hwnd:
        return "No veo ninguna ventana activa."

    monitores = _monitores()
    if len(monitores) < 2:
        return "Solo hay una pantalla conectada."

    ventana = RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(ventana))
    centro_x = (ventana.left + ventana.right) // 2
    centro_y = (ventana.top + ventana.bottom) // 2

    actual = 0
    for indice, (izq, arr, der, aba) in enumerate(monitores):
        if izq <= centro_x < der and arr <= centro_y < aba:
            actual = indice
            break

    destino = monitores[(actual + 1) % len(monitores)]
    izq, arr, der, aba = destino
    ancho, alto = ventana.right - ventana.left, ventana.bottom - ventana.top
    x = izq + max(0, ((der - izq) - ancho) // 2)
    y = arr + max(0, ((aba - arr) - alto) // 2)

    user32.SetWindowPos(hwnd, 0, int(x), int(y), 0, 0,
                        SWP_NOSIZE | SWP_NOZORDER | SWP_SHOWWINDOW)
    return "Ventana movida a la otra pantalla."


def ejecutar(orden):
    """Atajo para el cerebro: 'maximizar', 'minimizar', 'restaurar', 'cerrar', 'pantalla'."""
    limpio = (orden or "").strip().lower()
    if "maxim" in limpio or "grande" in limpio:
        return maximizar()
    if "minim" in limpio:
        return minimizar()
    if "restaur" in limpio or "normal" in limpio:
        return restaurar()
    if "cerrar" in limpio or "cierra" in limpio:
        return cerrar()
    if "pantalla" in limpio or "monitor" in limpio:
        return mover_a_otra_pantalla()
    return "No sé qué hacer con la ventana. Puedo maximizarla, minimizarla, cerrarla o moverla."
