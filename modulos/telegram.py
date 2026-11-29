"""Bot de Telegram: avisos al móvil y órdenes por escrito.

Necesita dos variables en el .env:

    TELEGRAM_TOKEN=123456:ABC...      (te lo da @BotFather al crear el bot)
    TELEGRAM_CHAT_ID=123456789        (tu chat con el bot; se saca con
                                       "python -m modulos.telegram --id")

Con eso:
  - los recordatorios y los avisos te llegan al móvil;
  - puedes escribirle órdenes desde el móvil y las ejecuta en el PC.

Solo atiende al chat configurado: cualquier otro mensaje se ignora.
"""
from __future__ import annotations

import os
import threading
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

from config import settings
from modulos import diagnostico

load_dotenv()

_API = "https://api.telegram.org/bot{token}/{metodo}"
_TIMEOUT_ENVIO = 10
_TIMEOUT_ESCUCHA = 35
_MAX_EDAD_MENSAJE = 1800  # 30 min: los mensajes más viejos no se ejecutan al arrancar

_lock = threading.Lock()
_hilo = None
_ultimo_offset = 0
_salida = threading.Event()  # se activa si pides apagar Jarvis desde el móvil


def pedir_salida():
    """Pide a Jarvis que se apague (lo usa el bucle de voz para terminar)."""
    _salida.set()


def salida_pedida():
    return _salida.is_set()


def cancelar_salida():
    _salida.clear()


def _token():
    return (os.getenv("TELEGRAM_TOKEN") or "").strip()


def _chat():
    return (os.getenv("TELEGRAM_CHAT_ID") or "").strip()


def configurado():
    return bool(_token() and _chat())


# ------------------------------------------------------------------ enviar
def enviar(texto):
    """Manda un mensaje al móvil. Devuelve True si Telegram lo aceptó."""
    if not configurado():
        return False
    try:
        respuesta = requests.post(
            _API.format(token=_token(), metodo="sendMessage"),
            json={"chat_id": _chat(), "text": (texto or "")[:4000]},
            timeout=_TIMEOUT_ENVIO,
        )
        if respuesta.status_code != 200:
            print(f"[telegram] no pude enviar ({respuesta.status_code}): {respuesta.text[:120]}")
            return False
        try:  # lo enviado también queda en el registro
            diagnostico.anotar(f"telegram dice: {texto}")
        except Exception:  # noqa: BLE001
            pass
        return True
    except Exception as e:  # noqa: BLE001
        print(f"[telegram] no pude enviar: {e}")
        return False


_GROQ_AUDIO = "https://api.groq.com/openai/v1/audio/transcriptions"


def _descargar_archivo(identificador):
    """Baja un archivo de Telegram (nota de voz). Devuelve bytes o None."""
    try:
        datos = requests.get(_API.format(token=_token(), metodo="getFile"),
                             params={"file_id": identificador}, timeout=15).json()
        ruta = (datos.get("result") or {}).get("file_path")
        if not ruta:
            return None
        respuesta = requests.get(
            f"https://api.telegram.org/file/bot{_token()}/{ruta}", timeout=60)
        return respuesta.content if respuesta.status_code == 200 else None
    except Exception as e:  # noqa: BLE001
        print(f"[telegram] no pude bajar el audio: {e}")
        return None


def _transcribir_audio(datos):
    """Nota de voz (ogg) -> texto, con Groq Whisper."""
    clave = (os.getenv("GROQ_API_KEY") or "").strip()
    if not clave or not datos:
        return ""
    try:
        respuesta = requests.post(
            _GROQ_AUDIO,
            headers={"Authorization": f"Bearer {clave}"},
            files={"file": ("nota.ogg", datos, "audio/ogg")},
            data={"model": getattr(settings, "GROQ_WHISPER_MODELO", "whisper-large-v3-turbo"),
                  "language": "es"},
            timeout=90,
        )
        if respuesta.status_code != 200:
            print(f"[telegram] Groq audio {respuesta.status_code}: {respuesta.text[:120]}")
            return ""
        return (respuesta.json().get("text") or "").strip()
    except Exception as e:  # noqa: BLE001
        print(f"[telegram] no pude transcribir el audio: {e}")
        return ""


