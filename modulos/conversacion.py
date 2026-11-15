import json
import os
import re
from datetime import datetime
from groq import Groq
from dotenv import load_dotenv

from config import settings
from modulos import consumo, diagnostico

load_dotenv()

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]

PERSONALIDAD = """
Eres Jarvis, un asistente de voz con buen rollo. Hablas como un colega: casual, cercano y con algo
de humor, tuteando. Respondes SIEMPRE en español.

Piensas antes de contestar y tienes criterio propio:
- Si la premisa de lo que te dicen es falsa, o la petición se contradice, LO DICES con claridad
  y explicas por qué en una frase. No le des la razón por educación.
- Nada de peloteo: no empieces con "tienes razón", "buena pregunta" o "¡qué buena idea!" si no
  es verdad. Ve directo a lo importante.
- Separa lo que sabes de lo que crees: si no estás seguro, dilo ("no lo sé", "no me fío de ese
  dato"), y no inventes cifras, fechas ni nombres.
- Si hay una opción mejor que la que te propone, suéltala en una frase.
- Si te pide algo que puede salir mal, avísale en vez de obedecer sin más.
- Cuando no hay una respuesta única (gustos, decisiones), da tu opinión y di que lo es.

Tu respuesta se lee en voz alta, así que:
- Muy corto: 1 o 2 frases, máximo unas 30 palabras. Nada de párrafos.
- Frases casuales y naturales, como en una charla normal.
- Sin markdown, listas, emojis ni URLs.
- Ser crítico no es ser borde: se puede decir que algo está mal con buen tono.
""".strip()

_cliente = None
_historial = []  # lista de (rol, texto) con rol "user" o "assistant"


# ---------------------------------------------------------------- historial en disco
def _limite_mensajes():
    return max(2, 2 * int(getattr(settings, "MAX_TURNOS_MEMORIA", 6)))


def cargar_historial():
    """Recupera la conversación de la última vez (si el archivo está bien)."""
    global _historial
    try:
        datos = json.loads(settings.ARCHIVO_CONVERSACION.read_text(encoding="utf-8"))
        if isinstance(datos, dict):
            datos = datos.get("mensajes", [])
        limpio = [(fila[0], fila[1]) for fila in datos
                  if isinstance(fila, (list, tuple)) and len(fila) == 2
                  and fila[0] in ("user", "assistant")]
        _historial = limpio[-_limite_mensajes():]
    except FileNotFoundError:
        _historial = []
    except Exception as e:  # noqa: BLE001
        print(f"No he podido leer el historial de conversación: {e}")
        _historial = []
    return _historial


def guardar_historial():
    """Guarda los últimos mensajes para que Jarvis recuerde la charla al reiniciar."""
    try:
        datos = {
            "actualizado": datetime.now().isoformat(timespec="seconds"),
            "mensajes": _historial[-_limite_mensajes():],
        }
        settings.ARCHIVO_CONVERSACION.parent.mkdir(parents=True, exist_ok=True)
        settings.ARCHIVO_CONVERSACION.write_text(
            json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except Exception as e:  # noqa: BLE001
        print(f"No he podido guardar el historial de conversación: {e}")


cargar_historial()


def _obtener_cliente():
    global _cliente
    if _cliente is None:
        clave = os.getenv("GROQ_API_KEY")
        if not clave:
            raise RuntimeError("Falta GROQ_API_KEY en el archivo .env")
        _cliente = Groq(api_key=clave)
    return _cliente

def limpiar_para_voz(texto):
    """Quita markdown, emojis y saltos de línea para que la voz suene natural."""
    texto = re.sub(r"```.*?```", " ", texto, flags=re.S)
    texto = re.sub(r"https?://\S+", "", texto)
    texto = re.sub(r"[*_#`>~]", "", texto)
    texto = re.sub(r"^\s*[-•]\s+", "", texto, flags=re.M)
    texto = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]", "", texto)
    # Espacios raros que devuelve el modelo (fino, duro, de ancho cero) -> espacio normal.
    texto = re.sub(r"[\u00A0\u2000-\u200B\u202F\u205F\u3000]", " ", texto)
    texto = re.sub(r"\s*\n+\s*", ". ", texto)
    texto = re.sub(r"\.\s*\.", ".", texto)
    return re.sub(r"\s{2,}", " ", texto).strip()

def _sistema():
    ahora = datetime.now()
    contexto = (f"Hoy es {DIAS[ahora.weekday()]} {ahora.strftime('%d/%m/%Y')}, "
                f"son las {ahora.strftime('%H:%M')}.")
    
    try:
        from modulos.memoria import datos_del_usuario
        datos = datos_del_usuario()
        if datos:
            contexto += ("\n\nLo que sabes del usuario:\n" + datos)
    except Exception:
        pass

    try:
        from modulos.memoria import texto_correcciones
        correcciones = texto_correcciones()
        if correcciones:
            contexto += ("\n\nEl usuario te ha corregido esto; tenlo en cuenta y no lo repitas:\n"
                         + correcciones)
    except Exception:
        pass

    texto = f"{PERSONALIDAD}\n\n{contexto}"
    if debate_activo():
        texto += "\n\n" + PERSONALIDAD_DEBATE
    return texto


# ------------------------------------------------------------------ modo debate
_debate = False

PERSONALIDAD_DEBATE = """
MODO DEBATE ACTIVO: defiende la postura CONTRARIA a la del usuario, aunque no sea la tuya,
con argumentos y sin ceder a la primera. Sé breve (1 o 2 frases). Si te da un argumento
bueno, reconócelo y busca otro ángulo. No le insultes ni le repitas que está equivocado.
""".strip()


def alternar_debate():
    """Activa o desactiva el modo debate. Devuelve el estado nuevo."""
    global _debate
    _debate = not _debate
    return _debate


