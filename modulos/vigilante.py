"""Avisos al móvil de lo que pasa en el PC.

- **Equipo encendido**: al arrancar (solo si el PC se acaba de encender, para no repetir el
  aviso cada vez que reinicias Jarvis).
- **Aplicaciones**: cuando aparece una ventana nueva de un programa (Chrome, WhatsApp,
  Steam...), manda un mensaje con el nombre.

Necesita Telegram configurado (`TELEGRAM_TOKEN` y `TELEGRAM_CHAT_ID` en el .env).
"""
from __future__ import annotations

import ctypes
import os
import threading
import time
from ctypes import wintypes

from config import settings
from modulos import diagnostico, telegram

user32 = ctypes.windll.user32

_hilo = None
_parar = threading.Event()

# Ventanas del sistema que no interesan (se abren solas y no son "una aplicación").
_TITULOS_IGNORADOS = {
    "program manager", "default ime", "msctfime ui", "windows input experience",
    "cortana", "search", "lockapp", "settings", "configuración de entrada",
}
_PROCESOS_IGNORADOS = {
    "textinputhost.exe", "shellexperiencehost.exe", "searchhost.exe", "lockapp.exe",
    "startmenuexperiencehost.exe", "applicationframehost.exe", "dwm.exe",
    "explorer.exe", "python.exe", "pythonw.exe", "jarvisassistant.exe",
}


def _ventanas():
    """{pid: título} de las ventanas visibles con título."""
    encontradas = {}

    def visita(hwnd, extra):
        if not user32.IsWindowVisible(hwnd):
            return True
        largo = user32.GetWindowTextLengthW(hwnd)
        if largo <= 0:
            return True
        bufer = ctypes.create_unicode_buffer(largo + 1)
        user32.GetWindowTextW(hwnd, bufer, largo + 1)
        titulo = bufer.value.strip()
        if not titulo or titulo.lower() in _TITULOS_IGNORADOS:
            return True
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value:
            encontradas.setdefault(pid.value, titulo)
        return True

    prototipo = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows(prototipo(visita), 0)
    return encontradas


def _nombre_proceso(pid):
    try:
        import psutil
        return psutil.Process(pid).name()
    except Exception:  # noqa: BLE001
        return "un programa"


def _nuevas(conocidas, actuales, ignorar=()):
    """Pids nuevos que merecen aviso: [(pid, título)]."""
    resultado = []
    for pid, titulo in actuales.items():
        if pid in conocidas or pid in ignorar:
            continue
        if _nombre_proceso(pid).lower() in _PROCESOS_IGNORADOS:
            continue
        resultado.append((pid, titulo))
    return resultado


# ------------------------------------------------------------------ avisos
def es_arranque_del_pc(minutos=10):
    """True si el equipo se encendió hace menos de X minutos."""
    try:
        import psutil
        return (time.time() - psutil.boot_time()) < minutos * 60
    except Exception:  # noqa: BLE001
        return False


def avisar_arranque(forzar=False):
    """Manda 'PC encendido' al móvil (solo si el equipo acaba de arrancar)."""
    if not telegram.configurado():
        return False
    if not forzar and not es_arranque_del_pc():
        return False
    from datetime import datetime
    hora = datetime.now().strftime("%H:%M")
    enviado = telegram.enviar(f"🖥️ Equipo encendido a las {hora}.")
    if enviado:
        diagnostico.anotar("aviso: equipo encendido")
    return enviado


def _bucle(intervalo=None):
    intervalo = intervalo or getattr(settings, "VIGILANTE_INTERVALO", 3.0)
    ignorar = {os.getpid()}
    conocidas = set(_ventanas())
    while not _parar.is_set():
        time.sleep(intervalo)
        if not telegram.configurado():
            continue
        try:
            actuales = _ventanas()
        except Exception as e:  # noqa: BLE001
            print(f"[vigilante] no pude mirar las ventanas: {e}")
            continue

        for _pid, titulo in _nuevas(conocidas, actuales, ignorar):
            nombre = titulo or "una aplicación"
            if telegram.enviar(f"🪟 Se ha abierto: {nombre}"):
                diagnostico.anotar(f"aviso: abierto {nombre}")
            time.sleep(0.5)  # no encadenar mensajes de golpe

        conocidas = set(actuales)


def iniciar():
    """Arranca el vigilante de aplicaciones (si Telegram está configurado)."""
    global _hilo
    if not telegram.configurado():
        return False
    if _hilo is not None and _hilo.is_alive():
        return True
    _parar.clear()
    _hilo = threading.Thread(target=_bucle, name="Vigilante", daemon=True)
    _hilo.start()
    print("[vigilante] avisando al móvil de las aplicaciones que se abren.")
    diagnostico.anotar("vigilante de aplicaciones activado")
    return True


def detener():
    _parar.set()
