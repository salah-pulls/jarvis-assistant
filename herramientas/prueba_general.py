"""Prueba general de Jarvis: comprueba de verdad cada pieza.

    python herramientas/prueba_general.py              # todo (manda 1 mensaje y crea/borra 1 evento)
    python herramientas/prueba_general.py --sin-envios # sin tocar Telegram ni Google Calendar
    python herramientas/prueba_general.py --rapido     # sin las pruebas de red más lentas

Cada prueba dice OK o FALLO con el detalle. Al final, resumen y código de salida.
"""
from __future__ import annotations

import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(RAIZ / ".env")

ENVIOS = "--sin-envios" not in sys.argv
RAPIDO = "--rapido" in sys.argv


def _texto(valor, maximo=90):
    return str(valor or "").replace("\n", " ")[:maximo]


# ------------------------------------------------------------------ pruebas
def claves():
    esperadas = ["GROQ_API_KEY", "FISHAUDIO_API_KEY", "OPENWEATHER_API_KEY",
                 "TELEGRAM_TOKEN", "TELEGRAM_CHAT_ID", "GOOGLE_CLIENT_ID"]
    faltan = [c for c in esperadas if not os.getenv(c)]
    return (not faltan), ("todas" if not faltan else "faltan: " + ", ".join(faltan))


def cerebro_modelos():
    from groq import Groq
    cliente = Groq(api_key=os.getenv("GROQ_API_KEY"))
    modelos = [m.id for m in cliente.models.list().data]
    faltan = [m for m in ("openai/gpt-oss-20b", "openai/gpt-oss-120b") if m not in modelos]
    return not faltan, f"{len(modelos)} modelos"


def cerebro_entiende():
    from modulos import cerebro
    casos = {
        "Jarvis, abre chrome": "abrir_app",
        "Jarvis, pon música": None,
        "Jarvis, apágate": "apagar_asistente",
        "Jarvis, qué tiempo hace mañana": None,
        "Jarvis, apunta al dentista el viernes a las 10": "anotar_evento",
    }
    fallos = []
    for frase, esperado in casos.items():
        accion = cerebro.interpretar_orden(frase)
        tipo = (accion or {}).get("accion")
        if tipo in (None, "", "ignorar") or (esperado and tipo != esperado):
            fallos.append(f"{frase} → {tipo}")
    return not fallos, ("bien" if not fallos else "; ".join(fallos)[:120])


def conversacion_responde():
    from modulos import conversacion
    respuesta = conversacion.responder_pregunta("Dime en una frase qué es un agujero negro.")
    return bool(respuesta and len(respuesta) > 15), _texto(respuesta, 80)


def busqueda_web():
    from modulos import busqueda
    resultados = busqueda.buscar("precio del bitcoin hoy", limite=2)
    return bool(resultados), f"{len(resultados)} resultado(s): " + (resultados[0]["titulo"][:60]
                                                                  if resultados else "-")


def wikipedia():
    from modulos import busqueda
    resultados = busqueda.buscar_wikipedia("Pedro Sánchez", 1)
    return bool(resultados), _texto(resultados[0]["resumen"] if resultados else "-", 70)


def divisas():
    from modulos import internet
    texto = internet.convertir_divisa("100 dolares a euros")
    return "EUR" in texto, _texto(texto, 70)


def cripto():
    from modulos import internet
    texto = internet.precio_cripto("bitcoin")
    return "euros" in texto, _texto(texto, 70)


def prevision():
    from modulos import clima
    texto = clima.describir_prevision(2)
    return "máxima" in texto, _texto(texto, 80)


def cartelera(nombre):
    from modulos import cine
    texto = cine.cartelera_cine(f"qué ponen hoy en el {nombre}")
    return "hoy:" in texto.lower(), _texto(texto, 80)


def ficha_pelicula():
    from modulos import cine
    texto = cine.ficha("El padrino")
    return len(texto) > 60, _texto(texto, 80)


def microfono():
    import speech_recognition as sr
    with sr.Microphone() as fuente:
        reconocedor = sr.Recognizer()
        reconocedor.adjust_for_ambient_noise(fuente, duration=1)
    return True, f"umbral {reconocedor.energy_threshold:.0f}"


def voz_genera():
    from modulos import tts
    ruta = Path(tts._CARPETA_AUDIO) / "prueba_general.mp3"
    tts._generar_mp3("Prueba general de voz.", str(ruta))
    tamano = ruta.stat().st_size if ruta.exists() else 0
    if ruta.exists():
        ruta.unlink()
    return tamano > 1000, f"{tamano // 1024} KB"


def agenda_local():
    from modulos import agenda
    marcado = "PRUEBA GENERAL (borrar)"
    respuesta = agenda.anotar(marcado, "pasado mañana a las 03:00")
    consulta = agenda.que_tengo("pasado mañana")
    eventos = [e for e in agenda._cargar() if e.get("titulo") == marcado]
    agenda._guardar([e for e in agenda._cargar() if e.get("titulo") != marcado])
    return ("Apuntado" in respuesta and marcado in consulta), _texto(respuesta, 70)


