"""Lanzadores de juegos (Steam, Epic): detectarlos y sacar sus juegos.

Cada lanzador guarda su lista a su manera:

- **Steam**: `steamapps/libraryfolders.vdf` dice dónde están las bibliotecas y en cada una
  hay `appmanifest_<appid>.acf` con el nombre y si está instalado. Se lanza con
  `steam://rungameid/<appid>`.
- **Epic**: manifiestos en `%ProgramData%\\Epic\\EpicGamesLauncher\\Data\\Manifests\\*.item`
  (JSON con DisplayName y AppName). Se lanza con
  `com.epicgames.launcher://apps/<AppName>?action=launch&silent=true`.

Estos juegos NO salen en `Get-StartApps` porque no crean accesos en el menú Inicio; por eso
el escáner de aplicaciones no los veía (Fortnite, Rocket League, Steam...).
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

# Bit de Steam que marca "instalado del todo".
_STEAM_INSTALADO = 4


def _leer_texto(ruta):
    try:
        return Path(ruta).read_text(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        return ""


def _pares_vdf(texto):
    """Saca los pares "clave" "valor" del formato VDF de Valve."""
    return re.findall(r'"([^"]+)"\s+"([^"]*)"', texto)


def rutas_steam():
    """Carpetas de Steam (la principal y las bibliotecas extra)."""
    principal = None
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as clave:
            principal = winreg.QueryValueEx(clave, "SteamPath")[0]
    except Exception:  # noqa: BLE001
        principal = None

    candidatas = [principal,
                  r"C:\Program Files (x86)\Steam",
                  r"C:\Program Files\Steam",
                  r"D:\Steam"]
    principal = next((Path(c) for c in candidatas if c and Path(c, "steamapps").is_dir()), None)
    if principal is None:
        return []

    rutas = [principal]
    for clave, valor in _pares_vdf(_leer_texto(principal / "steamapps" / "libraryfolders.vdf")):
        if clave.lower() == "path" and valor:
            ruta = Path(valor.replace("\\\\", "\\"))
            if ruta.is_dir() and ruta not in rutas:
                rutas.append(ruta)
    return rutas


def leer_acf(ruta):
    """appmanifest_<id>.acf -> {nombre, appid, installdir, instalado}."""
    texto = _leer_texto(ruta)
    datos = {}
    for clave, valor in _pares_vdf(texto):
        datos[clave.lower()] = valor
    try:
        estado = int(datos.get("stateflags", "0"))
    except ValueError:
        estado = 0
    return {
        "appid": datos.get("appid", ""),
        "nombre": datos.get("name", ""),
        "installdir": datos.get("installdir", ""),
        "instalado": bool(estado & _STEAM_INSTALADO),
    }


def _juegos_de_archivos(archivos):
    """De una lista de .acf a la lista de juegos (sin repetidos, solo instalados)."""
    juegos = []
    vistas = set()
    for archivo in archivos:
        info = leer_acf(archivo)
        if not info["nombre"] or not info["appid"] or not info["instalado"]:
            continue
        clave = info["nombre"].lower()
        if clave in vistas:
            continue
        vistas.add(clave)
        juegos.append({
            "nombre": info["nombre"],
            "lanzador": "Steam",
            "tipo": "uri",
            "destino": f"steam://rungameid/{info['appid']}",
        })
    return juegos


def juegos_steam(rutas=None):
    """Juegos instalados en Steam, listos para lanzar por URI."""
    archivos = []
    for carpeta in (rutas if rutas is not None else rutas_steam()):
        steamapps = Path(carpeta) / "steamapps"
        if not steamapps.is_dir():
            continue
        archivos.extend(sorted(steamapps.glob("appmanifest_*.acf")))
    return _juegos_de_archivos(archivos)


# ------------------------------------------------------------------ Epic
def carpeta_manifiestos_epic():
    base = os.environ.get("ProgramData", r"C:\ProgramData")
    return Path(base) / "Epic" / "EpicGamesLauncher" / "Data" / "Manifests"


def leer_item(ruta):
    """Manifiesto .item de Epic -> {nombre, appname, ejecutable, carpeta}."""
    try:
        datos = json.loads(_leer_texto(ruta))
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(datos, dict):
        return None
    return {
        "nombre": str(datos.get("DisplayName") or "").strip(),
        "appname": str(datos.get("AppName") or "").strip(),
        "ejecutable": str(datos.get("LaunchExecutable") or "").strip(),
        "carpeta": str(datos.get("InstallLocation") or "").strip(),
    }


def _juegos_de_items(archivos):
    juegos = []
    vistas = set()
    for archivo in archivos:
        info = leer_item(archivo)
        if not info or not info["nombre"] or not info["appname"]:
            continue
        # Los "contenidos" (DLC y packs) no traen ejecutable: no se pueden abrir solos.
        if not info["ejecutable"]:
            continue
        clave = info["nombre"].lower()
        if clave in vistas:
            continue
        vistas.add(clave)
        juegos.append({
            "nombre": info["nombre"],
            "lanzador": "Epic",
            "tipo": "uri",
            "destino": (f"com.epicgames.launcher://apps/{info['appname']}"
                        "?action=launch&silent=true"),
            "carpeta": info["carpeta"],
        })
    return juegos


def juegos_epic(carpeta=None):
    """Juegos instalados en Epic, listos para lanzar por URI."""
    carpeta = Path(carpeta) if carpeta else carpeta_manifiestos_epic()
    if not carpeta.is_dir():
        return []
    return _juegos_de_items(sorted(carpeta.glob("*.item")))


def _carpetas_epic():
    for base in (Path(r"C:\Program Files\Epic Games"), Path(r"D:\Epic Games"),
                 Path(r"E:\Epic Games")):
        if base.is_dir():
            yield base


def _ejecutable_del_juego(carpeta):
    """Busca un .exe dentro del juego cuyo nombre se parezca al de la carpeta."""
    nombre_carpeta = re.sub(r"[^a-z0-9]", "", carpeta.name.lower())
    candidatos = []
    for exe in carpeta.rglob("*.exe"):
        limpio = re.sub(r"[^a-z0-9]", "", exe.stem.lower())
        if limpio == nombre_carpeta or nombre_carpeta in limpio:
            candidatos.append(exe)
    return candidatos[0] if candidatos else None


def juegos_epic_sin_manifiesto(cubiertas=()):
    """Juegos que están en la carpeta de Epic pero sin manifiesto (Rocket League y casos así).

    Solo se aceptan carpetas con la marca `.egstore` y un ejecutable que se llame como el
    juego, para no meter cualquier cosa. `cubiertas` son las carpetas que ya salen por su
    manifiesto (para no repetirlas).
    """
    ya = {str(Path(c)).lower() for c in cubiertas if c}
    juegos = []
    for base in _carpetas_epic():
        for carpeta in sorted(base.iterdir()):
            if not carpeta.is_dir() or not (carpeta / ".egstore").exists():
                continue
            if str(carpeta).lower() in ya:
                continue
            ejecutable = _ejecutable_del_juego(carpeta)
            if ejecutable is None:
                continue
            juegos.append({
                "nombre": carpeta.name,
                "lanzador": "Epic",
                "tipo": "ruta",
                "destino": str(ejecutable),
            })
    return juegos


# ------------------------------------------------------------------ todo junto
def lanzadores_detectados():
    """Qué lanzadores hay instalados: {'Steam': n_juegos, 'Epic': n_juegos}."""
    return {
        "Steam": len(juegos_steam()),
        "Epic": len(juegos_epic()),
    }


def juegos():
    """Todos los juegos de todos los lanzadores detectados."""
    de_epic = juegos_epic()
    cubiertas = [j.get("carpeta") for j in de_epic if j.get("carpeta")]
    return (juegos_steam() + de_epic
            + juegos_epic_sin_manifiesto(cubiertas))


if __name__ == "__main__":
    import sys

    sys.stdout.reconfigure(errors="replace")
    print("Lanzadores:", lanzadores_detectados())
    for juego in sorted(juegos(), key=lambda j: j["nombre"].lower()):
        print(f"  [{juego['lanzador']:5}] {juego['nombre']:38} {juego['destino'][:60]}")
