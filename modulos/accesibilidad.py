"""Botones y controles por nombre usando la accesibilidad de Windows (UI Automation).

Complementa al OCR:
  - En programas normales (Chrome, Word, Telegram, el Explorador…) cada botón tiene un
    nombre accesible aunque solo se vea un icono. Aquí se buscan por nombre y se pulsan.
  - En juegos no hay árbol de accesibilidad: ahí se usa el OCR (modulos/pantalla.py).

Nunca escribe ni manda teclas: solo pulsa el control que encuentra.
"""
from __future__ import annotations

import ctypes
import time

from modulos import diagnostico

TIPO_BOTON = ("ButtonControl", "MenuItemControl", "TabItemControl", "ListItemControl",
              "CheckBoxControl", "RadioButtonControl", "HyperlinkControl",
              "SplitButtonControl")

PROFUNDIDAD = 5
ESPERA = 1.0


def disponible():
    try:
        import uiautomation  # noqa: F401
    except Exception:  # noqa: BLE001
        return False
    return True


def _auto():
    import uiautomation as auto

    auto.SetGlobalSearchTimeout(ESPERA)
    return auto


def ventana_activa():
    """Control de la ventana que tiene el foco, o None."""
    if not disponible():
        return None
    auto = _auto()
    try:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return None
        return auto.ControlFromHandle(hwnd)
    except Exception as e:  # noqa: BLE001
        print(f"[accesibilidad] no pude coger la ventana activa: {e}")
        return None


def _recorrer(control, profundidad=0):
    """Recorre el árbol devolviendo controles (con tope de profundidad)."""
    if profundidad > PROFUNDIDAD:
        return
    try:
        hijos = control.GetChildren()
    except Exception:  # noqa: BLE001
        return
    for hijo in hijos:
        yield hijo
        yield from _recorrer(hijo, profundidad + 1)


def _nombre(control):
    try:
        return (control.Name or "").strip()
    except Exception:  # noqa: BLE001
        return ""


def botones(ventana=None):
    """[(nombre, tipo)] de los controles pulsables con nombre en la ventana activa."""
    raiz = ventana if ventana is not None else ventana_activa()
    if raiz is None:
        return []
    encontrados = []
    vistos = set()
    for control in _recorrer(raiz):
        try:
            tipo = control.ControlTypeName
        except Exception:  # noqa: BLE001
            continue
        if tipo not in TIPO_BOTON:
            continue
        nombre = _nombre(control)
        if not nombre or (nombre.lower(), tipo) in vistos:
            continue
        vistos.add((nombre.lower(), tipo))
        encontrados.append((nombre, tipo))
    return encontrados


def listar(ventana=None):
    """Frase con los botones que se ven."""
    lista = botones(ventana)
    if not lista:
        return "No veo botones en esta ventana (o no los puedo leer)."
    nombres = [nombre for nombre, _ in lista][:12]
    return f"Veo {len(lista)} botones: " + ", ".join(nombres) + "."


def buscar(nombre, ventana=None):
    """Control pulsable cuyo nombre coincida con el pedido (o lo contenga)."""
    if not disponible():
        return None
    objetivo = _normalizar(nombre)
    raiz = ventana if ventana is not None else ventana_activa()
    if raiz is None:
        return None

    candidatos = []
    for control in _recorrer(raiz):
        try:
            if control.ControlTypeName not in TIPO_BOTON:
                continue
            texto = _nombre(control)
            if not texto:
                continue
            limpio = _normalizar(texto)
            if limpio == objetivo:
                return control
            if objetivo in limpio:
                candidatos.append((len(limpio), control))
        except Exception:  # noqa: BLE001
            continue

    if candidatos:
        candidatos.sort(key=lambda par: par[0])
        return candidatos[0][1]
    return None


def _normalizar(texto):
    from modulos.texto import normalizar
    return normalizar(texto or "")


def pulsar(nombre):
    """Pulsa el botón con ese nombre. Devuelve la frase para decir."""
    if not disponible():
        return ""
    control = buscar(nombre)
    if control is None:
        return ""

    texto = _nombre(control) or nombre
    try:
        try:
            control.GetInvokePattern().Invoke()
        except Exception:  # noqa: BLE001  # algunos botones no admiten Invoke
            control.Click(simulateMove=False)
        time.sleep(0.15)
    except Exception as e:  # noqa: BLE001
        return f"He encontrado «{texto}» pero no he podido pulsarlo: {e}"

    try:
        diagnostico.anotar(f"accesibilidad: pulsado «{texto[:40]}»")
    except Exception:  # noqa: BLE001
        pass
    return f"Pulsado «{texto[:40]}»."


def ejecutar(accion, parametro=""):
    if accion in ("pulsar_boton", "pulsar_boton_uia"):
        return pulsar(parametro)
    if accion in ("listar_botones", "botones_ventana"):
        return listar()
    return ""
