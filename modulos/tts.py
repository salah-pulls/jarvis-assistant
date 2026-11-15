import atexit
import os
import queue
import re
import shutil
import subprocess
import tempfile
import threading
import time

from jarvis_orb import OrbState

_orbe_global = None

def conectar_orbe(orbe):
    global _orbe_global
    _orbe_global = orbe

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame
from dotenv import load_dotenv

from config import settings
from modulos import diagnostico, nivel_audio
from modulos.texto import es_orden_de_parar, palabras

load_dotenv()

# Si la reproducción no termina en este tiempo, algo se ha quedado colgado (driver de audio,
# dispositivo desconectado...). Antes esperaba para siempre y Jarvis dejaba de responder.
_MAX_REPRODUCCION = 90.0

# Los audios temporales van a una carpeta temporal del sistema, no a tu proyecto.
_CARPETA_AUDIO = tempfile.mkdtemp(prefix="jaci_audio_")
atexit.register(shutil.rmtree, _CARPETA_AUDIO, ignore_errors=True)


def _reiniciar_audio():
    """Cierra y vuelve a abrir la salida de audio. Devuelve True si quedó bien."""
    try:
        pygame.mixer.music.stop()
    except Exception:  # noqa: BLE001
        pass
    try:
        pygame.mixer.quit()
        time.sleep(0.2)
        pygame.mixer.init()
        return pygame.mixer.get_init() is not None
    except Exception as e:  # noqa: BLE001
        print(f"[voz] no pude reiniciar el audio: {e}")
        return False


def reiniciar_audio():
    """Público: por si el vigilante detecta que el audio se quedó tonto."""
    return _reiniciar_audio()


def _comprobar_carpeta_audio():
    """Si no se puede escribir en la temporal, usa una dentro de datos/."""
    global _CARPETA_AUDIO
    try:
        prueba = os.path.join(_CARPETA_AUDIO, "_prueba")
        with open(prueba, "wb") as archivo:
            archivo.write(b"ok")
        os.remove(prueba)
    except Exception:  # noqa: BLE001
        alternativa = settings.CARPETA_DATOS / "_audio"
        try:
            alternativa.mkdir(parents=True, exist_ok=True)
            _CARPETA_AUDIO = str(alternativa)
            print(f"[voz] uso la carpeta de audio {alternativa}")
        except Exception as e:  # noqa: BLE001
            print(f"[voz] no puedo crear una carpeta de audio: {e}")


_comprobar_carpeta_audio()

_sesion = None
_PARAR = threading.Event()     # se activa para callar a Jarvis a mitad de frase
_vigilando = None              # hilo que escucha "para" / "basta" mientras habla
_boca = threading.Lock()       # solo puede hablar una cosa a la vez (recordatorio + orden)
escuchando = threading.Event()  # lo activa stt mientras graba: no abrir otro micrófono


def _obtener_sesion():
    """Crea la sesión de Fish Audio solo cuando hace falta (y avisa si falta la clave)."""
    global _sesion
    if _sesion is None:
        clave = os.getenv("FISHAUDIO_API_KEY")
        if not clave:
            raise RuntimeError("Falta FISHAUDIO_API_KEY en el archivo .env")
        from fish_audio_sdk import Session
        _sesion = Session(clave)
    return _sesion


_URL_TTS = "https://api.fish.audio/v1/tts"


def _generar_mp3(texto, ruta):
    """Genera el MP3 con la API de Fish Audio.

    No se usa ``Session.tts`` del SDK porque su cliente httpx va sin timeout y el servidor
    deja la conexión abierta: la descarga se quedaba colgada para siempre (audio escrito
    pero nunca terminado). Aquí se pide con ``requests`` y un tiempo máximo de lectura.
    """
    import ormsgpack
    import requests
    from fish_audio_sdk import TTSRequest

    clave = os.getenv("FISHAUDIO_API_KEY")
    if not clave:
        raise RuntimeError("Falta FISHAUDIO_API_KEY en el archivo .env")

    peticion = TTSRequest(reference_id=settings.FISH_VOICE_ID, text=texto)
    cabeceras = {
        "Authorization": f"Bearer {clave}",
        "Content-Type": "application/msgpack",
        "model": settings.FISH_MODELO,
    }

    escritos = 0
    with requests.post(_URL_TTS, data=ormsgpack.packb(peticion.model_dump()),
                       headers=cabeceras, stream=True, timeout=(10, 3)) as respuesta:
        if respuesta.status_code != 200:
            raise RuntimeError(f"Fish Audio respondió {respuesta.status_code}")
        with open(ruta, "wb") as archivo:
            try:
                for trozo in respuesta.iter_content(4096):
                    if trozo:
                        archivo.write(trozo)
                        escritos += len(trozo)
            except requests.exceptions.ReadTimeout:
                # Si ya ha llegado audio, el corte es el final de la frase, no un fallo.
                if escritos == 0:
                    raise

    if escritos == 0:
        raise RuntimeError("Fish Audio no devolvió audio")


