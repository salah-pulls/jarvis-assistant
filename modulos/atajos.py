"""Atajos de teclado globales (Windows).

Funcionan aunque el asistente esté en segundo plano. Por defecto:

    Ctrl+Shift+J  -> mostrar / ocultar el orbe
    Ctrl+Shift+S  -> callar a Jarvis

No usa dependencias nuevas: `RegisterHotKey` de la API de Windows y un bucle de mensajes
en un hilo propio.
"""
from __future__ import annotations

import atexit
import ctypes
import threading
from ctypes import wintypes

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008

WM_HOTKEY = 0x0312
WM_QUIT = 0x0012

_MODIFICADORES = {
    "ctrl": MOD_CONTROL, "control": MOD_CONTROL,
    "alt": MOD_ALT,
    "shift": MOD_SHIFT,
    "win": MOD_WIN, "windows": MOD_WIN,
}

_TECLAS = {chr(c): 0x41 + (c - ord("a")) for c in range(ord("a"), ord("z") + 1)}
_TECLAS.update({f"f{n}": 0x6F + n for n in range(1, 13)})
_TECLAS.update({"space": 0x20, "espacio": 0x20, "esc": 0x1B, "escape": 0x1B})

_callbacks = {}
_ids = {}
_registrados = []
_hilo = None
_parar = False


def _parsear(atajo):
    """'ctrl+shift+j' -> (modificadores, código de tecla) o (None, None) si no se entiende."""
    partes = [p.strip().lower() for p in str(atajo).split("+") if p.strip()]
    if not partes:
        return None, None
    modificadores = 0
    for parte in partes[:-1]:
        if parte not in _MODIFICADORES:
            return None, None
        modificadores |= _MODIFICADORES[parte]
    tecla = _TECLAS.get(partes[-1])
    return (modificadores, tecla) if tecla else (None, None)


def _bucle():
    user32 = ctypes.windll.user32
    mensaje = wintypes.MSG()
    while not _parar:
        # Bloquea hasta que llegue un mensaje (o se pida salir con PostThreadMessage).
        resultado = user32.GetMessageW(ctypes.byref(mensaje), None, 0, 0)
        if resultado in (0, -1):
            break
        if mensaje.message == WM_HOTKEY:
            funcion = _callbacks.get(int(mensaje.wParam))
            if funcion is not None:
                try:
                    funcion()
                except Exception as e:  # noqa: BLE001
                    print(f"[atajos] error en el atajo: {e}")


def registrar(nombre, atajo, funcion):
    """Registra un atajo (aún sin activarlo). Devuelve True si la combinación es válida."""
    modificadores, tecla = _parsear(atajo)
    if tecla is None:
        print(f"[atajos] no entiendo el atajo '{atajo}' ({nombre}).")
        return False
    identificador = len(_ids) + 1
    _ids[nombre] = (identificador, modificadores, tecla)
    _callbacks[identificador] = funcion
    return True


def iniciar():
    """Activa todos los atajos registrados en un hilo con su propio bucle de mensajes."""
    global _hilo
    if _hilo is not None and _hilo.is_alive():
        return True
    if not _ids:
        return False

    def arrancar():
        user32 = ctypes.windll.user32
        for nombre, (identificador, modificadores, tecla) in _ids.items():
            if user32.RegisterHotKey(None, identificador, modificadores, tecla):
                _registrados.append(identificador)
            else:
                print(f"[atajos] no he podido usar la combinación de '{nombre}': "
                      f"ya la usa otro programa (o hay otro Jarvis abierto).")

    hilo = threading.Thread(target=_preparar_y_escuchar, args=(arrancar,), daemon=True)
    hilo.start()
    _hilo = hilo
    return True


def _preparar_y_escuchar(registrar_todo):
    """Registra los atajos dentro del hilo que luego escucha (así el mensaje llega aquí)."""
    # Forzar la cola de mensajes de ESTE hilo antes de registrar los atajos.
    mensaje = wintypes.MSG()
    ctypes.windll.user32.PeekMessageW(ctypes.byref(mensaje), None, 0, 0, 0)
    registrar_todo()
    _bucle()


def detener():
    global _parar
    _parar = True
    try:
        ctypes.windll.user32.PostThreadMessageW(_hilo.ident, WM_QUIT, 0, 0)
    except Exception:  # noqa: BLE001
        pass


def _limpiar():
    for identificador in _registrados:
        try:
            ctypes.windll.user32.UnregisterHotKey(None, identificador)
        except Exception:  # noqa: BLE001
            pass


atexit.register(_limpiar)
