"""Portero: enciende Jarvis desde Telegram cuando está apagado.

Se lanza al iniciar Windows (junto con Jarvis) y se queda en segundo plano ligero:

- Si Jarvis está corriendo, no hace nada (no molesta ni se pelea por el bot).
- Si Jarvis no está, escucha Telegram y, en cuanto le escribes algo, lo arranca.

Así puedes tener Jarvis apagado y decirle por el móvil "Jarvis" para encenderlo.
"""
from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

import requests
from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from modulos import diagnostico  # noqa: E402
from modulos.instancia import existe as jarvis_activo  # noqa: E402
from config import settings  # noqa: E402

load_dotenv(RAIZ / ".env")

_MUTEX = "Local\\JarvisPortero"
_API = "https://api.telegram.org/bot{token}/{metodo}"
_ESPERA_SIN_JARVIS = 4      # segundos entre consultas cuando Jarvis está apagado
_ESPERA_CON_JARVIS = 10     # segundos entre comprobaciones cuando ya está encendido
_GRACIA_TRAS_CIERRE = 60    # si Jarvis se cierra, no lo resucitamos al momento
_UMBRAL_LATIDO = 600        # 10 min sin latido = Jarvis colgado
_GRACIA_ARRANQUE = 180      # tras arrancarlo, 3 min sin juzgarlo (aún no ha latido)
_COOLDOWN_REINICIO = 600    # entre reinicios por "colgado", 10 min mínimo
_handle = None


def _latido():
    """Última vez que Jarvis dijo que seguía vivo (lo escribe él en datos/latido.txt)."""
    try:
        return float((settings.CARPETA_DATOS / "latido.txt").read_text(encoding="utf-8").strip())
    except Exception:  # noqa: BLE001
        return 0.0


def cerrado_limpiamente(segundos=180, ruta=None):
    """True si Jarvis se cerró por las buenas hace poco (se lo pediste tú)."""
    ruta = Path(ruta) if ruta else (settings.CARPETA_DATOS / "cerrado.txt")
    try:
        marca = float(ruta.read_text(encoding="utf-8").strip())
        return (time.time() - marca) < segundos
    except Exception:  # noqa: BLE001
        return False


def jarvis_colgado():
    """True si Jarvis sigue abierto pero lleva mucho sin dar señales de vida."""
    ultimo = _latido()
    if not ultimo:
        return False  # todavía no ha escrito nada (recién arrancado)
    return (time.time() - ultimo) > _UMBRAL_LATIDO


def cerrar_jarvis():
    """Cierra las copias de Jarvis que estén abiertas. Devuelve cuántas cerró."""
    import psutil

    cerradas = 0
    for proceso in psutil.process_iter(["pid", "cmdline"]):
        try:
            orden = " ".join(proceso.info.get("cmdline") or [])
            if "main.py" in orden.lower() and "jarvis" in orden.lower():
                proceso.terminate()
                try:
                    proceso.wait(timeout=5)
                except psutil.TimeoutExpired:
                    proceso.kill()
                cerradas += 1
        except Exception:  # noqa: BLE001
            continue
    return cerradas


def _token():
    return (os.getenv("TELEGRAM_TOKEN") or "").strip()


def _chat():
    return (os.getenv("TELEGRAM_CHAT_ID") or "").strip()


def ya_hay_portero():
    """True si otro portero está funcionando."""
    global _handle
    # WinDLL con use_last_error: con ctypes.windll se pierde el código de error y siempre
    # decía que no había otro portero (pasaba igual en modulos/instancia.py).
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
    ctypes.set_last_error(0)
    _handle = kernel32.CreateMutexW(None, False, _MUTEX)
    error = ctypes.get_last_error()
    if not _handle and error == 5:  # existe pero sin permiso para abrirlo
        return True
    return error == 183


def portero_vivo():
    """True si ya hay un portero funcionando (sin quedarse el mutex)."""
    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenMutexW.restype = ctypes.c_void_p
        kernel32.OpenMutexW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
        handle = kernel32.OpenMutexW(0x00100000, False, _MUTEX)
        if handle:
            kernel32.CloseHandle(handle)
            return True
    except Exception:  # noqa: BLE001
        pass
    return False


def lanzar_si_falta():
    """Arranca el portero si no está (Jarvis lo llama al iniciarse)."""
    if portero_vivo():
        return False
    try:
        subprocess.Popen([sys.executable, str(Path(__file__).resolve())], cwd=str(RAIZ),
                         creationflags=0x00000008 | 0x00000200)  # DETACHED | NEW_GROUP
        print("[portero] no estaba funcionando: lo lanzo.")
        return True
    except Exception as e:  # noqa: BLE001
        print(f"[portero] no pude lanzarlo: {e}")
        return False


def arrancar_jarvis():
    """Lanza Jarvis en segundo plano. Devuelve True si se lanzó."""
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    ejecutable = pythonw if pythonw.exists() else Path(sys.executable)
    try:
        subprocess.Popen([str(ejecutable), str(RAIZ / "main.py")], cwd=str(RAIZ),
                         creationflags=0x00000008 | 0x00000200)  # DETACHED | NEW_GROUP
        print("[portero] Jarvis lanzado.")
        diagnostico.anotar("portero: Jarvis lanzado desde Telegram")
        return True
    except Exception as e:  # noqa: BLE001
        print(f"[portero] no pude arrancar Jarvis: {e}")
        return False


def enviar(texto):
    if not (_token() and _chat()):
        return False
    try:
        requests.post(_API.format(token=_token(), metodo="sendMessage"),
                      json={"chat_id": _chat(), "text": texto}, timeout=10)
        diagnostico.anotar(f"telegram dice: {texto}")
        return True
    except Exception:  # noqa: BLE001
        return False