def _agrupar_frases(texto, tamano=1):
    """De una en una: la primera frase suena antes (el resto se genera mientras tanto)."""
    frases = [f.strip() for f in re.split(r"(?<=[.!?])\s+", texto) if f.strip()]
    return [" ".join(frases[i:i + tamano]) for i in range(0, len(frases), tamano)]


def silenciar():
    """Calla a Jarvis al momento (atajo Ctrl+Shift+S o al oír "para"/"basta")."""
    _PARAR.set()
    try:
        if pygame.mixer.get_init():
            pygame.mixer.music.stop()
    except Exception:  # noqa: BLE001
        pass


def hablando():
    try:
        return bool(pygame.mixer.get_init() and pygame.mixer.music.get_busy())
    except Exception:  # noqa: BLE001
        return False


# ------------------------------------------------------------------ interrupción por voz
def _es_orden_de_parar(oido, dicho):
    """True si lo oído es "para"/"basta"... y no es parte de lo que dice Jarvis."""
    limpio = " ".join(palabras(oido))
    if not limpio:
        return False
    if limpio in " ".join(palabras(dicho)):
        # Se está oyendo a sí mismo a través de los altavoces.
        return False
    return es_orden_de_parar(oido, getattr(settings, "PALABRAS_INTERRUMPIR", ()))


def _vigilar_interrupcion(parar, dicho):
    """Escucha mientras habla, para poder callarlo diciendo "para"."""
    try:
        import speech_recognition as sr

        reconocedor = sr.Recognizer()
        reconocedor.pause_threshold = 0.5
        reconocedor.dynamic_energy_threshold = False
        reconocedor.energy_threshold = max(
            int(getattr(settings, "UMBRAL_INTERRUPCION", 1200)), 300
        )
        microfono = sr.Microphone()
        with microfono as fuente:
            while not parar.is_set():
                try:
                    audio = reconocedor.listen(fuente, timeout=1.0, phrase_time_limit=2.5)
                except sr.WaitTimeoutError:
                    continue
                except Exception:  # noqa: BLE001
                    return
                segundos = len(audio.frame_data) / float(audio.sample_rate * audio.sample_width)
                if segundos > 3.0:
                    continue
                try:
                    texto = reconocedor.recognize_google(audio, language="es-ES")
                except Exception:  # noqa: BLE001
                    continue
                if _es_orden_de_parar(texto, dicho):
                    print("(Te he oído: me callo.)")
                    silenciar()
                    return
    except Exception:  # noqa: BLE001
        pass  # sin micrófono libre: se puede callar con Ctrl+Shift+S


# ------------------------------------------------------------------ voz de emergencia
def _hablar_sapi(texto):
    """Voz de Windows, para cuando Fish Audio falla (sin créditos, sin red...)."""
    if not getattr(settings, "VOZ_DE_EMERGENCIA", True):
        return False
    try:
        ruta = os.path.join(_CARPETA_AUDIO, "sapi.txt")
        with open(ruta, "w", encoding="utf-8") as archivo:
            archivo.write(texto)
        ruta_ps = ruta.replace("'", "''")
        script = (
            "Add-Type -AssemblyName System.Speech; "
            "$v = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            f"$v.Speak([IO.File]::ReadAllText('{ruta_ps}'))"
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", script],
                       timeout=45, capture_output=True)
        print("[voz] Fish Audio no respondió: he usado la voz de Windows.")
        return True
    except Exception as e:  # noqa: BLE001
        print(f"[voz] no he podido hablar ni con la voz de Windows: {e}")
        return False


