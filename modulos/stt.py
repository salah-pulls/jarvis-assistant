import collections
import os
import re
import sys
import threading
import time
from pathlib import Path

import numpy as np
import speech_recognition as sr

from config import settings
from jarvis_orb import OrbState, OrbUI
from modulos import actualizacion, diagnostico, nivel_audio, ordenes, recarga, tts
from modulos.cerebro import ejecutar_accion, interpretar_orden
from modulos.texto import (contiene_wake_word, es_afirmacion, es_solo_wake_word,
                           normalizar as _normalizar)

reconocedor = sr.Recognizer()
reconocedor.pause_threshold = settings.PAUSA_FIN_FRASE
microfono = sr.Microphone()

_AVISOS_MICRO = 0
_ESPERA_VOZ = 10.0  # segundos esperando a que empieces a hablar
_pausado = threading.Event()  # pausa de privacidad: micrófono apagado (Ctrl+Shift+P)
_ultimo_latido = time.time()  # se actualiza en cada vuelta del bucle (para el vigilante)


def _latir():
    """Deja constancia de que el bucle sigue vivo (lo usan el vigilante y el portero)."""
    global _ultimo_latido
    _ultimo_latido = time.time()
    try:
        (settings.CARPETA_DATOS / "latido.txt").write_text(
            str(int(_ultimo_latido)), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


def _reiniciar_proceso():
    """Reinicia Jarvis en el sitio (sin dejar el PC sin asistente).

    Ojo: en Windows ``os.execv`` crea la copia nueva ANTES de que el proceso viejo muera, y
    la nueva se encontraba el mutex tomado y se cerraba (Jarvis se quedaba muerto). Por eso
    se suelta el mutex, se lanza una copia desacoplada y este proceso termina.
    """
    import subprocess

    from modulos import instancia

    principal = Path(__file__).resolve().parent.parent / "main.py"
    argumentos = [str(principal)] + [a for a in sys.argv[1:] if a != str(principal)]
    try:
        (settings.CARPETA_DATOS / "cerrado.txt").write_text(
            str(int(time.time())), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    try:
        instancia.liberar()  # que la copia nueva pueda arrancar
        subprocess.Popen([sys.executable] + argumentos,
                         cwd=str(principal.parent),
                         creationflags=0x00000008 | 0x00000200)  # DETACHED | NEW_GROUP
    except Exception as e:  # noqa: BLE001
        print(f"[vigilancia] no pude reiniciarme ({e}); salgo.")
        os._exit(1)
    os._exit(0)  # cerramos esta copia; la nueva ya va por su cuenta


# --- recarga automática al cambiar el código -------------------------------------------
_recarga_pedida = False
_recarga_motivos = []
_recargas = []  # momentos de los últimos reinicios automáticos


def _pedir_recarga(motivos):
    """Avisa al bucle de que hay que reiniciar por cambios en el código."""
    global _recarga_pedida, _recarga_motivos
    if not getattr(settings, "RECARGA_AUTOMATICA", True):
        return
    _recarga_motivos = list(motivos)
    _recarga_pedida = True


def recarga_pendiente():
    return _recarga_pedida


def _ejecutar_recarga():
    """Reinicia si hay cambios y no vamos de bucle. Devuelve True si se reinició."""
    global _recarga_pedida, _recargas
    if not _recarga_pedida:
        return False
    _recarga_pedida = False
    if not recarga.puede_recargar(_recargas):
        print("[recarga] demasiados reinicios seguidos; me quedo como estoy.")
        diagnostico.anotar("recarga: bloqueada por reinicios repetidos")
        return False

    detalle = recarga.nombres_cortos(_recarga_motivos)
    print(f"[recarga] el código ha cambiado ({detalle}); reinicio.")
    diagnostico.anotar(f"recarga automática por: {detalle}")
    actualizacion.registrar(_recarga_motivos)  # para contarlo al arrancar
    _recargas.append(time.time())
    _reiniciar_proceso()
    return True


def _vigilar_bucle():
    """Si el bucle se queda atascado, lo intenta arreglar solo.

    Pasó de verdad: el audio se quedaba 'ocupado' y Jarvis dejaba de hablar y de responder.
    """
    while True:
        time.sleep(60)
        parado = time.time() - _ultimo_latido
        if parado < 480:  # 8 minutos
            continue

        print(f"[vigilancia] el bucle lleva {int(parado / 60)} min sin avanzar: reinicio el audio.")
        diagnostico.anotar(f"vigilancia: bucle parado {int(parado)}s")
        tts.reiniciar_audio()

        if parado > 1200:  # 20 minutos: ya no es el audio, se reinicia el programa
            print("[vigilancia] sigue atascado: reinicio Jarvis.")
            diagnostico.anotar("vigilancia: reinicio del programa")
            _reiniciar_proceso()


def _estado(orbe, estado):
    """Cambia el estado del orbe sin romper nada si la ventana no está disponible."""
    if orbe is None:
        return
    try:
        orbe.set_state(estado)
    except Exception as e:  # noqa: BLE001
        print(f"[orbe] No he podido cambiar el estado: {e}")
        diagnostico.anotar(f"orbe: no pude cambiar el estado ({e})")


def _nivel(orbe):
    """Devuelve la función que publica el nivel de audio en el orbe (o None)."""
    if orbe is None:
        return None
    return orbe.set_audio_level


def _avisar_micro(error):
    """Avisa del problema de micrófono un máximo de 3 veces y deja rastro en el registro."""
    global _AVISOS_MICRO
    _AVISOS_MICRO += 1
    diagnostico.anotar(f"micrófono: {error}")
    if _AVISOS_MICRO <= 3:
        print(f"No encuentro el micrófono ({error}). ¿Está conectado y libre?")
        if _AVISOS_MICRO == 3:
            print("(Sigo intentándolo en silencio. Revisa el micrófono predeterminado de Windows.)")
    time.sleep(1.5)


def _texto_legible(texto):
    """PyAudio devuelve a veces los nombres en UTF-8 leídos como latin-1 ('MicrÃ³fono')."""
    try:
        if "\u00c3" in texto or "\u00c2" in texto:
            return texto.encode("latin-1", "ignore").decode("utf-8", "ignore")
    except Exception:  # noqa: BLE001
        pass
    return texto


def _describir_microfono():
    """Nombre y canales del micro que se va a usar, para detectar el dispositivo equivocado."""
    try:
        audio = microfono.pyaudio_module.PyAudio()
        try:
            indice = microfono.device_index
            info = (audio.get_device_info_by_index(indice) if indice is not None
                    else audio.get_default_input_device_info())
            return _texto_legible(str(info.get("name") or "desconocido")), int(info.get("maxInputChannels") or 0)
        finally:
            audio.terminate()
    except Exception as e:  # noqa: BLE001
        return f"desconocido ({e})", 0


def _energia(datos):
    """RMS de un bloque de audio (misma escala que el umbral de SpeechRecognition)."""
    muestras = np.frombuffer(datos, dtype=np.int16).astype(np.float32)
    if muestras.size == 0:
        return 0.0
    return float(np.sqrt(np.mean(muestras * muestras)))


def _ajustar_umbral_mic():
    """Acota el umbral que calibra la librería.

    Si al arrancar suena algo (música, una voz, el propio Jarvis), la calibración se
    dispara (se han visto 1534) y el asistente se queda sordo. Se limita a un rango
    sensato: ni tan bajo que cuente el silencio, ni tan alto que no oiga nada.
    """
    valor = float(reconocedor.energy_threshold)
    valor = min(max(valor, 40.0), 250.0)
    reconocedor.energy_threshold = valor
    return valor


def _umbral_voz(calibrado=None):
    """Volumen mínimo para pintar el orbe de rojo (relativo a la calibración)."""
    if calibrado is None:
        calibrado = float(reconocedor.energy_threshold)
    suelo = float(getattr(settings, "UMBRAL_ENERGIA", 0) or 0)
    return min(max(suelo, 1.5 * float(calibrado)), 600.0)


def _pedir_confirmacion(orbe):
    """Escucha un sí/no para una acción delicada y la ejecuta o la cancela."""
    from modulos import cerebro
    from modulos.tts import decir

    respuesta = escuchar_una_vez(orbe)  # sin hacer falta decir "Jarvis"
    if respuesta and es_afirmacion(respuesta):
        diagnostico.anotar(f"confirmado: {respuesta}")
        cerebro.confirmar_pendiente()
        return True

    cerebro.cancelar_pendiente()
    if respuesta:
        diagnostico.anotar(f"cancelado: {respuesta}")
        decir("Vale, lo dejo.")
    return False


def _grabar_frase(orbe, fuente):
    """Graba una frase leyendo el micrófono trozo a trozo (rojo en vivo cuando hablas).

    Se lee ``fuente.stream.read()`` en el MISMO hilo (bloques de ~0,1 s), así:
      - el orbe se pone rojo en cuanto detecta tu voz, no al terminar la frase;
      - hay un tope de tiempo de verdad (sin hilos ni cerrar el flujo desde fuera, que era
        lo que tumbaba PortAudio y hacía desaparecer a Jarvis).

    Devuelve un AudioData, o None si no se oyó nada.
    """
    calibrado = _ajustar_umbral_mic()
    minimo = _umbral_voz(calibrado)
    # Para TRANSCRIBIR se es permisivo: si se exige mucho, un micro con poca ganancia deja
    # al asistente sordo.
    minimo_transcribir = max(40.0, 0.5 * calibrado)
    mostrar_rojo = bool(getattr(settings, "ORBE_MOSTRAR_ESCUCHA", False))

    tasa = getattr(fuente, "SAMPLE_RATE", 16000)
    ancho = getattr(fuente, "SAMPLE_WIDTH", 2)
    trozo = getattr(fuente, "CHUNK", 1024)
    duracion_trozo = trozo / float(tasa or 16000)

    antes = collections.deque(maxlen=max(1, int(0.4 / duracion_trozo)))  # pre-roll
    trozos = []
    pico = 0.0
    hablado = False
    ultimo_sonido = 0.0
    inicio = time.time()
    limite_espera = _ESPERA_VOZ            # segundos esperando a que empieces a hablar
    limite_frase = float(settings.LIMITE_FRASE)
    pausa = float(settings.PAUSA_FIN_FRASE)

    tts.escuchando.set()  # que el TTS no abra otro flujo de audio a la vez
    try:
        flujo = fuente.stream
        while True:
            ahora = time.time()
            if not hablado and (ahora - inicio) > limite_espera:
                return None  # nadie habló
            if hablado and (ahora - inicio) > limite_frase:
                break
            if hablado and (ahora - ultimo_sonido) > pausa:
                break  # se calló: frase terminada

            try:
                bloque = flujo.read(trozo)
            except Exception as e:  # noqa: BLE001
                print(f"[mic] la lectura falló ({e}); lo dejo por esta vez.")
                diagnostico.anotar(f"mic: lectura fallida ({e})")
                break
            if not bloque:
                break

            energia = _energia(bloque)
            pico = max(pico, energia)
            if energia >= minimo:
                if not hablado:
                    hablado = True
                    trozos.extend(antes)  # lo dicho justo antes de detectar la voz
                    antes.clear()
                    if mostrar_rojo:
                        _estado(orbe, OrbState.LISTENING)  # rojo EN VIVO mientras hablas
                ultimo_sonido = ahora
                trozos.append(bloque)
            elif hablado:
                trozos.append(bloque)
            else:
                antes.append(bloque)
    finally:
        tts.escuchando.clear()

    if not trozos:
        return None

    if pico < minimo_transcribir:
        if pico >= 60:  # algo se oyó, pero flojo: queda anotado para poder afinarlo
            aviso = (f"frase descartada por baja: pico {pico:.0f} "
                     f"(umbral {minimo:.0f}, calibrado {calibrado:.0f})")
            diagnostico.anotar(aviso)
            print(aviso)
        return None
    return sr.AudioData(b"".join(trozos), tasa, ancho)


def _transcribir(audio):
    """AudioData -> texto, o None si no se entiende. Nunca lanza excepción.

    Primero Groq Whisper (mejor con acentos y nombres, misma clave que el cerebro) y si
    falla —sin clave, sin red, límite— se cae a Google.
    """
    texto = None

    if getattr(settings, "USAR_GROQ_WHISPER", True):
        try:
            texto = reconocedor.recognize_groq(
                audio,
                language="es",
                model=getattr(settings, "GROQ_WHISPER_MODELO", "whisper-large-v3-turbo"),
            )
        except sr.UnknownValueError:
            return None  # se oyó algo, pero no es voz que se entienda
        except Exception as e:  # noqa: BLE001
            print(f"Groq Whisper no ha podido ({e}); pruebo con Google.")
            diagnostico.anotar(f"whisper: {e}")
            texto = None

    if texto is None:
        try:
            texto = reconocedor.recognize_google(audio, language="es-ES")
        except sr.UnknownValueError:
            return None
        except sr.RequestError:
            print("Error de conexión con el servicio de reconocimiento")
            diagnostico.anotar("reconocimiento: error de conexión")
            return None
        except Exception as e:  # noqa: BLE001
            print(f"Error reconociendo la voz (sigo escuchando): {e}")
            diagnostico.anotar(f"reconocimiento: {e}")
            return None

    texto = (texto or "").strip()
    if not texto:
        return None
    print(f"Escuchado: {texto}")
    diagnostico.anotar(f"oído: {texto}")
    return texto


# Palabras que no cuentan como "orden" cuando van junto al nombre ("oye Jarvis").
_RELLENO = ("oye", "eh", "hey", "hola", "escucha", "mira", "por favor", "buenas")


def _es_solo_nombre(texto):
    """True si solo ha dicho el nombre del asistente, sin orden detrás."""
    return tiene_wake_word(texto) and es_solo_wake_word(texto, settings.WAKE_WORDS, _RELLENO)


def escuchar_una_vez(orbe=None):
    """Escucha una frase y devuelve el texto, o None si no se entendió nada.

    Si solo se oye "Jarvis", **sigue escuchando** hasta que digas la orden (o te calles
    del todo), en vez de responder que no ha entendido.
    """
    # Medir el micro en paralelo es opcional: en algunos drivers de Windows, abrir un
    # segundo flujo mientras SpeechRecognition graba cierra el programa de golpe.
    con_nivel = bool(settings.ORBE_REACCIONA_AUDIO) and orbe is not None
    if con_nivel:
        nivel_audio.monitor.iniciar(_nivel(orbe))
    try:
        try:
            with microfono as fuente:
                try:
                    audio = _grabar_frase(orbe, fuente)
                except Exception as e:  # noqa: BLE001
                    # Si el detector de voz falla, volvemos al método de siempre.
                    print(f"Detector de voz no disponible ({e}); uso el modo clásico.")
                    diagnostico.anotar(f"detector de voz: {e}")
                    audio = reconocedor.listen(fuente, timeout=10, phrase_time_limit=settings.LIMITE_FRASE)

                if audio is None:
                    return None
                texto = _transcribir(audio)
                if texto is None:
                    return None

                # "Jarvis" y nada más: seguir escuchando la orden que viene detrás.
                continuaciones = int(getattr(settings, "CONTINUAR_TRAS_WAKE_WORD", 2))
                while continuaciones > 0 and _es_solo_nombre(texto):
                    continuaciones -= 1
                    print("(Te escucho, sigue...)")
                    diagnostico.anotar("solo dijo el nombre; sigo escuchando")
                    siguiente = _grabar_frase(orbe, fuente)
                    if siguiente is None:
                        break
                    mas = _transcribir(siguiente)
                    if not mas:
                        break
                    texto = f"{texto} {mas}".strip()

                if _es_solo_nombre(texto):
                    print("(No he oído ninguna orden después del nombre.)")
                    diagnostico.anotar("sin orden tras el nombre; sigo esperando")
                    return None
                return texto
        except sr.WaitTimeoutError:
            return None
        except Exception as e:  # noqa: BLE001  (un micro desconectado no debe matar el bucle)
            _avisar_micro(e)
            return None
    finally:
        if con_nivel:
            nivel_audio.monitor.detener()


def tiene_wake_word(texto):
    """True si la frase contiene (o se parece a) alguna palabra clave configurada."""
    return contiene_wake_word(texto, settings.WAKE_WORDS)


def _preparar_atajos(alternar_orbe, silenciar, alternar_pausa):
    """Activa los atajos globales (orbe, callar y pausa de privacidad) si están activados."""
    if not getattr(settings, "ATAJOS_ACTIVADOS", True):
        return
    try:
        from modulos import atajos

        atajos.registrar("orbe", getattr(settings, "ATAJO_ORBE", "ctrl+shift+j"), alternar_orbe)
        atajos.registrar("callar", getattr(settings, "ATAJO_CALLAR", "ctrl+shift+s"), silenciar)
        atajos.registrar("pausa", getattr(settings, "ATAJO_PAUSA", "ctrl+shift+p"), alternar_pausa)
        if atajos.iniciar():
            print(f"Atajos: {settings.ATAJO_ORBE} (orbe), {settings.ATAJO_CALLAR} (callar) "
                  f"y {settings.ATAJO_PAUSA} (micrófono on/off).")
            diagnostico.anotar("atajos globales activados")
    except Exception as e:  # noqa: BLE001
        print(f"[atajos] no he podido activarlos: {e}")


def _crear_orbe():
    """Crea el widget flotante. Si OpenGL o la transparencia fallan, se sigue sin interfaz."""
    if not getattr(settings, "ORBE_ACTIVADO", True):
        print("Orbe desactivado (--sin-orbe): escucho sin ventana.")
        return None
    try:
        orbe = OrbUI(
            size=(settings.ORBE_TAMANO, settings.ORBE_TAMANO),
            frameless=True,
            always_on_top=True,
            transparent=True,             # imprescindible para el modo layered
            transparent_mode="layered",   # alfa por píxel vía UpdateLayeredWindow
            corner=settings.ORBE_ESQUINA,
            margin=settings.ORBE_MARGEN,
            fps=settings.ORBE_FPS,
            orb_radius=settings.ORBE_RADIO,
            close_on_escape=True,
        )
        orbe.start()
        diagnostico.anotar(f"orbe: abierto {settings.ORBE_TAMANO}px en {settings.ORBE_ESQUINA}")
        return orbe
    except Exception as e:  # noqa: BLE001
        print(f"No he podido abrir la ventana del orbe ({e}). Sigo escuchando sin interfaz.")
        diagnostico.anotar(f"orbe: no pude abrirlo ({e})")
        return None


def escuchar_continuamente():
    _latir()  # "estoy vivo" desde el primer segundo (lo mira el portero)
    nombre, canales = _describir_microfono()
    if canales > 0:
        print(f"Micrófono: {nombre}")
        diagnostico.anotar(f"micrófono: {nombre} ({canales} canales)")
    else:
        print(f"AVISO: el dispositivo de entrada es '{nombre}', que no tiene micrófono.")
        print("Cambia el micrófono predeterminado en Windows (Configuración > Sonido).")
        diagnostico.anotar(f"micrófono inválido: {nombre} (0 canales)")

    try:
        with microfono as fuente:
            reconocedor.adjust_for_ambient_noise(fuente, duration=2)
    except Exception as e:  # noqa: BLE001
        _avisar_micro(e)

    _ajustar_umbral_mic()  # si la calibración se disparó, se acota
    umbral_inicial = _umbral_voz()
    print(f"Umbral de voz: {umbral_inicial:.0f} "
          f"(calibrado {reconocedor.energy_threshold:.0f}; si no te oye, baja UMBRAL_ENERGIA)")
    print("Asistente activo. Di 'Jarvis' + tu orden o tu pregunta. (Ctrl+C para salir)")
    diagnostico.anotar(f"umbral de voz: {umbral_inicial:.0f} "
                       f"(calibrado {reconocedor.energy_threshold:.0f})")

    # Iniciamos la ventana del orbe
    orbe = _crear_orbe()
    from modulos.tts import conectar_orbe, decir, silenciar
    conectar_orbe(orbe)
    _estado(orbe, OrbState.IDLE)  # Estado inicial: Azul

    # Recordatorios ("recuérdame...") y atajos globales (Ctrl+Shift+J / Ctrl+Shift+S).
    from modulos import recordatorios
    recordatorios.iniciar(decir)

    # Bot de Telegram: avisos al móvil y órdenes por escrito (si hay token en el .env).
    if getattr(settings, "TELEGRAM_ACTIVADO", True):
        from modulos import telegram
        telegram.iniciar()

        # Avisos: equipo encendido y aplicaciones que se abren.
        from modulos import vigilante
        if getattr(settings, "AVISO_ARRANQUE_ACTIVADO", True):
            vigilante.avisar_arranque()
        if getattr(settings, "AVISOS_APPS_ACTIVADOS", True):
            vigilante.iniciar()

        # El portero (encender Jarvis desde el móvil): si no está, se lanza ahora.
        try:
            from herramientas import portero
            portero.lanzar_si_falta()
        except Exception as e:  # noqa: BLE001
            print(f"[portero] no pude comprobarlo: {e}")

    def alternar_orbe():
        """Muestra u oculta el orbe sin cerrarlo (atajo Ctrl+Shift+J)."""
        actual = orbe  # ve siempre el orbe actual, aunque se haya cerrado antes
        if actual is None:
            print("[atajos] el orbe no está disponible.")
            return
        try:
            actual.set_visible(not actual.visible)
            print(f"[atajos] orbe {'visible' if actual.visible else 'oculto'}.")
        except Exception as e:  # noqa: BLE001
            print(f"[atajos] no he podido cambiar el orbe: {e}")

    def alternar_pausa():
        """Apaga o enciende el micrófono sin cerrar el asistente (Ctrl+Shift+P)."""
        from modulos.tts import decir as hablar

        if _pausado.is_set():
            _pausado.clear()
            print("[privacidad] micrófono encendido.")
            diagnostico.anotar("privacidad: micrófono encendido")
            hablar("Micrófono encendido.")
        else:
            _pausado.set()
            print("[privacidad] micrófono apagado.")
            diagnostico.anotar("privacidad: micrófono apagado")
            hablar("Micrófono apagado. Pulsa el mismo atajo para activarlo de nuevo.")

    _preparar_atajos(alternar_orbe, silenciar, alternar_pausa)

    # Vigilante: si el bucle se queda atascado mucho rato, reinicia el audio o el programa.
    threading.Thread(target=_vigilar_bucle, name="Vigilancia", daemon=True).start()
    _latir()

    # Recarga automática: si cambias el código (o el .env), se reinicia él solo.
    if getattr(settings, "RECARGA_AUTOMATICA", True):
        raiz = Path(__file__).resolve().parent.parent
        recarga.iniciar(raiz, _pedir_recarga,
                        estabilidad=float(getattr(settings, "RECARGA_ESPERA", 3.0)))
        print("[recarga] si cambio el código, me reinicio solo.")

    # Si venimos de una actualización, se cuenta en voz alta qué se ha instalado.
    if getattr(settings, "AVISO_ACTUALIZACION", True):
        actualizacion.anunciar(decir)

    # Y al encenderse, cuenta el día (agenda, tiempo, recordatorios) sin que se lo pidas.
    if getattr(settings, "BRIEFING_AL_ARRANCAR", True):
        try:
            from modulos import briefing
            briefing.dar_briefing()
        except Exception as e:  # noqa: BLE001
            print(f"[briefing] no pude dar el resumen al arrancar: {e}")
            diagnostico.anotar(f"briefing al arrancar: {e}")

    modo_charla_forzado = False

    ciclos_sin_voz = 0
    try:
        while True:
            try:
                _latir()  # "sigo vivo" (si esto se para, el vigilante actúa)

                if _ejecutar_recarga():  # el código ha cambiado: nos reiniciamos
                    return

                # Si cierras el orbe, el asistente se apaga (Ctrl+Shift+J solo lo oculta).
                if orbe is not None and not orbe.running:
                    if orbe.error is not None:
                        print(f"[orbe] La ventana ha fallado ({orbe.error}); sigo sin interfaz.")
                        diagnostico.anotar(f"orbe: fallo ({orbe.error})")
                        conectar_orbe(None)
                        orbe = None
                    else:
                        print("Has cerrado el orbe: apagando el asistente.")
                        diagnostico.anotar("apagado al cerrar la ventana")
                        break

                # Pausa de privacidad: micrófono apagado hasta que se vuelva a pulsar.
                if _pausado.is_set():
                    _estado(orbe, OrbState.IDLE)
                    time.sleep(0.3)
                    continue

                # ¿Te lo ha pedido apagar desde Telegram? Entonces se apaga de verdad.
                from modulos import telegram as _telegram
                if _telegram.salida_pedida():
                    print("Apagado pedido desde Telegram.")
                    diagnostico.anotar("apagado pedido desde Telegram")
                    break

                # Le pasamos el orbe a la función para que se ponga rojo al escuchar
                texto = escuchar_una_vez(orbe)

                # NADA MÁS TERMINAR DE ESCUCHAR, LO PONEMOS EN AZUL (IDLE)
                # Así, si no hay texto, se queda azul. Si hay texto, pasará a morado.
                _estado(orbe, OrbState.IDLE)

                if not texto:
                    # Cada minuto deja constancia de que sigue vivo y con qué umbral,
                    # para poder distinguir "no oye" de "está colgado".
                    ciclos_sin_voz += 1
                    if ciclos_sin_voz % 6 == 0:
                        umbral = _umbral_voz()
                        print(f"(sigo escuchando, sin oír voz; umbral {umbral:.0f})")
                        diagnostico.anotar(f"sigo escuchando sin oír voz (umbral {umbral:.0f})")
                    continue
                ciclos_sin_voz = 0

                if modo_charla_forzado or tiene_wake_word(texto):
                    if not modo_charla_forzado:
                        print("¡Palabra clave detectada!")

                    if modo_charla_forzado and re.search(r"\b(adios|salir)\b", _normalizar(texto)):
                        print("[Jarvis] Saliendo del modo conversación.")
                        modo_charla_forzado = False
                        _estado(orbe, OrbState.IDLE)
                        continue

                    _estado(orbe, OrbState.THINKING)  # El orbe se pone morado al pensar

                    # 1) ¿Es una orden propia ("modo trabajo")? Se ejecuta sin preguntar.
                    try:
                        orden = ordenes.ejecutar_por_nombre(texto)
                    except Exception as e:  # noqa: BLE001
                        print(f"[órdenes] fallo: {e}")
                        orden = None
                    if orden:
                        diagnostico.anotar(f"orden propia: {texto}")
                        decir(orden)
                        _estado(orbe, OrbState.IDLE)
                        continue

                    accion = interpretar_orden(texto, modo_charla=modo_charla_forzado)
                    print(accion)
                    diagnostico.anotar(f"acción: {accion}")

                    resultado = ejecutar_accion(accion)

                    if resultado == "confirmar":
                        # Acción delicada: hay que oír un "sí" antes de hacerla.
                        _pedir_confirmacion(orbe)
                        _estado(orbe, OrbState.IDLE)
                        continue

                    if resultado == "ignorar":
                        # Si te ha llamado por su nombre, NO es charla ajena: contesta.
                        # (Antes se quedaba callado y parecía que no te hacía caso.)
                        if tiene_wake_word(texto) and not modo_charla_forzado:
                            from modulos import conversacion
                            print("(Te ha llamado por su nombre: contesto.)")
                            _estado(orbe, OrbState.SPEAKING)
                            decir(conversacion.responder_pregunta(texto))
                            _estado(orbe, OrbState.IDLE)
                            continue
                        print("(Ignorando charla ajena...)")
                        _estado(orbe, OrbState.IDLE)
                        continue

                    if resultado == "salir":
                        print("Asistente apagado.")
                        diagnostico.anotar("apagado por orden del usuario")
                        break

                    if resultado == "modo_charla":
                        modo_charla_forzado = True
                        _estado(orbe, OrbState.IDLE)
                        print("(Modo conversación activo. Di 'adiós' para salir.)")
                    else:
                        _estado(orbe, OrbState.IDLE)

            except KeyboardInterrupt:
                print("\nAsistente detenido.")
                break
            except Exception as e:  # noqa: BLE001
                print(f"Error inesperado (sigo escuchando): {e}")
                diagnostico.anotar(f"error inesperado: {e}")
    finally:
        diagnostico.anotar("===== cierre =====")
        # Deja constancia del cierre limpio: el portero lo usa para no "resucitar" a Jarvis
        # cuando se lo has pedido, y para reiniciarlo si se ha caído de golpe.
        try:
            (settings.CARPETA_DATOS / "cerrado.txt").write_text(
                str(int(time.time())), encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
        if orbe is not None:
            orbe.stop()  # Cerramos la ventana al salir


if __name__ == "__main__":
    escuchar_continuamente()
