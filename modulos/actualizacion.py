"""Aviso de actualización: al recargarse el código, decir qué se ha instalado.

Cuando Jarvis detecta un cambio y se reinicia, deja anotado qué archivos cambiaron. Al
arrancar de nuevo, lee esa nota y lo cuenta en voz alta en términos entendibles.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from config import settings

ARCHIVO = settings.CARPETA_DATOS / "actualizacion.json"

# Archivo -> de qué se encarga (para decirlo sin nombres técnicos).
DESCRIPCIONES = {
    "stt.py": "la escucha y el micrófono",
    "tts.py": "la voz",
    "cerebro.py": "las órdenes que entiende",
    "conversacion.py": "la forma de conversar",
    "briefing.py": "el resumen del día",
    "agenda.py": "la agenda",
    "google_calendar.py": "la conexión con Google Calendar",
    "telegram.py": "el bot de Telegram",
    "portero.py": "el encendido desde el móvil",
    "vigilante.py": "los avisos de aplicaciones",
    "dictado.py": "el dictado",
    "control.py": "el control del ordenador (ratón y teclado)",
    "pantalla.py": "la lectura de la pantalla (OCR)",
    "accesibilidad.py": "los botones por accesibilidad",
    "recetas.py": "las recetas de cocina",
    "ordenes.py": "las órdenes propias (rutinas)",
    "correo.py": "el correo",
    "cine.py": "el cine y las carteleras",
    "launchers.py": "los juegos de Steam y Epic",
    "escaner_apps.py": "el escáner de aplicaciones",
    "busqueda.py": "la búsqueda en internet",
    "internet.py": "divisas y criptomonedas",
    "clima.py": "el tiempo",
    "memoria.py": "la memoria",
    "recordatorios.py": "los recordatorios",
    "ventanas.py": "las ventanas",
    "recarga.py": "la actualización automática",
    "settings.py": "los ajustes",
    "main.py": "el arranque",
    "ajustes.py": "el panel de ajustes",
    "prueba_general.py": "la prueba general",
}


def describir(motivos):
    """Lista de archivos -> 'la voz y la escucha' en lenguaje normal."""
    partes = []
    for ruta in motivos or []:
        nombre = str(ruta).replace("\\", "/").split("/")[-1]
        texto = DESCRIPCIONES.get(nombre)
        if texto and texto not in partes:
            partes.append(texto)
    if not partes:
        if motivos:
            return "varios archivos internos"
        return ""
    if len(partes) > 3:
        return "varias partes del asistente"
    if len(partes) == 1:
        return partes[0]
    return ", ".join(partes[:-1]) + " y " + partes[-1]


def registrar(motivos):
    """Deja anotado qué cambió (lo llama Jarvis justo antes de reiniciarse).

    Se ignoran los archivos de `tests/`: cambian el comportamiento de las pruebas, no el
    del asistente, y no merecen un aviso de "actualización".
    """
    utiles = [str(m) for m in (motivos or [])
              if "tests" not in str(m).replace("\\", "/").split("/")]
    if not utiles:
        return False
    try:
        ARCHIVO.parent.mkdir(parents=True, exist_ok=True)
        ARCHIVO.write_text(json.dumps({
            "cambios": utiles,
            "cuando": datetime.now().isoformat(timespec="seconds"),
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        return True
    except Exception as e:  # noqa: BLE001
        print(f"[actualización] no pude anotarla: {e}")
        return False


def pendiente(ruta=None):
    """Lo anotado en la última actualización, o None."""
    ruta = ARCHIVO if ruta is None else ruta
    try:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(datos, dict) or not datos.get("cambios"):
        return None
    return datos


def anunciar(decir, ruta=None):
    """Si había una actualización pendiente, la cuenta y la borra. Devuelve el texto."""
    ruta = ARCHIVO if ruta is None else ruta
    datos = pendiente(ruta)
    if not datos:
        return ""
    detalle = describir(datos.get("cambios"))
    mensaje = ("Se ha instalado una actualización."
               + (f" Incluye mejoras en {detalle}." if detalle else ""))
    try:
        decir(mensaje)
    except Exception as e:  # noqa: BLE001
        print(f"[actualización] no pude avisar: {e}")
    try:
        ruta.unlink(missing_ok=True)
    except Exception:  # noqa: BLE001
        pass
    return mensaje