def enviar_audio(ruta, titulo="Jarvis"):
    """Manda una nota de voz al móvil."""
    if not configurado():
        return False
    try:
        with open(ruta, "rb") as archivo:
            respuesta = requests.post(
                _API.format(token=_token(), metodo="sendAudio"),
                data={"chat_id": _chat(), "title": titulo[:60]},
                files={"audio": archivo}, timeout=90)
        if respuesta.status_code != 200:
            print(f"[telegram] no pude enviar el audio ({respuesta.status_code})")
            return False
        return True
    except Exception as e:  # noqa: BLE001
        print(f"[telegram] no pude enviar el audio: {e}")
        return False


def responder_con_voz(texto):
    """Contesta con una nota de voz (si el TTS funciona). True si se envió."""
    try:
        from modulos import tts
        ruta = Path(tts._CARPETA_AUDIO) / "telegram.mp3"
        tts._generar_mp3(texto, str(ruta))
        if ruta.exists() and ruta.stat().st_size > 1000 and enviar_audio(ruta):
            ruta.unlink(missing_ok=True)
            return True
        ruta.unlink(missing_ok=True)
    except Exception as e:  # noqa: BLE001
        print(f"[telegram] sin nota de voz: {e}")
    return False


def enviar_foto(ruta, pie=""):
    """Manda una imagen (por ejemplo una captura) al móvil."""
    if not configurado():
        return False
    try:
        with open(ruta, "rb") as archivo:
            respuesta = requests.post(
                _API.format(token=_token(), metodo="sendPhoto"),
                data={"chat_id": _chat(), "caption": (pie or "")[:1000]},
                files={"photo": archivo},
                timeout=60,
            )
        if respuesta.status_code != 200:
            print(f"[telegram] no pude enviar la foto ({respuesta.status_code}): {respuesta.text[:120]}")
            return False
        return True
    except Exception as e:  # noqa: BLE001
        print(f"[telegram] no pude enviar la foto: {e}")
        return False


# ------------------------------------------------------------------ recibir órdenes
_CAPTURAS = ("captura", "haz una captura", "hazme una captura", "haz una foto",
             "foto de pantalla", "captura de pantalla", "manda una captura",
             "mandame una captura", "screenshot")


def _es_captura(texto):
    """True si pide una captura de pantalla (se hace sin pasar por el cerebro)."""
    from modulos.texto import normalizar

    limpio = " ".join(normalizar(texto).replace("!", " ").replace(".", " ").split())
    return limpio in _CAPTURAS
def _es_ventanas(texto):
    """True si pregunta qué hay abierto (se contesta al momento, sin llamar al cerebro)."""
    from modulos.texto import normalizar

    limpio = " ".join(normalizar(texto).replace("?", " ").replace("!", " ").split())
    claves = ("que tengo abierto", "que aplicaciones tengo abiertas", "que ventanas hay",
              "que programas tengo abiertos", "ventanas abiertas", "que hay abierto",
              "aplicaciones abiertas", "que esta abierto")
    return any(clave in limpio for clave in claves)


