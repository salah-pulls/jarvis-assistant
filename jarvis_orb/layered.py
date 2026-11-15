"""Presentador por UpdateLayeredWindow (solo Windows): ventana con alfa por píxel, robusta en cualquier GPU.

Los píxeles con alfa 0 dejan pasar los clics del ratón a las ventanas de debajo.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes

GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
ULW_ALPHA = 0x00000002
AC_SRC_OVER = 0
AC_SRC_ALPHA = 1


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class _BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", _BITMAPINFOHEADER), ("bmiColors", wintypes.DWORD * 3)]


class _BLENDFUNCTION(ctypes.Structure):
    _fields_ = [("BlendOp", ctypes.c_ubyte), ("BlendFlags", ctypes.c_ubyte),
                ("SourceConstantAlpha", ctypes.c_ubyte), ("AlphaFormat", ctypes.c_ubyte)]


class LayeredPresenter:
    def __init__(self, hwnd: int, width: int, height: int):
        vp = ctypes.c_void_p
        self.u = u = ctypes.WinDLL("user32", use_last_error=True)
        self.g = g = ctypes.WinDLL("gdi32", use_last_error=True)

        u.GetDC.argtypes = [vp]
        u.GetDC.restype = vp
        u.ReleaseDC.argtypes = [vp, vp]
        u.UpdateLayeredWindow.argtypes = [vp, vp, ctypes.POINTER(wintypes.POINT), ctypes.POINTER(wintypes.SIZE),
                                          vp, ctypes.POINTER(wintypes.POINT), wintypes.DWORD,
                                          ctypes.POINTER(_BLENDFUNCTION), wintypes.DWORD]
        u.UpdateLayeredWindow.restype = wintypes.BOOL
        g.CreateCompatibleDC.argtypes = [vp]
        g.CreateCompatibleDC.restype = vp
        g.CreateDIBSection.argtypes = [vp, ctypes.POINTER(_BITMAPINFO), wintypes.UINT,
                                       ctypes.POINTER(vp), vp, wintypes.DWORD]
        g.CreateDIBSection.restype = vp
        g.SelectObject.argtypes = [vp, vp]
        g.SelectObject.restype = vp
        g.DeleteObject.argtypes = [vp]
        g.DeleteDC.argtypes = [vp]

        getlp = getattr(u, "GetWindowLongPtrW", None) or u.GetWindowLongW
        setlp = getattr(u, "SetWindowLongPtrW", None) or u.SetWindowLongW
        getlp.argtypes = [vp, ctypes.c_int]
        getlp.restype = ctypes.c_ssize_t
        setlp.argtypes = [vp, ctypes.c_int, ctypes.c_ssize_t]
        setlp.restype = ctypes.c_ssize_t

        self.hwnd = hwnd
        self.w, self.h = int(width), int(height)
        setlp(hwnd, GWL_EXSTYLE, getlp(hwnd, GWL_EXSTYLE) | WS_EX_LAYERED)

        self._screen_dc = u.GetDC(None)
        self._mem_dc = g.CreateCompatibleDC(self._screen_dc)

        bmi = _BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = self.w
        bmi.bmiHeader.biHeight = self.h          # positivo = filas de abajo a arriba (igual que OpenGL)
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = 0          # BI_RGB
        bits = vp()
        self._bmp = g.CreateDIBSection(self._screen_dc, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
        if not self._bmp or not bits.value:
            raise OSError("CreateDIBSection falló")
        self._bits = bits.value
        self._old = g.SelectObject(self._mem_dc, self._bmp)
        self._blend = _BLENDFUNCTION(AC_SRC_OVER, 0, 255, AC_SRC_ALPHA)
        self._size = wintypes.SIZE(self.w, self.h)
        self._src = wintypes.POINT(0, 0)
        self._nbytes = self.w * self.h * 4

    def present(self, bgra: bytes) -> bool:
        """Copia el frame BGRA premultiplicado al DIB y actualiza la ventana (mantiene su posición)."""
        if bgra is None or len(bgra) != self._nbytes:
            return False
        ctypes.memmove(self._bits, bgra, self._nbytes)
        return bool(self.u.UpdateLayeredWindow(
            self.hwnd, self._screen_dc, None, ctypes.byref(self._size),
            self._mem_dc, ctypes.byref(self._src), 0, ctypes.byref(self._blend), ULW_ALPHA))

    def close(self) -> None:
        try:
            self.g.SelectObject(self._mem_dc, self._old)
            self.g.DeleteObject(self._bmp)
            self.g.DeleteDC(self._mem_dc)
            self.u.ReleaseDC(None, self._screen_dc)
        except Exception:
            pass
