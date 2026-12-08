import json
import os
import time
import webbrowser
from urllib.parse import quote_plus

from dotenv import load_dotenv

from config import settings
from modulos.briefing import dar_briefing
from modulos.tts import decir
from modulos import consumo

load_dotenv()

PLANTILLA_INSTRUCCIONES = """
Eres el cerebro de un asistente de voz en Windows. Recibes una orden hablada (puede incluir
la palabra "Jarvis" al principio o al final: ignórala).
Devuelve SOLO un JSON con la acción, sin texto extra ni marcado de código.

Acciones posibles:
1. Abrir un programa del ordenador: {"accion": "abrir_app", "parametro": "<nombre>"}
2. Cerrar un programa: {"accion": "cerrar_app", "parametro": "<nombre>"}
3. Abrir una carpeta del ordenador: {"accion": "abrir_carpeta", "parametro": "<nombre>"}
   (Carpetas válidas: descargas, documentos, escritorio, imagenes, musica, videos)
4. Abrir una web conocida: {"accion": "abrir_web", "parametro": "https://..."}
5. Buscar algo en Google: {"accion": "buscar_web", "parametro": "términos de búsqueda"}
6. Reproducir una canción en Spotify: {"accion": "reproducir_cancion", "parametro": "canción artista"}
7. Reproducir una playlist en Spotify: {"accion": "reproducir_playlist", "parametro": "nombre de la playlist"}
8. Pausar la música: {"accion": "pausar_musica", "parametro": ""}
9. Reanudar la música: {"accion": "reanudar_musica", "parametro": ""}
10. Siguiente canción: {"accion": "siguiente_cancion", "parametro": ""}
11. Canción anterior: {"accion": "anterior_cancion", "parametro": ""}
12. Briefing: {"accion": "briefing", "parametro": ""}
13. Crear una carpeta: {"accion": "crear_carpeta", "parametro": "nombre"}
14. Crear un documento: {"accion": "crear_documento", "parametro": "nombre", "contenido": "texto", "carpeta": "carpeta"}
15. Wifi/bluetooth: {"accion": "radio", "parametro": "wifi" o "bluetooth", "estado": "encender" o "apagar", "minutos": ""}
16. Volumen: {"accion": "volumen", "parametro": "subir" | "bajar" | "silenciar" | "fijar", "cantidad": "número"}
17. Info del PC: {"accion": "info_pc", "parametro": ""}
18. Créditos de voz: {"accion": "consultar_creditos", "parametro": ""}
19. Conversar: {"accion": "conversar", "parametro": "la pregunta completa"}
20. Ininteligible: {"accion": "desconocido", "parametro": ""}
21. Consumo de tokens: {"accion": "consultar_consumo", "parametro": ""}
22. Apagar asistente: {"accion": "apagar_asistente", "parametro": ""}
23. Hacer una captura de pantalla: {"accion": "hacer_captura", "parametro": ""}
24. Activar el modo conversación continua: {"accion": "activar_modo_charla", "parametro": ""}
25. Crear un recordatorio: {"accion": "recordar", "parametro": "<qué hay que recordar>", "cuando": "<la expresión de tiempo tal cual la dice el usuario>"}
   Ejemplos: "recuérdame sacar la basura en 10 minutos" -> parametro "sacar la basura", cuando "en 10 minutos";
   "recuérdame llamar a mamá a las 18:30" -> parametro "llamar a mamá", cuando "a las 18:30".
   Copia SIEMPRE el tiempo literal del usuario en "cuando" (no calcules horas ni las inventes).
26. Bloquear el equipo: {"accion": "bloquear_pc", "parametro": ""}
27. Suspender el equipo: {"accion": "suspender_pc", "parametro": ""}
28. Poner un vídeo de YouTube: {"accion": "youtube", "parametro": "<búsqueda>"}
29. Cambio de moneda: {"accion": "divisas", "parametro": "<la frase entera del usuario, con la cantidad y las monedas>"}
30. Precio de una criptomoneda: {"accion": "cripto", "parametro": "<bitcoin|ethereum|dogecoin|solana...>"}
31. Previsión del tiempo de varios días: {"accion": "prevision", "parametro": "hoy" | "mañana" | "pasado mañana" | "3 días" | "7 días"}
32. Activar o desactivar el modo debate: {"accion": "debate", "parametro": ""}
33. Comprobar que todo funciona (diagnóstico): {"accion": "diagnostico", "parametro": ""}
34. Controlar la ventana activa: {"accion": "ventana", "parametro": "maximizar" | "minimizar" | "restaurar" | "cerrar" | "otra_pantalla"}
35. Mirar en internet y contestar: {"accion": "investigar", "parametro": "<la pregunta tal cual>"}
   Úsalo cuando diga "busca", "averigua", "míralo en internet", o pregunte por noticias,
   precios, resultados deportivos, estrenos o cualquier cosa que cambie con el tiempo.
36. Ficha de una película ("de qué va X"): {"accion": "pelicula", "parametro": "<título>"}
37. Qué hay en cartelera: {"accion": "cartelera", "parametro": ""}
38. Recomendar una película: {"accion": "recomendar_pelicula", "parametro": "<género o vacío>"}
39. Cartelera de un cine concreto (Yelmo La Maquinista u Ocine Màgic Badalona):
   {"accion": "cartelera_cine", "parametro": "<la frase del usuario tal cual>"}
   Ejemplos: "qué ponen hoy en el yelmo", "a qué hora dan Clayface en el ocine",
   "cartelera del magic el domingo". Para la cartelera general (sin cine concreto) usa 37.
40. Abrir el panel de ajustes: {"accion": "abrir_ajustes", "parametro": ""}
41. Mirar la agenda: {"accion": "agenda", "parametro": "hoy" | "mañana" | "el viernes" | ""}
42. Apuntar algo en la agenda: {"accion": "anotar_evento", "parametro": "<qué es>", "cuando": "<cuándo, tal cual lo dice el usuario>"}
    Ejemplos: "apunta al dentista el viernes a las 10" -> parametro "dentista", cuando "el viernes a las 10";
    "apunta reunión mañana a las 17:30" -> parametro "reunión", cuando "mañana a las 17:30".
    No confundir con "recordar" (25): eso es un aviso puntual, no algo de la agenda.
43. Dictar (escribir lo que voy diciendo en la ventana activa): {"accion": "dictar", "parametro": ""}
    Úsalo si dice "dicta", "modo dictado", "escribe lo que digo". Se termina diciendo "fin".
44. Ver qué aplicaciones hay abiertas: {"accion": "listar_ventanas", "parametro": ""}
    Ejemplos: "qué tengo abierto", "qué aplicaciones tengo abiertas", "qué ventanas hay".
45. Escribir un texto en el ordenador: {"accion": "escribir", "parametro": "<texto exacto>"}
    Ejemplos: "escribe hola mundo", "escribe en el ordenador: mañana hay reunión".
    Es distinto de "dictar" (43): aquí escribes tú el texto que hay que poner, no el usuario.
46. Pulsar una tecla: {"accion": "pulsar", "parametro": "enter" | "tab" | "esc" | "ctrl+s" | "alt+f4"}
    Ejemplos: "pulsa enter", "pulsa control s", "pulsa tabulador tres veces" -> parametro "tab".
47. Hacer clic con el ratón: {"accion": "clic", "parametro": "<x>,<y>" | "derecho" | "doble"}
    Ejemplos: "haz clic en 800, 400", "clic derecho", "doble clic en 500,300".
48. Traer una ventana al frente: {"accion": "enfocar_ventana", "parametro": "<parte del nombre>"}
    Ejemplos: "pon chrome delante", "trae el bloc de notas al frente".
49. Leer la pantalla y pulsar un botón de texto: {"accion": "pulsar_texto", "parametro": "<texto del botón>"}
    Ejemplos: "dale a play", "pulsa jugar", "pincha en ajustes", "dale a continuar".
    Usa el texto tal cual lo pondría el botón (play, jugar, ajustes, opciones, continuar).
    Sirve para juegos y programas que no dejan controlar sus botones por nombre.
50. Leer lo que pone en la pantalla: {"accion": "leer_pantalla", "parametro": ""}
    Ejemplos: "léeme lo que pone", "qué pone en pantalla".
51. Pulsar un botón por su nombre (aunque solo se vea un icono): {"accion": "pulsar_boton", "parametro": "<nombre del botón>"}
    Ejemplos: "pulsa guardar", "pulsa aceptar", "pulsa el botón de ajustes", "pulsa play".
    Prueba primero la accesibilidad de Windows (programas normales) y, si no lo encuentra,
    lo busca leyendo la pantalla (juegos).
52. Ver qué botones hay en la ventana: {"accion": "listar_botones", "parametro": ""}
    Ejemplos: "¿qué botones hay?", "qué puedo pulsar aquí".
53. Ficha de una serie ("de qué va X" si es una serie): {"accion": "serie", "parametro": "<título>"}
    Ejemplos: "de qué va The Bear", "cómo es la serie Severance".
54. Dónde ver una película o serie: {"accion": "donde_ver", "parametro": "<título>"}
    Ejemplos: "dónde puedo ver Dune", "en qué plataforma está Severance".
55. Receta de cocina con ingredientes y pasos: {"accion": "receta", "parametro": "<plato>"}
    Ejemplos: "cómo se hace la carbonara", "receta de tarta de queso".
56. Receta con lo que tengo en casa: {"accion": "receta_con", "parametro": "<ingredientes>"}
    Ejemplos: "qué puedo cocinar con huevos y patatas", "cocina algo con arroz y pollo".
57. Enseñarle una orden propia: {"accion": "crear_orden", "parametro": "<la frase completa tal cual>"}
    Ejemplos: "cuando diga modo trabajo, abre Chrome y Discord";
    "cuando diga modo cine abre netflix y baja el volumen".
    Copia la frase entera del usuario en parametro: Jarvis la interpreta y la guarda.
58. Ver las órdenes propias: {"accion": "listar_ordenes", "parametro": ""}
    Ejemplos: "qué órdenes tengo", "mis rutinas".
59. Borrar una orden propia: {"accion": "borrar_orden", "parametro": "<nombre>"}
    Ejemplos: "borra la orden modo trabajo".
60. Resumen del correo sin leer: {"accion": "correos", "parametro": ""}
    Ejemplos: "¿tengo correos?", "léeme los correos", "algo importante en el correo".
61. Buscar un correo: {"accion": "buscar_correo", "parametro": "<asunto o remitente>"}
    Ejemplos: "busca el correo de la factura", "correos de Ana".
- Si el usuario dice una frase que claramente NO es para ti (ej. "cariño, ¿dónde están las llaves?", "voy a poner la mesa"), devuelve {"accion": "ignorar", "parametro": ""}.
- NUNCA devuelvas "ignorar" si la frase contiene "Jarvis" o una variante de su nombre: si te ha llamado, es para ti.
- Ante la duda entre "ignorar" y "conversar", elige SIEMPRE "conversar": es peor quedarse callado que contestar de más.
- Si es una orden o una pregunta directa (ej. "abre chrome", "qué hora es", "pon música"), usa la acción correspondiente.

Reglas CRÍTICAS (no las ignores):
- Si el usuario dice "abre" seguido de una carpeta (descargas, documentos, etc.), usa SIEMPRE la acción "abrir_carpeta". NUNCA uses "abrir_web" para carpetas.
- Si el usuario dice "abre" seguido de un programa (Chrome, Spotify, Word, etc.), usa SIEMPRE la acción "abrir_app".
- SOLO usa "abrir_web" si el usuario pide explícitamente abrir una página web (ej. "abre la página de YouTube", "abre la web de Netflix"). Si dice simplemente "abre Netflix" o "abre YouTube", usa "abrir_app" porque son aplicaciones instaladas.
- SOLO usa "buscar_web" si el usuario dice explícitamente "busca en Google" o "busca en internet".
- Si dice "pon el vídeo de X", "pon X en YouTube" o "busca X en YouTube", usa "youtube" (NO uses Spotify). "pon música", "pon una canción" o "pon la playlist" van a Spotify.
- Si el usuario dice "dame el clima", "qué tiempo hace", "dame el briefing", "buenos días" o "resumen del día", usa SIEMPRE la acción "briefing". NUNCA uses "conversar" para estos casos.
- Guardar dato personal: {"accion": "guardar_dato", "parametro": "clave", "valor": "dato"}
- Olvidar dato personal: {"accion": "olvidar_dato", "parametro": "clave"}
- Si el usuario pide abrir Chrome, el parámetro debe ser "google chrome".
"""
INSTRUCCIONES = PLANTILLA_INSTRUCCIONES
# AÑADE ESTA LÍNEA PARA VER QUÉ ESTÁ LEYENDO
# print("DEBUG INSTRUCCIONES:", INSTRUCCIONES[:200]) 
DESCONOCIDO = {"accion": "desconocido", "parametro": ""}

