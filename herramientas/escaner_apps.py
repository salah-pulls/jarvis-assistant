# herramientas/escaner_apps.py
"""Regenera datos/apps_instaladas.json desde cero.

Antes de escanear se vacía la base (dejando copia en apps_instaladas_anterior.json), así
solo quedan las apps que existen ahora y desaparecen las que ya no estén. Si el escaneo
falla, se restaura la copia para no quedarte sin aplicaciones.
"""
import json
import os
import shutil
import subprocess
import sys
import threading
import time

RUTA_ACTUAL = os.path.dirname(os.path.abspath(__file__))
RUTA_RAIZ = os.path.dirname(RUTA_ACTUAL)
CARPETA_DATOS = os.path.join(RUTA_RAIZ, "datos")
ARCHIVO_APPS = os.path.join(CARPETA_DATOS, "apps_instaladas.json")
ARCHIVO_COPIA = os.path.join(CARPETA_DATOS, "apps_instaladas_anterior.json")


def barra_de_carga():
    caracteres = ['|', '/', '-', '\\']
    i = 0
    while not evento_listo.is_set():
        sys.stdout.write(f"\rEscaneando aplicaciones... {caracteres[i % 4]}")
        sys.stdout.flush()
        i += 1
        time.sleep(0.1)
    sys.stdout.write("\r" + " " * 40 + "\r")
    sys.stdout.flush()


def _contar_apps():
    try:
        with open(ARCHIVO_APPS, "r", encoding="utf-8") as f:
            datos = json.load(f)
        return len(datos) if isinstance(datos, dict) else 0
    except Exception:
        return 0


def _vaciar_base():
    """Borra la base actual dejando una copia. Devuelve True si se puede restaurar."""
    os.makedirs(CARPETA_DATOS, exist_ok=True)
    if not os.path.exists(ARCHIVO_APPS):
        return False
    try:
        # La copia se hace antes de borrar: si algo falla, no se pierde nada.
        shutil.copy2(ARCHIVO_APPS, ARCHIVO_COPIA)
    except Exception as e:
        print(f"No he podido guardar la copia de seguridad: {e}")
        print("Dejo la base actual sin tocar.")
        return False
    try:
        os.remove(ARCHIVO_APPS)
    except Exception as e:
        print(f"No he podido borrar la base anterior: {e}")
        return False
    print(f"Base anterior borrada (copia en datos/{os.path.basename(ARCHIVO_COPIA)}).")
    return True


def _restaurar_copia():
    if os.path.exists(ARCHIVO_COPIA):
        try:
            shutil.move(ARCHIVO_COPIA, ARCHIVO_APPS)
            print("Escaneo fallido: he restaurado la base anterior.")
        except Exception as e:
            print(f"No he podido restaurar la base anterior: {e}")


def _escanear_ventanas_inicio():
    comando_ps = "Get-StartApps | Select-Object Name, AppID | ConvertTo-Json"
    comando_ps_utf8 = f"[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; {comando_ps}"
    return subprocess.run(
        ["powershell", "-NoProfile", "-Command", comando_ps_utf8],
        capture_output=True, text=True, encoding="utf-8", errors="replace"
    )


def escanear_aplicaciones():
    global evento_listo
    evento_listo = threading.Event()

    anteriores = _contar_apps()
    print(f"Iniciando escaneo del sistema (había {anteriores} apps)...")

    respaldo = _vaciar_base()

    hilo_barra = threading.Thread(target=barra_de_carga)
    hilo_barra.start()

    try:
        resultado = _escanear_ventanas_inicio()

        evento_listo.set()
        hilo_barra.join()

        if resultado.returncode != 0:
            print("Error al escanear:", (resultado.stderr or "").strip()[:300])
            if respaldo:
                _restaurar_copia()
            return

        apps_raw = json.loads(resultado.stdout or "[]")
        if isinstance(apps_raw, dict):  # ConvertTo-Json devuelve objeto si solo hay una
            apps_raw = [apps_raw]

        apps_limpias = {}
        for app in apps_raw:
            nombre = str(app.get("Name") or "").strip()
            app_id = str(app.get("AppID") or "").strip()
            if nombre and app_id:
                apps_limpias[nombre.lower()] = {
                    "nombre_real": nombre,
                    "app_id": app_id,
                }

        if not apps_limpias:
            print("El escaneo no ha encontrado ninguna aplicación.")
            if respaldo:
                _restaurar_copia()
            return

        # Juegos de Steam y Epic: no salen en Get-StartApps porque no crean accesos en el
        # menú Inicio, así que se sacan del propio lanzador (ver modulos/launchers.py).
        try:
            sys.path.insert(0, RUTA_RAIZ)
            from modulos import launchers

            anadidos = 0
            for juego in launchers.juegos():
                clave = juego["nombre"].lower()
                existente = apps_limpias.get(clave)
                if existente is not None:
                    # Get-StartApps devuelve los accesos .url de Steam como URI: se marca
                    # para que se abran con su protocolo y no con shell:AppsFolder.
                    if "://" in str(existente.get("app_id", "")):
                        existente["tipo"] = "uri"
                        existente.setdefault("lanzador", juego["lanzador"])
                    continue
                apps_limpias[clave] = {
                    "nombre_real": juego["nombre"],
                    "app_id": juego["destino"],
                    "tipo": juego["tipo"],
                    "lanzador": juego["lanzador"],
                }
                anadidos += 1
            if anadidos:
                print(f"Añadidos {anadidos} juego(s) de Steam/Epic.")
        except Exception as e:  # noqa: BLE001
            print(f"No he podido mirar los lanzadores de juegos: {e}")

        # Cualquier entrada que sea un protocolo (steam://, com.epicgames..., https:// de
        # los accesos .url) se abre con su protocolo, no con shell:AppsFolder.
        for entrada in apps_limpias.values():
            if "://" in str(entrada.get("app_id", "")):
                entrada["tipo"] = "uri"

        os.makedirs(CARPETA_DATOS, exist_ok=True)
        with open(ARCHIVO_APPS, "w", encoding="utf-8") as f:
            json.dump(apps_limpias, f, ensure_ascii=False, indent=2)

        print("Escaneo completado con exito.")
        relativa = os.path.relpath(ARCHIVO_APPS, RUTA_RAIZ)
        print(f"Se han guardado {len(apps_limpias)} aplicaciones en {relativa}.")

    except Exception as e:
        evento_listo.set()
        print(f"Error inesperado durante el escaneo: {e}")
        if respaldo:
            _restaurar_copia()
    finally:
        evento_listo.set()


if __name__ == "__main__":
    escanear_aplicaciones()
