"""Dictado: lo que hablas se escribe en el programa que tengas delante.

Se activa con "Jarvis, dicta" y se termina diciendo "fin" (o "para").

Escribe con la API de Windows (SendInput con caracteres Unicode), así respeta tildes y
ñ sin depender de `pyautogui` ni de pegar en el portapapeles.
"""
from __future__ import annotations

import ctypes
import time
from ctypes import wintypes

from modulos.texto import normalizar

user32 = ctypes.windll.user32

_INPUT_KEYBOARD = 1
_KEYEVENTF_UNICODE = 0x0004
_KEYEVENTF_KEYUP = 0x0002

# Palabras que terminan el dictado (no se escriben).
_FIN = {"fin", "fin del dictado", "para", "basta", "ya esta", "termina", "terminar",
        "se acabo", "corto"}


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.c_void_p)]


class _MOUSEINPUT(ctypes.Structure):
    # Es la estructura más grande de la unión: marca el tamaño de INPUT (40 bytes en x64).
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_void_p)]


class _HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD),
                ("wParamH", wintypes.WORD)]


class _UNION(ctypes.Union):
    _fields_ = [("mi", _MOUSEINPUT), ("ki", _KEYBDINPUT), ("hi", _HARDWAREINPUT)]


class _INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _UNION)]


def _unidades(texto):
    """Carácter -> códigos UTF-16 (una tilde es un código, un emoji puede ser dos)."""
    codigos = []
    for caracter in texto:
        crudo = caracter.encode("utf-16-le")
        for inicio in range(0, len(crudo), 2):
            codigos.append(int.from_bytes(crudo[inicio:inicio + 2], "little"))
    return codigos


def eventos_tecla(texto):
    """[(código, flags)] con pulsación y suelta por cada carácter (para poder probarlo)."""
    eventos = []
    for codigo in _unidades(texto or ""):
        eventos.append((codigo, _KEYEVENTF_UNICODE))
        eventos.append((codigo, _KEYEVENTF_UNICODE | _KEYEVENTF_KEYUP))
    return eventos


def escribir(texto):
    """Escribe el texto en la ventana activa. Devuelve True si Windows lo aceptó."""
    eventos = eventos_tecla(texto)
    if not eventos:
        return False

    arreglo = (_INPUT * len(eventos))()
    for indice, (codigo, flags) in enumerate(eventos):
        arreglo[indice].type = _INPUT_KEYBOARD
        arreglo[indice].ki = _KEYBDINPUT(wVk=0, wScan=codigo, dwFlags=flags,
                                         time=0, dwExtraInfo=None)

    enviados = user32.SendInput(len(eventos), arreglo, ctypes.sizeof(_INPUT))
    return enviados == len(eventos)


def es_fin(texto):
    """True si lo dicho es una orden para terminar el dictado."""
    limpio = normalizar(texto).strip(" .,!?;:")
    return limpio in _FIN or limpio.startswith("fin del dictado")


def dictar(orbe=None, maximo=20, decir=None):
    """Bucle de dictado: escucha, transcribe y escribe hasta que digas "fin"."""
    from modulos import diagnostico, stt

    if decir is None:
        from modulos.tts import decir as decir_tts
        decir = decir_tts

    decir("Dictado activo. Di fin para terminar.")
    time.sleep(0.4)  # que no se grabe el final de su propia voz

    escritas = 0
    try:
        with stt.microfono as fuente:
            while escritas < maximo:
                if hasattr(stt, "_latir"):
                    stt._latir()  # que el vigilante sepa que seguimos trabajando
                audio = stt._grabar_frase(orbe, fuente)
                if audio is None:
                    continue
                texto = stt._transcribir(audio)
                if not texto:
                    continue
                if es_fin(texto):
                    break
                if escribir(texto + " "):
                    escritas += 1
                else:
                    decir("No he podido escribir en esa ventana.")
                    break
    except Exception as e:  # noqa: BLE001
        print(f"[dictado] se cortó: {e}")
        diagnostico.anotar(f"dictado: {e}")
        decir("Se ha cortado el dictado.")
        return escritas

    diagnostico.anotar(f"dictado: {escritas} frase(s)")
    if escritas:
        decir(f"Dictado terminado: {escritas} frase." if escritas == 1
              else f"Dictado terminado: {escritas} frases.")
    else:
        decir("No he escrito nada.")
    return escritas
