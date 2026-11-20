# modulos/acciones_sistema.py
import ctypes
import json
import os
import re
import subprocess
import unicodedata
import webbrowser
from urllib.parse import quote_plus

import psutil

from config import settings


# Base de datos de apps escaneadas (vive en datos/, junto al resto de JSON)
ARCHIVO_APPS = str(settings.ARCHIVO_APPS)

# Obtenemos el usuario actual automáticamente (ej. C:\Users\Salah)
USER_HOME = os.path.expanduser("~")

# Definimos las carpetas de forma dinámica (funcionará en cualquier PC)
CARPETAS = {
    "descargas": os.path.join(USER_HOME, "Downloads"),
    "documentos": os.path.join(USER_HOME, "Documents"),
    "escritorio": os.path.join(USER_HOME, "Desktop"),
    "imagenes": os.path.join(USER_HOME, "Pictures"),
    "musica": os.path.join(USER_HOME, "Music"),
    "videos": os.path.join(USER_HOME, "Videos"),
    "appdata": os.path.join(USER_HOME, "AppData"),
}

# Nombres hablados -> nombre del ejecutable (sin .exe). Evita cerrar el proceso equivocado.
EQUIVALENCIAS_CERRAR = {
    "bloc de notas": "notepad",
    "notas": "notepad",
    "notepad": "notepad",
    "calculadora": "calculator",
    "calc": "calculator",
    "explorador": "explorer",
    "explorador de archivos": "explorer",
    "visual studio code": "code",
    "vscode": "code",
    "code": "code",
    "google chrome": "chrome",
    "chrome": "chrome",
    "microsoft edge": "msedge",
    "edge": "msedge",
    "word": "winword",
    "excel": "excel",
    "powerpoint": "powerpnt",
    "spotify": "spotify",
    "discord": "discord",
    "steam": "steam",
    "whatsapp": "whatsapp",
    "telegram": "telegram",
    "vlc": "vlc",
    "zoom": "zoom",
    "obs": "obs64",
    "brave": "brave",
    "firefox": "firefox",
    "opera": "opera",
}

# Procesos que nunca se cierran por voz (el asistente se apagaría a sí mismo o al sistema).
PROTEGIDOS = {
    "python", "pythonw", "py", "python3", "cmd", "powershell", "pwsh",
    "svchost", "winlogon", "csrss", "lsass", "dwm", "fontdrvhost",
    "services", "system", "registry", "smss", "wininit",
}

CAPTURAS = os.path.join(USER_HOME, "Pictures", "Capturas_Jarvis")


def _cargar_apps():
    """Devuelve el diccionario de apps escaneadas (vacío si el JSON falla)."""
    if not os.path.exists(ARCHIVO_APPS):
        return {}
    try:
        with open(ARCHIVO_APPS, "r", encoding="utf-8") as f:
            apps = json.load(f)
        return apps if isinstance(apps, dict) else {}
    except Exception as e:
        print(f"No he podido leer {ARCHIVO_APPS}: {e}")
        return {}


def _abrir_app_id(app_id, nombre_real, tipo="shell"):
    app_id = str(app_id or "")
    # Si el "id" es un protocolo (steam://, com.epicgames.launcher://...), se abre así,
    # venga de donde venga (Get-StartApps devuelve URIs en los accesos .url de Steam).
    if "://" in app_id:
        tipo = "uri"
    try:
        if tipo == "uri":
            os.startfile(app_id)
        elif tipo == "ruta":
            subprocess.Popen([app_id])
        else:
            subprocess.Popen(["explorer.exe", f"shell:AppsFolder\\{app_id}"])
        return f"Abriendo {nombre_real}."
    except Exception as e:
        print(f"Error abriendo {nombre_real}: {e}")
        return f"He encontrado {nombre_real}, pero no he podido abrirla."


def _plano(texto):
    """Texto sin espacios, tildes ni signos: 'Música' y 'musica' cuentan igual."""
    limpio = unicodedata.normalize("NFKD", (texto or "").lower())
    limpio = "".join(caracter for caracter in limpio
                     if not unicodedata.combining(caracter))
    return re.sub(r"[^a-z0-9]+", "", limpio)


def abrir_app(nombre):
    nombre = (nombre or "").lower().strip()
    if not nombre:
        return "No sé qué programa quieres abrir."

    apps = _cargar_apps()
    plano = _plano(nombre)

    # Búsqueda exacta
    if nombre in apps:
        app_id = apps[nombre]["app_id"]
        return _abrir_app_id(app_id, apps[nombre].get("nombre_real", nombre),
                             apps[nombre].get("tipo", "shell"))

    # Búsqueda flexible (por si el modelo dice "chrome" en vez de "google chrome",
    # o "rocket league" en vez de "rocketleague").
    for key, value in apps.items():
        clave = _plano(key)
        if (nombre in key or key in nombre
                or (plano and (plano in clave or clave in plano))):
            return _abrir_app_id(value["app_id"], value.get("nombre_real", key),
                                 value.get("tipo", "shell"))

    return f"No encuentro la app {nombre} en tu ordenador."