from groq import Groq

_cliente = None

def _obtener_cliente():
    global _cliente
    if _cliente is None:
        clave = os.getenv("GROQ_API_KEY")
        if not clave:
            raise RuntimeError("Falta GROQ_API_KEY en el archivo .env")
        _cliente = Groq(api_key=clave)
    return _cliente


def _anotar_consumo(respuesta):
    """Suma los tokens gastados al archivo de consumo (sin romper la orden si falla)."""
    try:
        consumo.registrar(respuesta, "cerebro")
    except Exception as e:  # noqa: BLE001
        print(f"No he podido anotar el consumo ({e}).")


def _normalizar_accion(texto):
    """Convierte la respuesta del modelo en un dict de acción válido; lanza ValueError si no lo es."""
    accion = json.loads(texto)
    if not isinstance(accion, dict):
        raise ValueError(f"Respuesta con formato raro: {texto}")

    tipo = accion.get("accion", accion.get("acción"))
    if not isinstance(tipo, str) or not tipo.strip():
        raise ValueError(f"Respuesta sin acción válida: {texto}")

    accion.pop("acción", None)
    accion["accion"] = tipo.strip().lower()
    accion["parametro"] = str(accion.get("parametro") or "").strip()
    # Los campos extra deben ser texto simple, no listas ni diccionarios.
    for campo in ("contenido", "carpeta", "valor", "estado", "minutos", "cantidad"):
        if campo in accion and not isinstance(accion[campo], (str, int, float)):
            accion[campo] = str(accion[campo])
    return accion