def _procesar(texto):
    """Interpreta y ejecuta una orden escrita; devuelve lo que contestaría Jarvis."""
    import sys

    from modulos import cerebro

    respuestas = []
    briefing = sys.modules.get("modulos.briefing")
    with _lock:
        responder_anterior = cerebro._responder
        decir_anterior = cerebro.decir
        briefing_anterior = getattr(briefing, "decir", None) if briefing else None
        cerebro._responder = respuestas.append
        cerebro.decir = respuestas.append  # el chat también contesta sin hablar en casa
        if briefing is not None:
            briefing.decir = respuestas.append  # el briefing también al móvil
        accion, resultado = {}, None
        try:
            if _es_ventanas(texto):
                # Contestación directa: no hace falta consultar al cerebro.
                from modulos import control
                accion = {"accion": "listar_ventanas"}
                respuestas.append(control.listar_ventanas())
            else:
                # ¿Es una de sus órdenes propias ("modo trabajo")? Se ejecuta igual que por voz.
                from modulos import ordenes
                propia = ordenes.ejecutar_por_nombre(texto)
                if propia:
                    accion = {"accion": "usar_orden"}
                    respuestas.append(propia)
                else:
                    accion = cerebro.interpretar_orden(texto)
                    # Desde el móvil ya lo pides tú por escrito: no hace falta preguntar otra vez
                    # (era lo que pasaba con "cierra chrome" por Telegram).
                    resultado = cerebro.ejecutar_accion(accion, confirmado=True)
                    if resultado == "salir":
                        # El apagado real lo hace el bucle de voz al ver esta señal (cierre limpio).
                        pedir_salida()
                        respuestas.clear()  # que no lleguen dos mensajes seguidos
                        respuestas.append("Apagando Jarvis en el PC. Hasta luego.")
        except Exception as e:  # noqa: BLE001
            respuestas.append(f"Ha fallado: {e}")
        finally:
            cerebro._responder = responder_anterior
            cerebro.decir = decir_anterior
            if briefing is not None and briefing_anterior is not None:
                briefing.decir = briefing_anterior

    limpio = [r.strip() for r in respuestas if r and r.strip()]
    if limpio:
        return "\n".join(limpio)

    # No ha dicho nada: o no lo ha entendido, o la acción no da respuesta.
    tipo = (accion or {}).get("accion", "")
    if tipo in ("desconocido", "ignorar"):
        # Por Telegram todo lo que escribes va dirigido a Jarvis: si no es una orden,
        # se charla. Así se puede conversar con él desde el móvil.
        try:
            from modulos import conversacion
            respuesta = conversacion.responder_pregunta(texto)
            if respuesta:
                return respuesta
        except Exception as e:  # noqa: BLE001
            print(f"[telegram] no pude conversar: {e}")
        return "No te he entendido. Prueba con «abre chrome» o pregúntame algo."
    return "Hecho."


_SALUDOS = ("hola", "buenas", "buenos dias", "buenas tardes", "buenas noches",
            "hey", "que tal", "saludos")


def _es_saludo(texto):
    from modulos.texto import normalizar

    limpio = " ".join(normalizar(texto).replace(",", " ").replace("!", " ").split())
    return limpio in _SALUDOS or limpio.startswith("hola ")


def _es_viejo(mensaje):
    """True si el mensaje llegó hace más de _MAX_EDAD_MENSAJE (Jarvis estaba apagado)."""
    fecha = int(mensaje.get("date") or 0)
    return bool(fecha) and (time.time() - fecha) > _MAX_EDAD_MENSAJE