def google_calendar():
    from modulos import google_calendar
    if not google_calendar.autorizado():
        return False, "sin autorizar (python -m modulos.google_calendar --autorizar)"
    inicio = (datetime.now() + timedelta(days=1)).replace(hour=3, minute=0, second=0, microsecond=0)
    identificador = google_calendar.crear_evento("PRUEBA GENERAL (borrar)", inicio)
    if not identificador:
        return False, "no pude crear el evento"
    esta = any(e.get("summary") == "PRUEBA GENERAL (borrar)"
               for e in google_calendar.listar_eventos(inicio, inicio + timedelta(hours=2)))
    google_calendar.borrar_evento(identificador)
    return esta, "creado y borrado" if esta else "creado pero no aparece"


def telegram_envia():
    from modulos import telegram
    if not telegram.configurado():
        return False, "sin token o chat id"
    enviado = telegram.enviar("🔎 Prueba general de Jarvis en marcha.")
    return enviado, "mensaje enviado" if enviado else "no se pudo enviar"


def ventanas():
    from modulos import ventanas as v
    monitores = v._monitores()
    return len(monitores) >= 1, f"{len(monitores)} monitor(es), ventana activa: {v._titulo(v._activa())[:40]}"


def dictado():
    from modulos import dictado as d
    eventos = d.eventos_tecla("ñ andú")
    return len(eventos) == 2 * len("ñ andú"), f"{len(eventos)} eventos de teclado"


def memoria():
    from modulos import memoria
    memoria.guardar_dato("prueba_general", "esto es una prueba")
    guardado = "prueba general" in memoria.datos_del_usuario()
    memoria.olvidar_dato("prueba_general")
    return guardado, "guardado y olvidado" if guardado else "no se guardó"


def ajustes():
    from herramientas import ajustes as a
    valores = a.valores_actuales()
    faltan = [c for c in a.CLAVES if c not in valores]
    return not faltan, f"{len(valores)} ajustes" if not faltan else f"faltan {faltan[:3]}"


def vigilante():
    from modulos import vigilante as vig
    visibles = vig._ventanas()
    return len(visibles) >= 1, f"{len(visibles)} ventanas visibles"


def portero():
    from herramientas import portero as p
    activo = p.portero_vivo()
    latido = p._latido()
    edad = f"{int(time.time() - latido)} s" if latido else "sin latido"
    return activo, f"activo={activo}, último latido: {edad}"


def instancia():
    from modulos import instancia as i
    return i.existe(), "hay un Jarvis abierto" if i.existe() else "Jarvis cerrado"


def diagnostico():
    from herramientas import diagnostico as d
    resultados = d.ejecutar()
    fallos = [n for n, ok, _ in resultados if not ok]
    return not fallos, "todo bien" if not fallos else "fallan: " + ", ".join(fallos)


CHECKS = [
    ("Claves .env", claves, False),
    ("Groq: modelos", cerebro_modelos, False),
    ("Cerebro entiende órdenes", cerebro_entiende, True),
    ("Conversación", conversacion_responde, True),
    ("Búsqueda web", busqueda_web, True),
    ("Wikipedia", wikipedia, True),
    ("Divisas", divisas, True),
    ("Cripto", cripto, True),
    ("Previsión del tiempo", prevision, True),
    ("Cartelera Yelmo", lambda: cartelera("yelmo"), True),
    ("Cartelera Ocine", lambda: cartelera("ocine"), True),
    ("Ficha de película", ficha_pelicula, True),
    ("Micrófono", microfono, False),
    ("Voz (generar audio)", voz_genera, True),
    ("Agenda local", agenda_local, False),
    ("Google Calendar", google_calendar, True),
    ("Telegram (enviar)", telegram_envia, False),
    ("Ventanas y monitores", ventanas, False),
    ("Dictado", dictado, False),
    ("Memoria", memoria, False),
    ("Panel de ajustes", ajustes, False),
    ("Vigilante de apps", vigilante, False),
    ("Portero", portero, False),
    ("Instancia única", instancia, False),
    ("Diagnóstico general", diagnostico, True),
]


def main():
    print("PRUEBA GENERAL DE JARVIS")
    print("=" * 64)
    resultados = []
    for nombre, funcion, lenta in CHECKS:
        if RAPIDO and lenta:
            resultados.append((nombre, None, "saltada (--rapido)"))
            continue
        if not ENVIOS and nombre.startswith(("Google Calendar", "Telegram")):
            resultados.append((nombre, None, "saltada (--sin-envios)"))
            continue
        inicio = time.time()
        try:
            ok, detalle = funcion()
        except Exception as e:  # noqa: BLE001
            ok, detalle = False, f"{type(e).__name__}: {e}"[:100]
        segundos = time.time() - inicio
        marca = "OK   " if ok else ("--   " if ok is None else "FALLO")
        resultados.append((nombre, ok, detalle))
        print(f"[{marca}] {nombre:<26} {detalle}  ({segundos:.1f}s)")

    print("=" * 64)
    fallos = [n for n, ok, _ in resultados if ok is False]
    saltadas = [n for n, ok, _ in resultados if ok is None]
    print(f"{len(resultados) - len(fallos) - len(saltadas)} bien, "
          f"{len(fallos)} mal, {len(saltadas)} saltadas")
    if fallos:
        print("Fallan: " + ", ".join(fallos))
    return 0 if not fallos else 1


if __name__ == "__main__":
    sys.exit(main())
