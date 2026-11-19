"""Control del PC: qué hay abierto, escribir, pulsar teclas y manejar el ratón.

Se usa desde el cerebro (voz o Telegram). Todo queda anotado en el registro para que se
pueda ver qué se ha hecho y cuándo.
"""
from __future__ import annotations

import ctypes
import re
import time
from ctypes import wintypes

import psutil

from modulos import diagnostico, dictado

user32 = ctypes.WinDLL("user32", use_last_error=True)

# Ventanas del sistema que no interesan al usuario.
TITULOS_IGNORADOS = {
    "", "Program Manager", "Default IME", "MSCTFIME UI", "Configuración de entrada",
    "Inicio", "Search", "Buscar", "Windows Input Experience",
}

# Cómo se llaman las teclas en pyautogui.
TECLAS = {
    "enter": "enter", "intro": "enter", "retorno": "enter",
    "tab": "tab", "tabulador": "tab",
    "esc": "escape", "escape": "escape", "salir": "escape",
    "espacio": "space", "space": "space",
    "borrar": "backspace", "backspace": "backspace",
    "suprimir": "delete", "supr": "delete", "delete": "delete",
    "arriba": "up", "abajo": "down", "izquierda": "left", "derecha": "right",
    "inicio": "home", "fin": "end",
    "subir": "pageup", "avanzar": "pagedown",
    "windows": "win", "win": "win", "menu": "apps",
    "imprimir": "printscreen", "captura": "printscreen",
}


def _proceso(pid):
    try:
        return psutil.Process(pid).name()
    except Exception:  # noqa: BLE001
        return ""


