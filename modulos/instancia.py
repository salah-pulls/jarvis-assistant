"""Impide que se ejecuten dos Jarvis a la vez.

Dos instancias se pelearían por el micrófono y ejecutarían cada orden dos veces (el
briefing "dos veces", por ejemplo). Se usa un mutex con nombre de Windows, que el sistema
libera solo cuando el proceso termina.

Ojo con `GetLastError`: llamándolo a través de `ctypes.windll` se perdía el código de
CreateMutex y siempre decía "no existe". Por eso se usa `WinDLL(use_last_error=True)` y
`ctypes.get_last_error()`, que lo captura en la propia llamada.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes

_NOMBRE = "Local\\JarvisAssistantUnaSolaCopia"
_ERROR_YA_EXISTE = 183
_ERROR_ACCESO_DENEGADO = 5

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
kernel32.CreateMutexW.restype = wintypes.HANDLE
kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.OpenMutexW.restype = wintypes.HANDLE
kernel32.OpenMutexW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]

_handle = None  # hay que mantenerlo vivo mientras el programa corre


def tomar():
    """Devuelve True si esta es la única instancia; False si ya había otra Jarvis."""
    global _handle
    try:
        ctypes.set_last_error(0)
        _handle = kernel32.CreateMutexW(None, False, _NOMBRE)
        error = ctypes.get_last_error()
        if not _handle and error == _ERROR_ACCESO_DENEGADO:
            # Existe pero no nos dejan abrirlo con todos los permisos (pasa con procesos
            # de otra integridad): si está ahí, es que ya hay un Jarvis.
            return not existe()
        return error != _ERROR_YA_EXISTE
    except Exception:  # noqa: BLE001
        return True  # si la API falla, mejor arrancar que quedarse sin asistente


def liberar():
    """Suelta el mutex (para poder reiniciar: la copia nueva tiene que poder tomarlo)."""
    global _handle
    if _handle:
        try:
            kernel32.CloseHandle(_handle)
        except Exception:  # noqa: BLE001
            pass
        _handle = None


def existe():
    """True si hay un Jarvis corriendo (sin quedarse el mutex)."""
    try:
        ctypes.set_last_error(0)
        handle = kernel32.OpenMutexW(0x00100000, False, _NOMBRE)  # SYNCHRONIZE
        if handle:
            kernel32.CloseHandle(handle)
            return True
    except Exception:  # noqa: BLE001
        pass
    return False