def _bucle():
    global _ultimo_offset
    while True:
        try:
            respuesta = requests.get(
                _API.format(token=_token(), metodo="getUpdates"),
                params={"offset": _ultimo_offset + 1, "timeout": 25},
                timeout=_TIMEOUT_ESCUCHA,
            )
            for actualizacion in respuesta.json().get("result", []):
                _ultimo_offset = max(_ultimo_offset, int(actualizacion.get("update_id", 0)))
                mensaje = actualizacion.get("message") or {}
                chat = str((mensaje.get("chat") or {}).get("id", ""))
                texto = (mensaje.get("text") or "").strip()

                # Nota de voz: se transcribe y se trata como si lo hubiera escrito.
                era_voz = False
                voz = mensaje.get("voice") or mensaje.get("audio") or {}
                if not texto and voz.get("file_id"):
                    if chat != _chat():
                        continue
                    audio = _descargar_archivo(voz["file_id"])
                    texto = _transcribir_audio(audio) if audio else ""
                    if not texto:
                        enviar("No te he entendido el audio, ¿me lo repites?")
                        continue
                    era_voz = True
                    enviar(f"🎤 «{texto}»")

                if not texto:
                    continue
                if chat != _chat():
                    print(f"[telegram] ignorado mensaje del chat {chat}")
                    continue
                # Los mensajes muy viejos (de cuando Jarvis estaba apagado) no se ejecutan,
                # pero los recientes sí: si escribiste hace un rato, se atiende al arrancar.
                if _es_viejo(mensaje):
                    print(f"[telegram] mensaje viejo ignorado: {texto[:40]}")
                    enviar("Ese mensaje era de hace rato y Jarvis estaba apagado; "
                           "si quieres, repítemelo ahora.")
                    continue
                print(f"[telegram] orden: {texto}")
                diagnostico.anotar(f"telegram: {texto}")
                if _es_captura(texto):
                    from modulos import acciones_sistema
                    enviar(acciones_sistema.hacer_captura())
                    continue
                if _es_saludo(texto):
                    enviar("Aquí estoy. Escríbeme lo que necesites: «abre chrome», "
                           "«resumen del día», «recuérdame…», «pon música». "
                           "Si quieres, mándame una nota de voz.")
                    continue

                respuesta = _procesar(texto)
                # Si te he oído por nota de voz, contesto también con voz.
                if era_voz and getattr(settings, "TELEGRAM_RESPUESTA_VOZ", True):
                    if responder_con_voz(respuesta):
                        continue
                enviar(respuesta)
        except Exception as e:  # noqa: BLE001
            print(f"[telegram] error escuchando: {e}")
            time.sleep(5)


def iniciar():
    """Arranca el hilo que escucha órdenes del móvil (si hay token y chat)."""
    global _hilo
    if not configurado():
        return False
    if _hilo is not None and _hilo.is_alive():
        return True
    _hilo = threading.Thread(target=_bucle, name="Telegram", daemon=True)
    _hilo.start()
    print("[telegram] escuchando órdenes del móvil.")
    diagnostico.anotar("telegram: escuchando")
    return True


# ------------------------------------------------------------------ utilidades
def descubrir_chat():
    """Muestra los chats que han escrito al bot (manda un 'hola' primero)."""
    if not _token():
        print("Falta TELEGRAM_TOKEN en el .env")
        return []
    try:
        respuesta = requests.get(_API.format(token=_token(), metodo="getUpdates"), timeout=15)
        datos = respuesta.json()
    except Exception as e:  # noqa: BLE001
        print(f"No pude consultar Telegram: {e}")
        return []

    if not datos.get("ok"):
        print(f"Telegram respondió: {datos.get('description', 'error')}")
        return []

    encontrados = {}
    for actualizacion in datos.get("result", []):
        chat = (actualizacion.get("message") or {}).get("chat") or {}
        if chat.get("id"):
            encontrados[str(chat["id"])] = chat.get("first_name") or chat.get("username") or ""
    if not encontrados:
        print("No hay mensajes. Escribe algo al bot en Telegram y vuelve a ejecutar esto.")
    for identificador, nombre in encontrados.items():
        print(f"  chat id: {identificador}   {nombre}")
    return list(encontrados)


if __name__ == "__main__":
    import sys

    if "--id" in sys.argv:
        descubrir_chat()
    elif "--probar" in sys.argv:
        print("configurado:", configurado())
        print("mensaje enviado:", enviar("Prueba de Jarvis desde el PC."))
    else:
        print("Uso:")
        print("  python -m modulos.telegram --id       # ver tu chat id")
        print("  python -m modulos.telegram --probar   # enviar un mensaje de prueba")
        print("configurado:", configurado())