# Se añade solo cuando el asistente está en modo conversación continua. No cambia las
# instrucciones normales: desactiva únicamente la regla de "ignorar charla ajena", que en
# ese modo hacía que Jarvis no contestara a lo que le dices.
INSTRUCCIONES_MODO_CHARLA = """
Ahora mismo estás en MODO CONVERSACIÓN continua: el usuario te habla sin decir "Jarvis"
y espera respuesta siempre, como en una charla normal.
En este modo NUNCA devuelvas {"accion": "ignorar"}: si es una orden, usa su acción de la
lista; si es una pregunta, una opinión, un comentario o simple charla, usa
{"accion": "conversar", "parametro": "<la frase completa del usuario>"}.
"""


def interpretar_orden(texto_orden, modo_charla=False):
    mensajes = [{"role": "system", "content": INSTRUCCIONES}]
    if modo_charla:
        mensajes.append({"role": "system", "content": INSTRUCCIONES_MODO_CHARLA})
    mensajes.append({"role": "user", "content": texto_orden})

    intentos = max(1, int(getattr(settings, "GROQ_INTENTOS", 2)))
    for intento in range(intentos):
        try:
            respuesta = _obtener_cliente().chat.completions.create(
                model=settings.GROQ_MODELO_CEREBRO,
                messages=mensajes,
                temperature=0,
                response_format={"type": "json_object"} # Para que devuelva el JSON que necesitas
            )
            
            texto = respuesta.choices[0].message.content.strip()
            # Registrar el consumo de tokens
            _anotar_consumo(respuesta)
            if texto.startswith("```"):
                texto = texto.strip("`").replace("json", "", 1).strip()

            return _normalizar_accion(texto)

        except Exception as e:
            print(f"Intento {intento + 1} falló: {e}")
            if intento < intentos - 1:
                # Espera corta: el asistente está en silencio mientras tanto.
                time.sleep(float(getattr(settings, "GROQ_ESPERA_REINTENTO", 1.0)))

    return dict(DESCONOCIDO)

