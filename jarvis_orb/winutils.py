"""Utilidades específicas de Windows (opcionales; en otros sistemas no hacen nada)."""
from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes

IS_WIN = sys.platform == "win32"


def enable_dpi_awareness() -> None:
    """Evita que Windows reescale (y emborrone) la ventana en pantallas con zoom 125%/150%."""
    if not IS_WIN:
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # per-monitor
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def set_always_on_top(hwnd: int, on: bool = True) -> None:
    if not IS_WIN or not hwnd:
        return
    user32 = ctypes.windll.user32
    user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                    ctypes.c_int, ctypes.c_int, wintypes.UINT]
    HWND_TOPMOST, HWND_NOTOPMOST = -1, -2
    SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 0x0001, 0x0002, 0x0010
    user32.SetWindowPos(hwnd, HWND_TOPMOST if on else HWND_NOTOPMOST, 0, 0, 0, 0,
                        SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)


def start_window_drag(hwnd: int) -> None:
    """Permite arrastrar una ventana sin marco haciendo clic en cualquier punto."""
    if not IS_WIN or not hwnd:
        return
    user32 = ctypes.windll.user32
    user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    WM_NCLBUTTONDOWN, HTCAPTION = 0x00A1, 2
    user32.ReleaseCapture()
    user32.SendMessageW(hwnd, WM_NCLBUTTONDOWN, HTCAPTION, 0)


# ---------------------------------------------------------------- transparencia (DWM) y esquinas
class _DWM_BLURBEHIND(ctypes.Structure):
    _fields_ = [("dwFlags", wintypes.DWORD), ("fEnable", wintypes.BOOL),
                ("hRgnBlur", ctypes.c_void_p), ("fTransitionOnMaximized", wintypes.BOOL)]


def enable_transparency(hwnd: int) -> bool:
    """Activa el canal alfa del framebuffer OpenGL (mismo truco que GLFW_TRANSPARENT_FRAMEBUFFER).

    Requiere ventana sin marco, píxel format con alfa y composición DWM (Windows 10/11).
    Devuelve True si DWM aceptó la petición.
    """
    if not IS_WIN or not hwnd:
        return False
    try:
        gdi32, dwm = ctypes.windll.gdi32, ctypes.windll.dwmapi
        gdi32.CreateRectRgn.restype = ctypes.c_void_p
        gdi32.DeleteObject.argtypes = [ctypes.c_void_p]
        dwm.DwmEnableBlurBehindWindow.argtypes = [wintypes.HWND, ctypes.POINTER(_DWM_BLURBEHIND)]
        rgn = gdi32.CreateRectRgn(0, 0, -1, -1)      # región vacía: activa alfa sin desenfoque
        bb = _DWM_BLURBEHIND(0x1 | 0x2, True, rgn, False)  # DWM_BB_ENABLE | DWM_BB_BLURREGION
        hr = dwm.DwmEnableBlurBehindWindow(hwnd, ctypes.byref(bb))
        gdi32.DeleteObject(rgn)
        return hr == 0
    except Exception:
        return False


class _RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


def get_work_area():
    """Área de trabajo del monitor principal (excluye la barra de tareas): (l, t, r, b) o None."""
    if not IS_WIN:
        return None
    r = _RECT()
    if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(r), 0):  # SPI_GETWORKAREA
        return r.left, r.top, r.right, r.bottom
    return None


def corner_position(corner: str, size, margin: int, screen_size) -> tuple[int, int]:
    """Posición (x, y) de la ventana para 'top-left' | 'top-right' | 'bottom-left' | 'bottom-right'."""
    area = get_work_area() or (0, 0, screen_size[0], screen_size[1])
    l, t, r, b = area
    w, h = size
    c = corner.lower().replace("_", "-")
    x = l + margin if "left" in c else r - w - margin
    y = t + margin if "top" in c else b - h - margin
    return int(x), int(y)


def show_window(hwnd: int) -> None:
    """Muestra una ventana creada oculta, sin robar el foco."""
    if not IS_WIN or not hwnd:
        return
    user32 = ctypes.windll.user32
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.ShowWindow(hwnd, 4)  # SW_SHOWNOACTIVATE


def hide_window(hwnd: int) -> None:
    """Oculta la ventana sin cerrarla (el orbe sigue funcionando por detrás)."""
    if not IS_WIN or not hwnd:
        return
    user32 = ctypes.windll.user32
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.ShowWindow(hwnd, 0)  # SW_HIDE
