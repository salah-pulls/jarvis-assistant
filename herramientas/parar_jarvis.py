"""Cierra todas las copias de Jarvis que estén abiertas.

    python herramientas/parar_jarvis.py             # cierra y dice cuántas había
    python herramientas/parar_jarvis.py --comprobar  # solo mira, sin cerrar

Sirve cuando "Jarvis, apágate" no termina de apagarlo: casi siempre es que hay una
segunda copia abierta (por ejemplo, una que quedó de antes) que sigue escuchando.
"""
from __future__ import annotations

import sys

import psutil


def copias():
    """Procesos que están ejecutando main.py del proyecto."""
    encontrados = []
    for proceso in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            orden = " ".join(proceso.info.get("cmdline") or [])
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
        if not orden:
            continue
        bajo = orden.lower()
        if "main.py" in bajo and "jarvis" in bajo:
            encontrados.append((proceso.info["pid"], proceso.info.get("name", "?")))
    return encontrados


def main():
    abiertas = copias()
    if not abiertas:
        print("No hay ningún Jarvis funcionando.")
        return 0

    print(f"Jarvis abierto: {len(abiertas)} copia(s)")
    for identificador, nombre in abiertas:
        print(f"  pid {identificador}  ({nombre})")

    if "--comprobar" in sys.argv:
        return 0

    cerradas = 0
    for identificador, _ in abiertas:
        try:
            proceso = psutil.Process(identificador)
            proceso.terminate()
            try:
                proceso.wait(timeout=5)
            except psutil.TimeoutExpired:
                proceso.kill()
            cerradas += 1
        except Exception as e:  # noqa: BLE001
            print(f"  no pude cerrar {identificador}: {e}")

    print(f"Cerradas {cerradas} copia(s). Ya puedes abrir Jarvis otra vez.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
