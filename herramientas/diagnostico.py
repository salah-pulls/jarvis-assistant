# herramientas/diagnostico.py
"""Comprueba que todo funciona.

    python herramientas/diagnostico.py      # tabla completa
    python main.py                          # y luego "Jarvis, haz un diagnóstico"

No reproduce sonido: comprueba que la salida de audio existe sin hacer ruido.
"""
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(RAIZ / ".env")


def _claves():
    esperadas = ["GROQ_API_KEY", "FISHAUDIO_API_KEY", "OPENWEATHER_API_KEY",
                 "SPOTIFY_CLIENT_ID", "SPOTIFY_CLIENT_SECRET"]
    faltan = [clave for clave in esperadas if not os.getenv(clave)]
    if faltan:
        return False, "faltan: " + ", ".join(faltan)
    return True, "todas presentes"


def _microfono():
    import numpy as np
    import speech_recognition as sr

    microfono = sr.Microphone()
    with microfono as fuente:
        reconocedor = sr.Recognizer()
        reconocedor.adjust_for_ambient_noise(fuente, duration=1)
        bloque = fuente.stream.read(fuente.CHUNK)
    muestras = np.frombuffer(bloque, dtype=np.int16).astype(np.float32)
    nivel = float(np.sqrt((muestras * muestras).mean())) if muestras.size else 0.0
    return True, f"nivel {nivel:.0f}, umbral {reconocedor.energy_threshold:.0f}"


def _altavoces():
    import pygame

    pygame.mixer.init()
    ok = pygame.mixer.get_init() is not None
    pygame.mixer.quit()
    return ok, "salida de audio disponible" if ok else "sin salida de audio"


def _groq():
    from groq import Groq

    cliente = Groq(api_key=os.getenv("GROQ_API_KEY"))
    modelos = [modelo.id for modelo in cliente.models.list().data]
    faltan = [m for m in ("openai/gpt-oss-20b", "openai/gpt-oss-120b") if m not in modelos]
    if faltan:
        return False, "no veo los modelos: " + ", ".join(faltan)
    return True, f"{len(modelos)} modelos disponibles"


def _voz():
    """Genera una frase corta y mira si llega audio (el modelo gratuito no gasta créditos)."""
    import threading
    import time

    from modulos import tts

    resultado = {}

    def probar():
        from config import settings

        rutas = [Path(tts._CARPETA_AUDIO) / "diagnostico.mp3",
                 Path(settings.CARPETA_DATOS) / "_diagnostico_voz.mp3"]
        ultimo_error = None
        for ruta in rutas:
            try:
                inicio = time.time()
                tts._generar_mp3("Prueba de voz.", str(ruta))
                resultado["bytes"] = ruta.stat().st_size
                resultado["seg"] = time.time() - inicio
                ruta.unlink(missing_ok=True)
                return
            except PermissionError as e:  # carpeta temporal protegida: probamos otra
                ultimo_error = e
                continue
            except Exception as e:  # noqa: BLE001
                resultado["error"] = f"{type(e).__name__}: {e}"[:120]
                return
        resultado["error"] = f"no puedo escribir el audio: {ultimo_error}"[:120]

    hilo = threading.Thread(target=probar, daemon=True)
    hilo.start()
    hilo.join(25)

    if hilo.is_alive():
        return False, "la voz no responde (>25 s)"
    if resultado.get("error"):
        return False, resultado["error"]
    tamano = resultado.get("bytes", 0)
    if tamano < 1000:
        return False, f"audio vacío ({tamano} bytes)"
    return True, f"{tamano // 1024} KB en {resultado.get('seg', 0):.1f} s"


def _internet():
    import requests

    pruebas = {
        "Open-Meteo": "https://api.open-meteo.com/v1/forecast?latitude=41.4&longitude=2.2"
                      "&daily=temperature_2m_max&forecast_days=1",
        "Frankfurter": "https://api.frankfurter.app/latest",
        "CoinGecko": "https://api.coingecko.com/api/v3/ping",
    }
    fallan = []
    for nombre, url in pruebas.items():
        try:
            if requests.get(url, timeout=6).status_code != 200:
                fallan.append(nombre)
        except Exception:  # noqa: BLE001
            fallan.append(nombre)
    return not fallan, "ok" if not fallan else "fallan: " + ", ".join(fallan)