def mensajes_para_arrancar(actualizaciones, chat):
    """De la respuesta de Telegram, los textos del dueño. [] si no hay."""
    textos = []
    for actualizacion in actualizaciones or []:
        mensaje = actualizacion.get("message") or {}
        if str((mensaje.get("chat") or {}).get("id", "")) != str(chat):
            continue
        texto = (mensaje.get("text") or "").strip()
        if texto:
            textos.append((actualizacion.get("update_id"), texto))
    return textos


def _drenar(offset):
    """Descarta los mensajes pendientes (para no reaccionar a los de antes)."""
    try:
        datos = requests.get(_API.format(token=_token(), metodo="getUpdates"),
                              params={"offset": -1, "timeout": 0}, timeout=10).json()
        for actualizacion in datos.get("result", []):
            offset = max(offset, int(actualizacion.get("update_id", 0)) + 1)
    except Exception:  # noqa: BLE001
        pass
    return offset


def puede_reiniciar_por_colgado(ahora, ultimo_arranque, ultimo_reinicio, latido):
    """Decide si toca reiniciar por 'colgado' (con margen de arranque y de enfriamiento)."""
    if ahora - ultimo_arranque <= _GRACIA_ARRANQUE:
        return False  # acaba de arrancar: todavía no ha tenido tiempo de latir
    if ahora - ultimo_reinicio <= _COOLDOWN_REINICIO:
        return False  # ya lo reiniciamos hace poco
    if not latido:
        return False  # nunca ha escrito latido: no hay nada que juzgar
    return (ahora - latido) > _UMBRAL_LATIDO


def _bucle():
    offset = _drenar(0)  # empezamos por lo último: no arrancar por mensajes viejos
    estuvo_activo = jarvis_activo()
    # No juzgamos si está "colgado" hasta que Jarvis haya tenido tiempo de escribir su
    # latido, ni repetimos reinicios seguidos (antes entraba en bucle y te llegaban avisos
    # "lo he reiniciado" cada pocos segundos).
    ultimo_arranque = time.time()
    ultimo_reinicio = 0.0

    while True:
        activo = jarvis_activo()

        if activo:
            estuvo_activo = True
            if puede_reiniciar_por_colgado(time.time(), ultimo_arranque,
                                           ultimo_reinicio, _latido()):
                print("[portero] Jarvis no responde; lo reinicio.")
                diagnostico.anotar("portero: Jarvis colgado, reiniciando")
                cerradas = cerrar_jarvis()
                ultimo_reinicio = time.time()
                time.sleep(2)
                if arrancar_jarvis():
                    ultimo_arranque = time.time()
                    enviar(f"Jarvis se había quedado colgado: lo he reiniciado "
                           f"(cerré {cerradas} copia(s)).")
            time.sleep(_ESPERA_CON_JARVIS)
            continue

        if estuvo_activo:
            if cerrado_limpiamente():
                # Se lo has pedido tú (voz, Telegram o cerrando el orbe): se respeta.
                print("[portero] Jarvis se cerró limpiamente; no lo enciendo.")
                diagnostico.anotar("portero: cierre limpio, se respeta")
                time.sleep(_GRACIA_TRAS_CIERRE)
            else:
                # Desapareció sin avisar (fallo del audio, driver...): lo levantamos otra vez.
                print("[portero] Jarvis desapareció sin cerrar: lo vuelvo a abrir.")
                diagnostico.anotar("portero: Jarvis se cerró de golpe, reiniciando")
                time.sleep(2)
                if arrancar_jarvis():
                    enviar("⚠️ Jarvis se había cerrado solo; lo he vuelto a abrir.")
            offset = _drenar(offset)
            estuvo_activo = False
            continue

        if not (_token() and _chat()):
            time.sleep(30)
            continue

        try:
            respuesta = requests.get(_API.format(token=_token(), metodo="getUpdates"),
                                     params={"offset": offset, "timeout": 5}, timeout=20)
            for identificador, texto in mensajes_para_arrancar(
                    respuesta.json().get("result", []), _chat()):
                offset = max(offset, int(identificador) + 1)
                print(f"[portero] mensaje: {texto[:60]}")
                diagnostico.anotar(f"portero: mensaje «{texto[:40]}»")
                if arrancar_jarvis():
                    enviar("Encendiendo Jarvis… dame unos segundos.")
                    for _ in range(20):
                        time.sleep(1)
                        if jarvis_activo():
                            estuvo_activo = True
                            break
                else:
                    enviar("No he podido encender a Jarvis.")
        except Exception as e:  # noqa: BLE001
            print(f"[portero] error: {e}")
            diagnostico.anotar(f"portero: error {e}")
            time.sleep(5)


def estado():
    """Resumen para saber qué está pasando (python herramientas/portero.py --estado)."""
    print("Telegram configurado:", bool(_token() and _chat()))
    print("Portero funcionando:", portero_vivo())
    print("Jarvis activo:", jarvis_activo())
    ultimo = _latido()
    if ultimo:
        print(f"último latido: hace {int(time.time() - ultimo)} s")
    else:
        print("último latido: (ninguno todavía)")
    print("Jarvis colgado:", jarvis_colgado())
    print("Acceso de arranque:",
          (Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs/Startup"
           / "JarvisPortero.lnk").exists())


def main():
    if "--estado" in sys.argv:
        estado()
        return 0
    if not (_token() and _chat()):
        print("Faltan TELEGRAM_TOKEN o TELEGRAM_CHAT_ID en el .env")
        return 1
    if ya_hay_portero():
        print("Ya hay un portero funcionando.")
        return 0
    print("[portero] vigilando: si Jarvis está apagado, lo enciendo al escribirte.")
    diagnostico.anotar("portero: iniciado")
    try:
        _bucle()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