# ------------------------------------------------------------------ reproducción
def hablar_por_partes(texto):
    """Genera el audio por frases en un hilo y las reproduce según van llegando.

    Devuelve True si ha sonado algo. Respeta ``silenciar()`` en cualquier momento.
    """
    grupos = _agrupar_frases(texto)
    if not grupos:
        return False

    cola = queue.Queue()

    def generar():
        try:
            for idx, grupo in enumerate(grupos):
                if _PARAR.is_set():
                    break
                ruta = os.path.join(_CARPETA_AUDIO, f"parte_{idx}.mp3")
                _generar_mp3(grupo, ruta)
                cola.put(ruta)
        except Exception as e:  # noqa: BLE001
            print(f"Error generando la voz: {e}")
        finally:
            # Pase lo que pase, avisamos de que ya no hay más audio (evita quedarse colgado).
            cola.put(None)

    hilo = threading.Thread(target=generar, daemon=True)
    hilo.start()

    if not pygame.mixer.get_init():
        try:
            pygame.mixer.init()
        except Exception as e:  # noqa: BLE001
            print(f"No hay salida de audio disponible ({e}); me quedo sin voz.")
            hilo.join(timeout=1)
            return False

    suena = False
    espera = 15.0  # primera frase: si Fish no contesta, se pasa a la voz de Windows
    while True:
        try:
            ruta = cola.get(timeout=espera)
        except queue.Empty:
            print("La voz tardó demasiado, la dejo.")
            break
        espera = 30.0  # las siguientes se generan mientras suena la anterior

        if ruta is None:
            break
        if _PARAR.is_set():
            try:
                os.remove(ruta)
            except OSError:
                pass
            continue

        try:
            pygame.mixer.music.load(ruta)
            pygame.mixer.music.play()
            suena = True
            limite = time.time() + _MAX_REPRODUCCION
            while pygame.mixer.music.get_busy() and not _PARAR.is_set():
                if time.time() > limite:
                    # La salida de audio se ha quedado tonta: sin esto, Jarvis se quedaba
                    # colgado para siempre y "ya no hablaba ni hacía nada".
                    print("[voz] la reproducción se ha quedado colgada; reinicio el audio.")
                    diagnostico.anotar("voz: reproducción colgada (reinicio de audio)")
                    pygame.mixer.music.stop()
                    _reiniciar_audio()
                    break
                pygame.time.Clock().tick(10)
            if _PARAR.is_set():
                pygame.mixer.music.stop()
            pygame.mixer.music.unload()
        except Exception as e:  # noqa: BLE001
            print(f"No he podido reproducir un trozo de voz: {e}")
            _reiniciar_audio()
        finally:
            try:
                os.remove(ruta)
            except OSError:
                pass

    hilo.join(timeout=1)
    return suena


def decir(texto):
    """Habla. Si ya estaba hablando (p. ej. un recordatorio), espera su turno."""
    texto = (texto or "").strip()
    if texto:
        try:  # todo lo que se dice queda en el registro (logs/actividad)
            diagnostico.anotar(f"Jarvis dice: {texto}")
        except Exception:  # noqa: BLE001
            pass
    with _boca:
        _decir(texto)


def _decir(texto):
    global _vigilando
    orbe = _orbe_global
    estado_previo = None
    _PARAR.clear()

    # 1. Ponemos el orbe en CIAN y recordamos cómo estaba para devolverlo luego
    if orbe is not None:
        try:
            estado_previo = orbe.state
            orbe.set_state(OrbState.SPEAKING)
        except Exception as e:  # noqa: BLE001
            print(f"[orbe] No he podido cambiar el estado: {e}")
            orbe = None

    # 2. El orbe late con la voz (opcional: abre un segundo flujo de micrófono).
    con_nivel = bool(settings.ORBE_REACCIONA_AUDIO) and orbe is not None
    if con_nivel:
        nivel_audio.monitor.iniciar(orbe.set_audio_level)

    # 3. Mientras habla, escucha "para" / "basta" para callarse. Nunca si el bucle
    #    principal está grabando: dos flujos de micrófono a la vez cierran el programa.
    if getattr(settings, "INTERRUMPIR_POR_VOZ", True) and not escuchando.is_set():
        try:
            _vigilando = threading.Thread(
                target=_vigilar_interrupcion, args=(_PARAR, texto), daemon=True
            )
            _vigilando.start()
        except Exception:  # noqa: BLE001
            _vigilando = None

    try:
        # 4. Reproducimos el audio (esto tarda lo que dure la frase)
        hablado = hablar_por_partes(texto)
        if not hablado:
            _hablar_sapi(texto)
    except Exception as e:  # noqa: BLE001
        print(f"Error en el TTS: {e}")
        _hablar_sapi(texto)
    finally:
        _PARAR.set()
        if _vigilando is not None:
            _vigilando.join(timeout=2.0)
            _vigilando = None
        if con_nivel:
            nivel_audio.monitor.detener()
        # 5. Pase lo que pase, el orbe vuelve a su estado anterior (normalmente azul)
        if orbe is not None:
            try:
                orbe.set_state(estado_previo if estado_previo is not None else OrbState.IDLE)
            except Exception as e:  # noqa: BLE001
                print(f"[orbe] No he podido restaurar el estado: {e}")


def consultar_creditos():
    try:
        credito = float(_obtener_sesion().get_api_credit().credit)
        modelo = str(getattr(settings, "FISH_MODELO", "s2.1-pro-free"))
        if "free" in modelo.lower():
            # El modelo gratuito no descuenta créditos: decir "tienes 0" confundía.
            return (f"Con el modelo gratuito ({modelo}) no se gastan créditos; "
                    f"la cuenta marca {credito:.2f}.")
        return f"Te quedan {credito:.2f} créditos en Fish Audio."
    except Exception as e:  # noqa: BLE001
        return f"No he podido consultar los créditos: {e}"


if __name__ == "__main__":
    decir("Hola, esto es una prueba de la voz.")