def ventanas(limite=40):
    """[(título, proceso)] de las ventanas visibles, sin repetir."""
    encontradas = []
    vistos = set()

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def _visitar(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        largo = user32.GetWindowTextLengthW(hwnd)
        if largo <= 0:
            return True
        buffer = ctypes.create_unicode_buffer(largo + 1)
        user32.GetWindowTextW(hwnd, buffer, largo + 1)
        titulo = buffer.value.strip()
        if titulo in TITULOS_IGNORADOS:
            return True
        proceso = ""
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value:
            proceso = _proceso(pid.value)
        clave = (titulo.lower(), proceso.lower())
        if clave in vistos:
            return True
        vistos.add(clave)
        encontradas.append((titulo, proceso))
        return len(encontradas) < limite

    try:
        user32.EnumWindows(_visitar, 0)
    except Exception as e:  # noqa: BLE001
        print(f"[control] no pude listar las ventanas: {e}")
    return encontradas


def listar_ventanas(limite=12):
    """Frase con lo que hay abierto (sin repetir programas)."""
    abiertas = ventanas()
    if not abiertas:
        return "No veo ninguna ventana abierta."

    programas = []
    for titulo, proceso in abiertas:
        nombre = (proceso or "").replace(".exe", "") or titulo.split(" - ")[-1]
        if nombre and nombre not in programas:
            programas.append(nombre)
        if len(programas) >= limite:
            break

    detalle = []
    for titulo, proceso in abiertas[:limite]:
        nombre = (proceso or "").replace(".exe", "")
        corto = titulo if len(titulo) <= 45 else titulo[:42] + "..."
        detalle.append(f"{nombre}: {corto}" if nombre else corto)

    texto = f"Tienes {len(abiertas)} ventanas abiertas: " + ", ".join(programas) + "."
    if detalle:
        texto += " En detalle: " + "; ".join(detalle) + "."
    return texto


def _pyautogui():
    import pyautogui

    pyautogui.FAILSAFE = False  # que no aborte si el ratón pasa por una esquina
    pyautogui.PAUSE = 0.05
    return pyautogui


def _anotar(accion):
    try:
        diagnostico.anotar(f"control: {accion}")
    except Exception:  # noqa: BLE001
        pass


def escribir(texto, intro=False):
    """Escribe en la ventana activa (respeta tildes y eñes)."""
    if not texto:
        return "No me has dicho qué escribir."
    dictado.escribir(texto)
    if intro:
        _pyautogui().press("enter")
    _anotar(f"escribir ({len(texto)} caracteres)")
    return "Escrito."


def pulsar(tecla):
    """Pulsa una tecla o combinación: 'enter', 'tab', 'ctrl+s', 'alt+f4'."""
    limpio = (tecla or "").strip().lower()
    if not limpio:
        return "No me has dicho qué tecla."

    if "+" in limpio:
        partes = [p.strip() for p in limpio.split("+") if p.strip()]
        partes = [TECLAS.get(p, p) for p in partes]
        try:
            _pyautogui().hotkey(*partes)
        except Exception as e:  # noqa: BLE001
            return f"No he podido pulsar {tecla}: {e}"
        _anotar(f"pulsar {limpio}")
        return f"Pulsado {limpio}."

    nombre = TECLAS.get(limpio, limpio)
    try:
        _pyautogui().press(nombre)
    except Exception as e:  # noqa: BLE001
        return f"No he podido pulsar {tecla}: {e}"
    _anotar(f"pulsar {limpio}")
    return f"Pulsado {limpio}."


def _coordenadas(parametro):
    """'800,400' o '800 400' -> (800, 400) o (None, None)."""
    numeros = re.findall(r"\d+", parametro or "")
    if len(numeros) >= 2:
        return int(numeros[0]), int(numeros[1])
    return None, None


def clic(parametro="", veces=1):
    """Clic del ratón: en unas coordenadas o donde esté ahora."""
    limpio = (parametro or "").lower()
    x, y = _coordenadas(limpio)
    raton = _pyautogui()

    boton = "right" if any(p in limpio for p in ("derecho", "derecha", "secundario")) else "left"
    if "doble" in limpio:
        veces = 2
    if any(p in limpio for p in ("triple",)):
        veces = 3

    try:
        if x is not None:
            raton.moveTo(x, y, duration=0.15)
        for _ in range(veces):
            raton.click(button=boton)
    except Exception as e:  # noqa: BLE001
        return f"No he podido hacer clic: {e}"

    donde = f" en {x},{y}" if x is not None else " donde estaba el ratón"
    _anotar(f"clic {boton}{donde} x{veces}")
    return f"Clic {boton}{donde}."


def mover(x, y):
    try:
        _pyautogui().moveTo(int(x), int(y), duration=0.2)
    except Exception as e:  # noqa: BLE001
        return f"No he podido mover el ratón: {e}"
    _anotar(f"mover ratón a {x},{y}")
    return f"Ratón en {x},{y}."


def enfocar(texto):
    """Trae al frente la primera ventana cuyo título o programa contenga el texto."""
    buscado = (texto or "").strip().lower()
    if not buscado:
        return "No me has dicho qué ventana."

    objetivo = {}

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def _visitar(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        largo = user32.GetWindowTextLengthW(hwnd)
        if largo <= 0:
            return True
        buffer = ctypes.create_unicode_buffer(largo + 1)
        user32.GetWindowTextW(hwnd, buffer, largo + 1)
        titulo = buffer.value.strip()
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        proceso = _proceso(pid.value) if pid.value else ""
        if buscado in titulo.lower() or buscado in proceso.lower():
            objetivo["hwnd"] = hwnd
            objetivo["titulo"] = titulo
            return False
        return True

    try:
        user32.EnumWindows(_visitar, 0)
    except Exception as e:  # noqa: BLE001
        return f"No he podido buscar la ventana: {e}"

    if not objetivo:
        return f"No veo ninguna ventana de «{texto}»."

    hwnd = objetivo["hwnd"]
    try:
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        user32.SetForegroundWindow(hwnd)
        time.sleep(0.2)
    except Exception as e:  # noqa: BLE001
        return f"He encontrado «{objetivo['titulo']}» pero no he podido traerla: {e}"

    _anotar(f"enfocar {objetivo['titulo'][:40]}")
    return f"«{objetivo['titulo'][:60]}» al frente."


def ejecutar(accion, parametro=""):
    """Atajo para el cerebro: una acción por su nombre."""
    accion = (accion or "").lower()
    if accion in ("listar_ventanas", "ventanas_abiertas"):
        return listar_ventanas()
    if accion == "escribir":
        return escribir(parametro)
    if accion in ("pulsar", "pulsar_tecla"):
        return pulsar(parametro)
    if accion == "clic":
        return clic(parametro)
    if accion == "enfocar_ventana":
        return enfocar(parametro)
    return "No sé hacer eso con el ordenador."