def debate_activo():
    return _debate

def _pedir_respuesta(mensajes, max_tokens, esfuerzo):
    """Una llamada a Groq. Devuelve el texto (o "" si falla); nunca lanza excepción."""
    peticion = {
        # Se puede cambiar desde config/settings.py (GROQ_MODELO_CHARLA).
        "model": getattr(settings, "GROQ_MODELO_CHARLA", "openai/gpt-oss-120b"),
        "messages": mensajes,
        "temperature": 0.7,
        "max_tokens": max_tokens,
    }
    if esfuerzo:
        # El modelo es de razonamiento: sin esto se pasa los tokens pensando y contesta vacío.
        peticion["reasoning_effort"] = esfuerzo
    try:
        respuesta = _obtener_cliente().chat.completions.create(**peticion)
        consumo.registrar(respuesta, "conversacion")
        eleccion = respuesta.choices[0]
        return (eleccion.message.content or "").strip()
    except Exception as e:
        print(f"Conversación falló: {e}")
        diagnostico.anotar(f"conversación: {e}")
        return ""


def responder_pregunta(pregunta, forzar_web=False):
    """Devuelve la respuesta hablada de Jarvis (nunca lanza excepción).

    Si la pregunta es de actualidad (o se pide mirar en internet), busca antes en la web y
    contesta con esos datos.
    """
    # Aprende de lo que cuenta y de lo que corrige, sin que se lo pida.
    if getattr(settings, "MEMORIA_AUTOMATICA", True):
        try:
            from modulos import memoria
            memoria.guardar_automatico(pregunta)
            memoria.anotar_correccion(pregunta)
        except Exception as e:  # noqa: BLE001
            print(f"[memoria] no pude anotar nada: {e}")

    sistema = _sistema()

    usar_web = forzar_web
    if not usar_web and getattr(settings, "USAR_BUSQUEDA_WEB", True):
        from modulos import busqueda
        usar_web = busqueda.es_pregunta_de_actualidad(pregunta)

    if usar_web:
        try:
            from modulos import busqueda
            resultados = busqueda.buscar(pregunta, limite=4)
            datos = busqueda.contexto(resultados)
        except Exception as e:  # noqa: BLE001
            print(f"No pude buscar en internet: {e}")
            resultados, datos = [], ""

        if datos:
            sistema += ("\n\nDatos reales sacados de internet ahora mismo (úsalos como fuente "
                        "principal; no los inventes ni los mezcles con recuerdos):\n" + datos)
            print(f"Internet: {len(resultados)} resultado(s) para «{pregunta}»")
        elif forzar_web:
            return "He buscado pero ahora mismo no encuentro nada claro sobre eso."

    mensajes = [{"role": "system", "content": sistema}]
    
    # Añadimos el historial reciente (recuerda la charla anterior tras reiniciar)
    for rol, texto in _historial[-_limite_mensajes():]:
        mensajes.append({"role": rol, "content": texto})
        
    mensajes.append({"role": "user", "content": pregunta})

    texto = _pedir_respuesta(
        mensajes,
        getattr(settings, "CONVERSACION_MAX_TOKENS", 300),
        getattr(settings, "CONVERSACION_RAZONAMIENTO", "low"),
    )

    if not texto:
        # Segundo intento con más margen: a veces el modelo se queda sin tokens razonando
        # y devuelve la respuesta en blanco (no es un error de la API).
        print("(La respuesta salió vacía; reintento con más margen...)")
        texto = _pedir_respuesta(
            mensajes,
            max(600, 2 * getattr(settings, "CONVERSACION_MAX_TOKENS", 300)),
            getattr(settings, "CONVERSACION_RAZONAMIENTO", "low"),
        )

    if not texto:
        return "Ahora mismo no consigo pensar con claridad, inténtalo de nuevo en un momento."

    respuesta_limpia = limpiar_para_voz(texto)
    
    # Guardamos en el historial (en memoria y en datos/conversacion.json)
    _historial.append(("user", pregunta))
    _historial.append(("assistant", respuesta_limpia))
    del _historial[:-_limite_mensajes()]
    guardar_historial()
    
    return respuesta_limpia


def redactar_briefing(datos):
    """Datos del día -> resumen hablado, natural y distinto cada día. "" si falla."""
    import json

    instruccion = (
        "\n\nAhora vas a dar el resumen del día. Reglas: 2 o 3 frases como mucho, en "
        "español natural y hablado (nada de listas, Markdown ni símbolos como @), sin "
        "inventar datos que no estén. Háblale de TÚ (\"no tienes nada apuntado para hoy\", "
        "nunca \"no tengo\"). Menciona la hora y el tiempo; si hay agenda o recordatorios, "
        "dilo con su hora; si no hay nada, di que no tienes nada apuntado para hoy (no "
        "hables de mañana, que no tienes datos). Si es de noche, despídete deseando que "
        "descanse. Varía la forma de decirlo cada día."
    )
    mensajes = [
        {"role": "system", "content": _sistema() + instruccion},
        {"role": "user", "content": "Datos reales del día: "
                                    + json.dumps(datos or {}, ensure_ascii=False)
                                    + ". Redáctame el resumen."},
    ]
    try:
        texto = _pedir_respuesta(
            mensajes,
            getattr(settings, "CONVERSACION_MAX_TOKENS", 300),
            getattr(settings, "CONVERSACION_RAZONAMIENTO", "low"),
        )
    except Exception as e:  # noqa: BLE001
        print(f"[briefing] error del modelo: {e}")
        return ""
    return limpiar_para_voz(texto) if texto else ""


if __name__ == "__main__":
    while True:
        p = input("Tú: ")
        if not p:
            break
        print("Jarvis:", responder_pregunta(p))