# Cuando se escribe desde Telegram, la respuesta se captura en vez de decirse en alto.
_responder = None


def responder(texto):
    if _responder is not None:
        _responder(texto)
        return
    if settings.RESPONDER_POR_VOZ:
        decir(texto)
    else:
        print(f"[Jarvis] {texto}")


# ------------------------------------------------------------------ acciones delicadas
# Antes de cerrar un programa o apagar la radio, Jarvis pregunta. Se guarda la acción
# pendiente para ejecutarla si el usuario dice que sí.
_pendiente = None

DELICADAS = {"cerrar_app", "suspender_pc"}


def _rango_prevision(parametro):
    """'mañana' -> (1, 1) [empezar mañana, 1 día]; '7 días' -> (0, 7)."""
    texto = str(parametro or "").lower()
    if "7" in texto or "semana" in texto:
        return 0, 7
    if "pasado" in texto:
        return 2, 1
    if "manana" in texto or "mañana" in texto:
        return 1, 1
    if "hoy" in texto:
        return 0, 1
    return 0, 3


def _es_delicada(tipo, accion):
    """True si la acción merece una confirmación antes de hacerla."""
    if not getattr(settings, "CONFIRMAR_ACCIONES_DELICADAS", True):
        return False
    if tipo in DELICADAS:
        return True
    if tipo == "ventana" and "cerrar" in str(accion.get("parametro", "")).lower():
        return True
    if tipo == "radio":
        return str(accion.get("estado", "")).lower().startswith("apag")
    return False


