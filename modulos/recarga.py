"""Recarga automática: si cambia el código, Jarvis se reinicia solo.

Vigila la fecha de modificación de los `.py` y del `.env`. Cuando detecta cambios y estos
se quedan quietos unos segundos (para no reiniciar a mitad de guardar), avisa para que el
bucle principal se reinicie de forma limpia.

No sustituye módulos en caliente (con hilos, micrófono y OpenGL eso es una fuente de fallos):
reinicia el programa entero, que en la práctica tarda un par de segundos.
"""
from __future__ import annotations

import threading
import time
from pathlib import Path

# Evita reinicios en bucle si el código nuevo está roto.
MAX_RECARGAS = 3
VENTANA_RECARGAS = 300.0  # segundos


def huella(raiz):
    """{ruta: fecha de modificación} de lo que nos interesa vigilar."""
    datos = {}
    for ruta in Path(raiz).rglob("*.py"):
        if "__pycache__" in ruta.parts or ".verify_tmp" in ruta.parts:
            continue
        try:
            datos[str(ruta)] = ruta.stat().st_mtime
        except OSError:
            continue
    for nombre in (".env",):
        ruta = Path(raiz) / nombre
        if ruta.exists():
            try:
                datos[str(ruta)] = ruta.stat().st_mtime
            except OSError:
                pass
    return datos


def cambios(antes, ahora):
    """Lista de archivos nuevos, modificados o borrados."""
    cambiados = [k for k, valor in ahora.items() if antes.get(k) != valor]
    borrados = [k for k in antes if k not in ahora]
    return sorted(cambiados + borrados)


def puede_recargar(historial, ahora=None, maximo=MAX_RECARGAS, ventana=VENTANA_RECARGAS):
    """True si no hemos reiniciado demasiadas veces seguidas."""
    ahora = time.time() if ahora is None else ahora
    recientes = [momento for momento in historial if ahora - momento < ventana]
    return len(recientes) < maximo


def nombres_cortos(rutas, cuantos=3):
    """'stt.py, tts.py' a partir de rutas completas (para el registro)."""
    cortos = [Path(r).name for r in rutas[:cuantos]]
    if len(rutas) > cuantos:
        cortos.append(f"y {len(rutas) - cuantos} más")
    return ", ".join(cortos)


def vigilar(raiz, al_cambiar, intervalo=2.0, estabilidad=3.0, parar=None):
    """Hilo: avisa de los cambios cuando llevan 'estabilidad' segundos quietos."""
    base = huella(raiz)
    pendientes = []
    desde = 0.0
    while parar is None or not parar.is_set():
        time.sleep(intervalo)
        actual = huella(raiz)
        nuevos = cambios(base, actual)
        if nuevos:
            base = actual
            pendientes = sorted(set(pendientes) | set(nuevos))
            desde = time.time()
            continue
        if pendientes and (time.time() - desde) >= estabilidad:
            cambiados, pendientes, desde = pendientes, [], 0.0
            try:
                al_cambiar(cambiados)
            except Exception as e:  # noqa: BLE001
                print(f"[recarga] no pude avisar del cambio: {e}")


def iniciar(raiz, al_cambiar, intervalo=2.0, estabilidad=3.0):
    """Arranca la vigilancia en segundo plano. Devuelve el hilo."""
    hilo = threading.Thread(target=vigilar, args=(raiz, al_cambiar),
                            kwargs={"intervalo": intervalo, "estabilidad": estabilidad},
                            name="Recarga", daemon=True)
    hilo.start()
    return hilo
