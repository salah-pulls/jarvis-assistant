# herramientas/programar_copia.py
"""Programa la copia de seguridad diaria en el USB con el Programador de tareas.

    python herramientas/programar_copia.py                 # todos los días a las 12:00
    python herramientas/programar_copia.py --hora 21:30
    python herramientas/programar_copia.py --quitar

La tarea se ejecuta con pythonw.exe (sin ventana); cada intento queda apuntado en
logs/copias/. Si el USB no está conectado, no hace nada y lo deja anotado.
"""
import os
import subprocess
import sys

RUTA_ACTUAL = os.path.dirname(os.path.abspath(__file__))
RUTA_RAIZ = os.path.dirname(RUTA_ACTUAL)
SCRIPT = os.path.join(RUTA_ACTUAL, "copia_seguridad.py")
NOMBRE_TAREA = "Jarvis - copia de seguridad"


def _python_sin_consola():
    ejecutable = sys.executable
    if ejecutable.lower().endswith("python.exe"):
        candidato = ejecutable[:-len("python.exe")] + "pythonw.exe"
        if os.path.exists(candidato):
            return candidato
    return ejecutable


def _ejecutar(argumentos):
    resultado = subprocess.run(argumentos, capture_output=True, text=True,
                               encoding="utf-8", errors="replace")
    return resultado.returncode == 0, (resultado.stdout or "") + (resultado.stderr or "")


def _configurar_reintento():
    """Si a las 12:00 el PC está apagado, que la copia se haga al encenderlo."""
    script = (
        f"$t = Get-ScheduledTask -TaskName '{NOMBRE_TAREA}'; "
        "$t.Settings.StartWhenAvailable = $true; "
        "$t.Settings.ExecutionTimeLimit = 'PT30M'; "
        f"Set-ScheduledTask -TaskName '{NOMBRE_TAREA}' -Settings $t.Settings | Out-Null; "
        "'ok'"
    )
    ok, _ = _ejecutar([
        "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script
    ])
    return ok


def programar(hora):
    if not os.path.exists(SCRIPT):
        print(f"No encuentro {SCRIPT}")
        return False

    comando = f'"{_python_sin_consola()}" "{SCRIPT}"'
    ok, salida = _ejecutar([
        "schtasks", "/Create", "/F",
        "/SC", "DAILY",
        "/ST", hora,
        "/TN", NOMBRE_TAREA,
        "/TR", comando,
    ])
    if not ok:
        print("No he podido programar la tarea:")
        print(salida.strip()[:500])
        return False

    if _configurar_reintento():
        print("Si el PC está apagado a esa hora, la copia se hará al encenderlo.")
    else:
        print("(No he podido activar el reintento si el PC está apagado; no es grave.)")

    print(f"Tarea programada: '{NOMBRE_TAREA}' todos los días a las {hora}.")
    print(f"Ejecuta: {comando}")
    ok, salida = _ejecutar(["schtasks", "/Query", "/TN", NOMBRE_TAREA, "/FO", "LIST"])
    if ok:
        for linea in salida.splitlines():
            if any(clave in linea for clave in ("TaskName", "Nombre", "Next Run", "Próxima", "Status", "Estado")):
                print("  " + linea.strip())
    return True


def quitar():
    ok, salida = _ejecutar(["schtasks", "/Delete", "/F", "/TN", NOMBRE_TAREA])
    if ok:
        print("Tarea eliminada: ya no se harán copias automáticas.")
        return True
    print("No he podido eliminarla (¿estaba creada?).")
    print(salida.strip()[:300])
    return False


if __name__ == "__main__":
    argumentos = sys.argv[1:]
    if "--quitar" in argumentos:
        sys.exit(0 if quitar() else 1)
    hora = "12:00"
    if "--hora" in argumentos:
        try:
            hora = argumentos[argumentos.index("--hora") + 1]
        except IndexError:
            print("Falta la hora: --hora 21:30")
            sys.exit(1)
    sys.exit(0 if programar(hora) else 1)
