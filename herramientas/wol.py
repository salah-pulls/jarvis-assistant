"""Wake-on-LAN: encender el equipo desde otro dispositivo de la red.

Desde el móvil no se ejecuta esto (el móvil no tiene Python): se usa una app gratuita
tipo "Wake On Lan" con los datos que imprime `python herramientas/wol.py`.

Este script sirve para:
  - ver la MAC y la IP del equipo,
  - probar el paquete mágico desde otro PC de la casa.
"""
from __future__ import annotations

import socket
import sys
import time

MAC = "40-A8-F0-CA-03-83"   # tarjeta "Ethernet" (la de la red de casa)
PUERTO = 9


def paquete(mac=MAC):
    """Paquete mágico: 6 bytes 0xFF + la MAC repetida 16 veces."""
    limpio = mac.replace("-", "").replace(":", "").replace(".", "").strip()
    if len(limpio) != 12:
        raise ValueError(f"MAC rara: {mac}")
    crudo = bytes.fromhex(limpio)
    return b"\xff" * 6 + crudo * 16


def enviar(mac=MAC, ip="255.255.255.255", puerto=PUERTO, veces=3):
    """Manda el paquete mágico. Devuelve cuántos envíos hizo."""
    datos = paquete(mac)
    enviados = 0
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for _ in range(veces):
            try:
                sock.sendto(datos, (ip, puerto))
                enviados += 1
            except Exception as e:  # noqa: BLE001
                print(f"No pude enviar: {e}")
            time.sleep(0.2)
    return enviados


def datos_equipo():
    """MAC, IP local y puerta de enlace (lo que hay que poner en la app del móvil)."""
    info = {"mac": MAC, "ip": "?", "puerta": "?"}
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("192.168.1.1", 9))
            info["ip"] = sock.getsockname()[0]
    except Exception:  # noqa: BLE001
        pass
    return info


def main():
    info = datos_equipo()
    print("Datos para la app del móvil (Wake On Lan):")
    print(f"  MAC:              {info['mac']}")
    print(f"  IP del equipo:    {info['ip']}")
    print(f"  Puerto:           {PUERTO}")
    print()
    print("Prueba desde otro dispositivo de la red:")
    print(f"  python herramientas/wol.py --enviar")
    if "--enviar" in sys.argv:
        enviados = enviar()
        print(f"Paquete mágico enviado {enviados} vez/veces.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