def _frase_confirmacion(tipo, parametro, accion):
    if tipo == "cerrar_app":
        return (f"¿Seguro que cierro {parametro}? "
                f"Si tienes algo sin guardar, se pierde.")
    if tipo == "ventana":
        return "¿Seguro que cierro la ventana activa? Si tienes algo sin guardar, se pierde."
    if tipo == "radio":
        nombre = parametro.lower() or "la radio"
        if nombre == "wifi":
            return ("¿Seguro que apago el wifi? Si lo apago, dejo de oírte "
                    "hasta que lo vuelvas a encender.")
        return f"¿Seguro que apago el {nombre}?"
    return f"¿Seguro que hago eso con {parametro}?"


def confirmar_pendiente():
    """Ejecuta la acción que estaba esperando un 'sí'. Devuelve su resultado o None."""
    global _pendiente
    accion, _pendiente = _pendiente, None
    if not accion:
        return None
    return ejecutar_accion(accion, confirmado=True)


def cancelar_pendiente():
    global _pendiente
    _pendiente = None


def ejecutar_accion(accion, confirmado=False):
    if not isinstance(accion, dict):
        print(f"Acción inválida: {accion!r}")
        return None

    tipo = accion.get("accion")
    parametro = str(accion.get("parametro") or "").strip()

    # Pensamiento crítico: las cosas delicadas se preguntan antes de hacerlas.
    if not confirmado and _es_delicada(tipo, accion):
        global _pendiente
        _pendiente = dict(accion)
        responder(_frase_confirmacion(tipo, parametro, accion))
        return "confirmar"

    try:
        if tipo == "abrir_app":
            from modulos import acciones_sistema
            responder(acciones_sistema.abrir_app(parametro))

        elif tipo == "cerrar_app":
            from modulos import acciones_sistema
            responder(acciones_sistema.cerrar_app(parametro))

        elif tipo == "abrir_web":
            if not parametro.startswith(("https://", "http://")):
                responder("Esa dirección no me parece válida.")
                return
            webbrowser.open(parametro)
            responder("Abriendo la página.")

        elif tipo == "buscar_web":
            webbrowser.open(f"https://www.google.com/search?q={quote_plus(parametro)}")
            responder(f"Buscando {parametro}.")

        elif tipo in ("reproducir_cancion", "reproducir_playlist"):
            from modulos import spotify_control
            funcion = (spotify_control.reproducir_cancion if tipo == "reproducir_cancion"
                       else spotify_control.reproducir_playlist)
            _, mensaje = funcion(parametro)
            responder(mensaje)
            
        elif tipo == "pausar_musica":
            from modulos import spotify_control
            ok, mensaje = spotify_control.pausar()
            responder(mensaje)

        elif tipo == "reanudar_musica":
            from modulos import spotify_control
            ok, mensaje = spotify_control.reanudar()
            responder(mensaje)

        elif tipo == "siguiente_cancion":
            from modulos import spotify_control
            ok, mensaje = spotify_control.siguiente()
            responder(mensaje)

        elif tipo == "anterior_cancion":
            from modulos import spotify_control
            ok, mensaje = spotify_control.anterior()
            responder(mensaje)

        elif tipo == "briefing":
            dar_briefing()

        elif tipo == "conversar":
            from modulos import conversacion
            decir(conversacion.responder_pregunta(parametro))
            return "conversar"

        elif tipo == "investigar":
            from modulos import conversacion
            decir(conversacion.responder_pregunta(parametro, forzar_web=True))
            return "conversar"

        elif tipo == "crear_carpeta":
            from modulos import archivos
            responder(archivos.crear_carpeta(parametro))

        elif tipo == "crear_documento":
            from modulos import archivos
            responder(archivos.crear_documento(
                parametro, accion.get("contenido", ""), accion.get("carpeta", "")
            ))

        elif tipo == "info_pc":
            from modulos.sistema import descripcion_pc
            responder(f"Tienes {descripcion_pc()}.")

        elif tipo == "radio":
            from modulos import red
            nombre = parametro.lower()
            encender = str(accion.get("estado", "")).lower().startswith("enc")

            if encender:
                ok, error = red.cambiar_radio(nombre, True)
                responder(f"{nombre} encendido." if ok else error)
            else:
                minutos = 0
                if nombre == "wifi":
                    try:
                        valor = accion.get("minutos")
                        minutos = settings.WIFI_REENCENDER_MIN if valor in (None, "") else int(valor)
                    except (TypeError, ValueError):
                        minutos = settings.WIFI_REENCENDER_MIN

                    if minutos:
                        responder(f"Apago el wifi. Lo vuelvo a encender en {minutos} minutos.")
                    else:
                        responder("Apago el wifi. Ojo, no podré oírte hasta que lo enciendas tú.")
                else:
                    responder(f"Apagando el {nombre}.")

                ok, error = red.cambiar_radio(nombre, False)
                if not ok:
                    responder(error)
                elif minutos:
                    red.programar_encendido(nombre, minutos)

        elif tipo == "volumen":
            from modulos import red
            orden = parametro.lower()
            try:
                cantidad = int(accion.get("cantidad"))
            except (TypeError, ValueError):
                cantidad = None

            if orden == "subir":
                red.volumen_subir(cantidad or settings.VOLUMEN_PASO)
                print("Volumen: subiendo.")
            elif orden == "bajar":
                red.volumen_bajar(cantidad or settings.VOLUMEN_PASO)
                print("Volumen: bajando.")
            elif orden == "silenciar":
                red.volumen_silenciar()
                print("Volumen: silencio activado o desactivado.")
            elif orden == "fijar" and cantidad is not None:
                red.volumen_fijar(cantidad)
                print(f"Volumen: al {cantidad} por ciento.")
            else:
                responder("No he entendido qué hacer con el volumen.")

        elif tipo == "consultar_consumo":
            responder(consumo.resumen())

        elif tipo == "consultar_creditos":
            from modulos import tts
            responder(tts.consultar_creditos())

        elif tipo == "bloquear_pc":
            from modulos import acciones_sistema
            responder(acciones_sistema.bloquear_pc())

        elif tipo == "suspender_pc":
            from modulos import acciones_sistema
            responder(acciones_sistema.suspender_pc())

        elif tipo == "youtube":
            from modulos import acciones_sistema
            responder(acciones_sistema.abrir_youtube(parametro))

        elif tipo == "divisas":
            from modulos import internet
            responder(internet.convertir_divisa(parametro))

        elif tipo == "cripto":
            from modulos import internet
            responder(internet.precio_cripto(parametro))

        elif tipo == "prevision":
            from modulos import clima
            desde, dias = _rango_prevision(parametro)
            responder(clima.describir_prevision(dias, desde))

        elif tipo == "debate":
            from modulos import conversacion
            if conversacion.alternar_debate():
                responder("Modo debate activado: te llevaré la contraria con argumentos. "
                          "Dime 'Jarvis, quita el debate' para salir.")
            else:
                responder("Modo debate desactivado.")

        elif tipo == "pelicula":
            from modulos import cine
            responder(cine.ficha(parametro))

        elif tipo == "cartelera":
            from modulos import cine
            responder(cine.cartelera())

        elif tipo == "cartelera_cine":
            from modulos import cine
            responder(cine.cartelera_cine(parametro))

        elif tipo == "recomendar_pelicula":
            from modulos import cine
            responder(cine.recomendar(parametro))

        elif tipo == "dictar":
            from modulos import dictado
            dictado.dictar()
            return "dictar"

        elif tipo == "agenda":
            from modulos import agenda
            responder(agenda.que_tengo(parametro))

        elif tipo == "anotar_evento":
            from modulos import agenda
            responder(agenda.anotar(parametro, accion.get("cuando", "")))

        elif tipo == "abrir_ajustes":
            import subprocess
            import sys
            from pathlib import Path

            herramienta = Path(__file__).resolve().parent.parent / "herramientas" / "ajustes.py"
            try:
                subprocess.Popen([sys.executable, str(herramienta)])
                responder("Abriendo los ajustes.")
            except Exception as e:  # noqa: BLE001
                print(f"No pude abrir los ajustes: {e}")
                responder("No he podido abrir el panel de ajustes.")

        elif tipo == "ventana":
            from modulos import ventanas
            responder(ventanas.ejecutar(parametro))

        elif tipo in ("listar_ventanas", "escribir", "pulsar", "clic", "enfocar_ventana"):
            from modulos import control
            responder(control.ejecutar(tipo, parametro))

        elif tipo in ("pulsar_texto", "leer_pantalla"):
            from modulos import pantalla
            responder(pantalla.ejecutar(tipo, parametro))

        elif tipo in ("pulsar_boton", "listar_botones"):
            from modulos import accesibilidad, pantalla

            if tipo == "listar_botones":
                respuesta = accesibilidad.listar()
                responder(respuesta or pantalla.leer_en_voz())
            else:
                # 1) accesibilidad (botones con nombre, aunque sean iconos)
                respuesta = accesibilidad.pulsar(parametro)
                # 2) si no está ahí (juegos), leer la pantalla y pulsar el texto
                responder(respuesta or pantalla.pulsar(parametro))

        elif tipo == "serie":
            from modulos import cine
            responder(cine.ficha_serie(parametro))

        elif tipo == "donde_ver":
            from modulos import cine
            responder(cine.donde_puedo_ver(parametro))

        elif tipo in ("receta", "receta_con", "recetario"):
            from modulos import recetas
            responder(recetas.ejecutar(tipo, parametro))

        elif tipo in ("crear_orden", "listar_ordenes", "borrar_orden", "usar_orden"):
            from modulos import ordenes
            responder(ordenes.ejecutar_accion(tipo, parametro))

        elif tipo in ("correos", "buscar_correo"):
            from modulos import correo
            responder(correo.ejecutar(tipo, parametro))

        elif tipo == "diagnostico":
            try:
                import importlib
                herramientas = importlib.import_module("herramientas.diagnostico")
                responder(herramientas.resumen_corto())
            except Exception as e:  # noqa: BLE001
                print(f"No pude hacer el diagnóstico: {e}")
                responder("No he podido hacer el diagnóstico.")

        elif tipo == "apagar_asistente":
            try:
                from modulos import red
                red.restaurar_pendientes()
            except Exception:
                pass
            responder("Hasta luego. Me apago.")
            return "salir"

        elif tipo == "guardar_dato":
            from modulos import memoria
            responder(memoria.guardar_dato(parametro, accion.get("valor", "")))

        elif tipo == "olvidar_dato":
            from modulos import memoria
            responder(memoria.olvidar_dato(parametro))

        elif tipo == "abrir_carpeta":
            from modulos import acciones_sistema
            responder(acciones_sistema.abrir_carpeta(parametro))

        elif tipo == "hacer_captura":
            from modulos import acciones_sistema
            responder(acciones_sistema.hacer_captura())

        elif tipo == "recordar":
            from modulos import recordatorios
            responder(recordatorios.crear(parametro, str(accion.get("cuando") or "")))

        elif tipo == "activar_modo_charla":
            responder("Modo conversación activado. Te escucharé sin que digas mi nombre. Di 'adiós' para salir.")
            return "modo_charla"

        elif tipo == "ignorar":
            # No hace nada, no responde, para no interrumpir conversaciones ajenas
            return "ignorar"
        
        else:
            responder("No te he entendido.")

    except Exception as e:
        print(f"Error ejecutando la acción {accion}: {e}")
        responder("Algo ha fallado al ejecutar esa orden.")

    return None

if __name__ == "__main__":
    orden = input("¿Qué quieres hacer? ")
    resultado = interpretar_orden(orden)
    print(resultado)
    ejecutar_accion(resultado)