def _google():
    """Comprueba el enlace con Google Calendar (sin crear nada)."""
    from modulos import google_calendar

    if not google_calendar.configurado():
        return True, "sin configurar (opcional)"
    if not google_calendar.autorizado():
        return False, "falta autorizar (python -m modulos.google_calendar --autorizar)"
    if google_calendar._token_valido() is None:
        return False, "el permiso caducó; vuelve a autorizar"
    return True, "conectado"


def _telegram():
    """Comprueba el bot (si está configurado) sin enviar mensajes."""
    import requests

    token = (os.getenv("TELEGRAM_TOKEN") or "").strip()
    chat = (os.getenv("TELEGRAM_CHAT_ID") or "").strip()
    if not token:
        return True, "sin configurar (opcional)"
    try:
        respuesta = requests.get(f"https://api.telegram.org/bot{token}/getMe", timeout=8)
        datos = respuesta.json()
    except Exception as e:  # noqa: BLE001
        return False, f"no responde ({type(e).__name__})"
    if not datos.get("ok"):
        return False, f"token rechazado: {datos.get('description', '')[:60]}"
    usuario = datos.get("result", {}).get("username", "?")
    if not chat:
        return False, f"bot @{usuario} sin TELEGRAM_CHAT_ID (usa --id)"
    return True, f"@{usuario}, chat {chat}"


def _datos():
    from config import settings

    settings.CARPETA_DATOS.mkdir(parents=True, exist_ok=True)
    prueba = settings.CARPETA_DATOS / "_diagnostico.txt"
    prueba.write_text("ok", encoding="utf-8")
    prueba.unlink(missing_ok=True)
    return True, f"se puede escribir en {settings.CARPETA_DATOS.name}/"


def _spotify():
    claves = bool(os.getenv("SPOTIFY_CLIENT_ID")) and bool(os.getenv("SPOTIFY_CLIENT_SECRET"))
    sesion = (RAIZ / ".cache").exists()
    if not claves:
        return False, "faltan las claves"
    return True, "claves ok" + (", sesión guardada" if sesion else ", pedirá autorizar una vez")


COMPROBACIONES = [
    ("Claves (.env)", _claves),
    ("Micrófono", _microfono),
    ("Altavoces", _altavoces),
    ("Groq (cerebro)", _groq),
    ("Fish Audio (voz)", _voz),
    ("APIs gratuitas", _internet),
    ("Datos (JSON)", _datos),
    ("Spotify", _spotify),
    ("Telegram", _telegram),
    ("Google Calendar", _google),
]


def ejecutar():
    """Lista de (nombre, ok, detalle)."""
    resultados = []
    for nombre, funcion in COMPROBACIONES:
        try:
            ok, detalle = funcion()
        except Exception as e:  # noqa: BLE001
            ok, detalle = False, f"{type(e).__name__}: {e}"[:90]
        resultados.append((nombre, bool(ok), detalle))
    return resultados


def resumen_corto():
    """Frase para decir en voz alta."""
    resultados = ejecutar()
    fallos = [nombre for nombre, ok, _ in resultados if not ok]
    if not fallos:
        return "Todo funciona: micrófono, altavoces, Groq, la voz y los datos."
    if len(fallos) == 1:
        return f"Veo un problema en {fallos[0].lower()}."
    return "Veo problemas en " + ", ".join(n.lower() for n in fallos[:-1]) + f" y {fallos[-1].lower()}."


def main():
    print("Diagnóstico de JarvisAssistant")
    print("=" * 62)
    resultados = ejecutar()
    for nombre, ok, detalle in resultados:
        marca = "OK  " if ok else "FALLO"
        print(f"[{marca}] {nombre:<20} {detalle}")
    print("=" * 62)
    fallos = sum(1 for _, ok, _ in resultados if not ok)
    print("Todo correcto." if not fallos else f"{fallos} problema(s) encontrados.")
    return 0 if not fallos else 1


if __name__ == "__main__":
    sys.exit(main())
