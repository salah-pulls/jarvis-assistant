# herramientas/autoarranque.py
"""Accesos directos de Jarvis: escritorio y arranque con Windows.

    python herramientas/autoarranque.py                # acceso directo en el escritorio
    python herramientas/autoarranque.py --inicio       # además, que arranque con Windows
    python herramientas/autoarranque.py --portero      # el portero (enciende Jarvis por Telegram)
    python herramientas/autoarranque.py --quitar       # quita el de Inicio
    python herramientas/autoarranque.py --quitar-portero
    python herramientas/autoarranque.py --quitar-escritorio

Los accesos lanzan main.py con 'pythonw.exe' (sin ventana de consola).
No necesita permisos de administrador.
"""
import os
import subprocess
import sys

RUTA_ACTUAL = os.path.dirname(os.path.abspath(__file__))
RUTA_RAIZ = os.path.dirname(RUTA_ACTUAL)
MAIN = os.path.join(RUTA_RAIZ, "main.py")
PORTERO = os.path.join(RUTA_ACTUAL, "portero.py")

NOMBRE_ACCESO = "JarvisAssistant.lnk"
NOMBRE_PORTERO = "JarvisPortero.lnk"


def _powershell(script):
    resultado = subprocess.run(
        ["powershell", "-NoProfile", "-Command", script],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    return resultado.returncode == 0, (resultado.stderr or resultado.stdout or "").strip()


def _carpeta_inicio():
    return os.path.join(os.environ.get("APPDATA", ""),
                        "Microsoft", "Windows", "Start Menu", "Programs", "Startup")


def _carpeta_escritorio():
    """Escritorio real del usuario (puede estar redirigido a OneDrive)."""
    ok, salida = _powershell("[Environment]::GetFolderPath('Desktop')")
    if ok and salida:
        ruta = salida.splitlines()[-1].strip()
        if ruta and os.path.isdir(ruta):
            return ruta
    return os.path.join(os.path.expanduser("~"), "Desktop")


def _python_sin_consola():
    """pythonw.exe si existe (no abre consola); si no, el propio intérprete."""
    ejecutable = sys.executable
    if ejecutable.lower().endswith("python.exe"):
        candidato = ejecutable[:-len("python.exe")] + "pythonw.exe"
        if os.path.exists(candidato):
            return candidato
    return ejecutable


def _crear_acceso(destino, descripcion, guion=MAIN):
    """Crea el .lnk. Devuelve (ok, mensaje)."""
    if not os.path.exists(guion):
        return False, f"No encuentro {guion}. Ejecuta esto desde la carpeta del proyecto."

    script = (
        "$ws = New-Object -ComObject WScript.Shell; "
        f"$lnk = $ws.CreateShortcut('{destino}'); "
        f"$lnk.TargetPath = '{_python_sin_consola()}'; "
        f"$lnk.Arguments = '\"{guion}\"'; "
        f"$lnk.WorkingDirectory = '{RUTA_RAIZ}'; "
        "$lnk.WindowStyle = 7; "
        f"$lnk.Description = '{descripcion}'; "
        "$lnk.Save()"
    )
    ok, salida = _powershell(script)
    if ok and os.path.exists(destino):
        return True, destino
    return False, salida[:300]


def escritorio():
    destino = os.path.join(_carpeta_escritorio(), NOMBRE_ACCESO)
    ok, detalle = _crear_acceso(destino, "Jarvis Assistant")
    if ok:
        print("Acceso directo creado en el escritorio:")
        print(f"  {detalle}")
        print(f"  Lanza: {_python_sin_consola()} \"{MAIN}\"")
        return True
    print(f"No he podido crear el acceso directo. {detalle}")
    return False


def instalar():
    """Acceso directo en la carpeta de Inicio (arranca con Windows)."""
    destino = os.path.join(_carpeta_inicio(), NOMBRE_ACCESO)
    ok, detalle = _crear_acceso(destino, "Jarvis Assistant (arranque)")
    if ok:
        print("Listo: Jarvis se iniciará con Windows.")
        print(f"  {detalle}")
        return True
    print(f"No he podido crear el acceso de inicio. {detalle}")
    return False


def quitar():
    destino = os.path.join(_carpeta_inicio(), NOMBRE_ACCESO)
    if not os.path.exists(destino):
        print("No estaba configurado el arranque automático.")
        return True
    try:
        os.remove(destino)
        print("Hecho: Jarvis ya no se inicia solo.")
        return True
    except Exception as e:  # noqa: BLE001
        print(f"No he podido quitarlo: {e}")
        return False


def quitar_escritorio():
    destino = os.path.join(_carpeta_escritorio(), NOMBRE_ACCESO)
    if not os.path.exists(destino):
        print("No hay acceso directo en el escritorio.")
        return True
    try:
        os.remove(destino)
        print("Hecho: acceso directo del escritorio eliminado.")
        return True
    except Exception as e:  # noqa: BLE001
        print(f"No he podido eliminarlo: {e}")
        return False


def instalar_portero():
    """El portero arranca con Windows: enciende Jarvis desde Telegram si está apagado."""
    destino = os.path.join(_carpeta_inicio(), NOMBRE_PORTERO)
    ok, detalle = _crear_acceso(destino, "Jarvis: encender desde Telegram", guion=PORTERO)
    if ok:
        print("Listo: el portero arrancará con Windows (enciende Jarvis desde Telegram).")
        print(f"  {detalle}")
        return True
    print(f"No he podido crear el acceso del portero. {detalle}")
    return False


def quitar_portero():
    destino = os.path.join(_carpeta_inicio(), NOMBRE_PORTERO)
    if not os.path.exists(destino):
        print("El portero no estaba configurado.")
        return True
    try:
        os.remove(destino)
        print("Hecho: el portero ya no arranca solo.")
        return True
    except Exception as e:  # noqa: BLE001
        print(f"No he podido quitarlo: {e}")
        return False


if __name__ == "__main__":
    argumentos = sys.argv[1:]
    if "--quitar" in argumentos:
        quitar()
    elif "--quitar-escritorio" in argumentos:
        quitar_escritorio()
    elif "--quitar-portero" in argumentos:
        quitar_portero()
    else:
        escritorio()
        if "--inicio" in argumentos:
            instalar()
        if "--portero" in argumentos:
            instalar_portero()