def abrir_carpeta(nombre):
    nombre = (nombre or "").lower().strip()
    ruta = CARPETAS.get(nombre)

    if not ruta:
        return f"No tengo configurada la carpeta {nombre}."

    try:
        if os.path.exists(ruta):
            os.startfile(ruta)
            return f"Abriendo la carpeta {nombre}."
        else:
            return f"La carpeta {nombre} no existe en tu ordenador."
    except Exception as e:
        print(f"Error abriendo carpeta {nombre}: {e}")
        return f"No he podido abrir la carpeta {nombre}."


def _candidatos_cerrar(nombre):
    """Nombres de ejecutable candidatos (sin .exe) para un nombre hablado."""
    candidatos = {nombre}
    if nombre in EQUIVALENCIAS_CERRAR:
        candidatos.add(EQUIVALENCIAS_CERRAR[nombre])
    return {c for c in candidatos if c}


def _matar(proceso):
    try:
        proceso.kill()
        return True
    except psutil.Error:
        return False


def cerrar_app(nombre):
    nombre = (nombre or "").lower().strip()
    if not nombre:
        return "No sé qué programa quieres cerrar."

    candidatos = _candidatos_cerrar(nombre)
    if not candidatos or candidatos & PROTEGIDOS:
        return f"No voy a cerrar {nombre}: es un proceso del sistema."

    propios = {os.getpid()}
    cerrados = 0
    parciales = []

    for proc in psutil.process_iter(["name", "pid"]):
        try:
            datos = proc.info
            if datos.get("pid") in propios:
                continue
            proceso = datos.get("name") or ""
            tallo = os.path.splitext(proceso)[0].lower()
            if not tallo or tallo in PROTEGIDOS:
                continue
            if tallo in candidatos:
                if _matar(proc):
                    cerrados += 1
            elif len(nombre) >= 4 and tallo.startswith(nombre):
                parciales.append(proc)
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue

    # Si no hubo coincidencia exacta, probamos el prefijo ("obs" -> obs64).
    if cerrados == 0:
        for proc in parciales:
            if _matar(proc):
                cerrados += 1

    if cerrados > 0:
        return f"Cerrando {nombre}."
    return f"No he encontrado ningún programa llamado {nombre} abierto."


ULTIMA_CAPTURA = None  # ruta de la última captura (la usa Telegram)


def hacer_captura(enviar_a_telegram=True):
    """Captura la pantalla (todas si hay varios monitores) y, si se puede, la manda al móvil."""
    global ULTIMA_CAPTURA
    try:
        import pyautogui
        from datetime import datetime

        os.makedirs(CAPTURAS, exist_ok=True)
        nombre_archivo = f"captura_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.png"
        ruta_completa = os.path.join(CAPTURAS, nombre_archivo)

        try:
            imagen = pyautogui.screenshot(all_screens=True)
        except TypeError:  # versiones antiguas sin all_screens
            imagen = pyautogui.screenshot()
        imagen.save(ruta_completa)
        ULTIMA_CAPTURA = ruta_completa

        if enviar_a_telegram:
            try:
                from modulos import telegram
                if telegram.configurado() and telegram.enviar_foto(
                        ruta_completa, "Captura de pantalla"):
                    return "Captura hecha y enviada a tu Telegram."
            except Exception as e:  # noqa: BLE001
                print(f"No pude enviar la captura a Telegram: {e}")

        return "Captura guardada en la carpeta de imágenes."
    except Exception as e:  # noqa: BLE001
        print(f"Error haciendo captura: {e}")
        return "No he podido hacer la captura de pantalla."


# ------------------------------------------------------------------ energía y web
def bloquear_pc():
    """Bloquea la sesión de Windows (como Windows+L)."""
    try:
        if not ctypes.windll.user32.LockWorkStation():
            raise OSError("LockWorkStation devolvió 0")
        return "Bloqueando el equipo."
    except Exception as e:  # noqa: BLE001
        print(f"Error bloqueando el equipo: {e}")
        return "No he podido bloquear el equipo."


def suspender_pc():
    """Suspende el equipo (modo suspensión, no apagado)."""
    try:
        # SetSuspendState(hibernar=0, forzar=1, desactivar eventos de despertar=0)
        if not ctypes.windll.powrprof.SetSuspendState(0, 1, 0):
            raise OSError("SetSuspendState devolvió 0")
        return "Suspendiendo el equipo. Hasta luego."
    except Exception as e:  # noqa: BLE001
        print(f"Error suspendiendo el equipo: {e}")
        return "No he podido suspender el equipo."


def abrir_youtube(busqueda):
    """Abre YouTube con la búsqueda (el navegador hace el resto)."""
    busqueda = (busqueda or "").strip()
    if not busqueda:
        return "¿Qué quieres buscar en YouTube?"
    try:
        webbrowser.open(f"https://www.youtube.com/results?search_query={quote_plus(busqueda)}")
        return f"Buscando {busqueda} en YouTube."
    except Exception as e:  # noqa: BLE001
        print(f"Error abriendo YouTube: {e}")
        return "No he podido abrir YouTube."
