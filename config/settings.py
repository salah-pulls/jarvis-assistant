from pathlib import Path

"""Configuración centralizada. Cambia aquí los valores, no en cada módulo."""

# --- Ubicación del clima ---
CIUDAD = "Badalona"

# --- Wake word (varias transcripciones posibles que hace Google) ---
# Da igual mayúsculas o acentos: stt.py lo normaliza antes de comparar.
WAKE_WORDS = ["jarvis", "harvey", "harris", "hervis", "yervis", "jardín", "Yaris", "Harry", "Harbysp", "Harvish"]

# --- Reconocimiento de voz ---
# Segundos de silencio para dar por terminada la frase.
# 5.0 grababa de más: casi siempre esperaba el LIMITE_FRASE entero. Con 2.0 responde
# mucho antes; si te corta a mitad de frase, súbelo a 2.5.
PAUSA_FIN_FRASE = 2.0
LIMITE_FRASE = 12  # máximo de una frase seguida (antes 6: cortaba órdenes largas)

# Si solo oyes "Jarvis" y te callas, sigue escuchando la orden en vez de pedir que repitas.
# Cada intento extra espera a que hables (hasta ~10 s); 2 = unos 20 s de margen.
CONTINUAR_TRAS_WAKE_WORD = 2

# Volumen mínimo para que el orbe se ponga ROJO (no afecta a si te oye: el reconocimiento
# es mucho más permisivo). El umbral real es el MAYOR de este valor y 3 veces lo que la
# librería calibra al arrancar.
# Si el orbe se pone rojo solo, con el ruido de fondo: SÚBELO (400, 600...).
UMBRAL_ENERGIA = 180

# --- Transcripción (Groq Whisper, gratis con la clave del cerebro) ---
# Entiende mejor los acentos y los nombres que Google. Si falla, se usa Google de reserva.
USAR_GROQ_WHISPER = True
GROQ_WHISPER_MODELO = "whisper-large-v3-turbo"

# --- Cerebro (Groq) ---
GROQ_MODELO_CEREBRO = "openai/gpt-oss-20b"    # órdenes: rápido y barato
GROQ_MODELO_CHARLA = "openai/gpt-oss-120b"    # conversación: mejor redacción
GROQ_INTENTOS = 2                             # reintentos si la API falla
GROQ_ESPERA_REINTENTO = 1.0                   # segundos entre reintentos

# --- Conversación (Jarvis responde como una IA) ---
MAX_TURNOS_MEMORIA = 6        # intercambios que recuerda (y guarda en disco)

# El modelo de conversación es de "razonamiento": piensa antes de contestar y esos tokens
# cuentan dentro de max_tokens. Con 100 salían respuestas vacías (fallback "no consigo
# pensar con claridad"). Con "low" piensa poco y contesta siempre, que es lo que queremos
# en voz alta.
CONVERSACION_MAX_TOKENS = 300
CONVERSACION_RAZONAMIENTO = "low"   # "low" | "medium" | "high" (None = no enviarlo)

# Busca en internet antes de contestar cuando la pregunta es de actualidad (precios,
# noticias, "quién es...", estrenos...). Sin claves: Bing RSS, Google News y Wikipedia.
USAR_BUSQUEDA_WEB = True

# Apunta datos personales que cuentes en la conversación ("me llamo...", "mi perro se
# llama...") y las correcciones, sin que tengas que decir "recuerda que...".
MEMORIA_AUTOMATICA = True

# --- Voz (Fish Audio) ---
FISH_VOICE_ID = "9ae133b0ad8944f588938d6a8f225192"
FISH_MODELO = "s2.1-pro-free"
RESPONDER_POR_VOZ = True  # confirmaciones habladas ("Abriendo calculadora...")
# Si Fish falla (sin créditos, sin red), habla con la voz de Windows para no quedarse mudo.
VOZ_DE_EMERGENCIA = True

# --- Interrumpir a Jarvis mientras habla ---
# Con el micrófono oye "para", "basta"... y se calla al momento.
INTERRUMPIR_POR_VOZ = True
PALABRAS_INTERRUMPIR = ("para", "para ya", "basta", "ya basta", "silencio", "callate",
                        "cállate", "quieto", "stop", "silencio ya")
UMBRAL_INTERRUPCION = 1200  # volumen mínimo para hacer caso (evita cortarse con su propia voz)

# --- Volumen del sistema ---
# Cuánto sube o baja cuando dices "sube el volumen" sin decir un número (porcentaje).
VOLUMEN_PASO = 10

# --- Atajos globales (funcionan con el asistente en segundo plano) ---
ATAJOS_ACTIVADOS = True
ATAJO_ORBE = "ctrl+shift+j"    # mostrar / ocultar el orbe
ATAJO_CALLAR = "ctrl+shift+s"  # callar a Jarvis
ATAJO_PAUSA = "ctrl+shift+p"   # pausa de privacidad: apaga el micrófono

# --- Orbe flotante ---
ORBE_ACTIVADO = True           # False = arrancar sin ventana (también: python main.py --sin-orbe)
ORBE_TAMANO = 360              # lado de la ventana en píxeles (el orbe ocupa ~1/3)
ORBE_ESQUINA = "bottom-left"   # "bottom-left" | "bottom-right" | "top-left" | "top-right"
ORBE_MARGEN = 24               # separación a los bordes de la pantalla
ORBE_RADIO = 0.30              # radio del orbe (0.30 = 30 % de la mitad de la ventana)
ORBE_FPS = 45
# El orbe late con el micrófono. Necesita abrir un segundo flujo de audio, y en algunos
# drivers de Windows eso cierra el programa de golpe: déjalo en False si se te cierra solo.
ORBE_REACCIONA_AUDIO = False

# Poner el orbe ROJO en cuanto detecta tu voz (en vivo, mientras hablas).
# El orbe pasa a morado (pensando) y cian (hablando) después.
ORBE_MOSTRAR_ESCUCHA = True

# Recarga automática: si cambias un .py o el .env, Jarvis se reinicia solo (sin cerrarlo).
# Si el código nuevo estuviera roto, tras 3 reinicios seguidos deja de intentarlo.
RECARGA_AUTOMATICA = True
RECARGA_ESPERA = 3.0  # segundos sin cambios antes de reiniciar
# Al reiniciarse por una actualización, decir en voz alta qué se ha instalado.
AVISO_ACTUALIZACION = True
# Al encenderse (o reiniciarse), contar el día sin que se lo pidas.
BRIEFING_AL_ARRANCAR = True

# --- Recordatorios ---
RECORDATORIOS_ACTIVADOS = True
RECORDATORIO_POR_DEFECTO_MIN = 5   # si no se entiende la hora, avisa dentro de estos minutos

# --- Correo (IMAP) ---
# Necesita EMAIL_DIRECCION y EMAIL_APP_PASSWORD en el .env (contraseña de aplicación,
# no la normal). Sin ellos, la función simplemente no está disponible.
CORREO_ACTIVADO = True
CORREO_IMAP = "imap.gmail.com"      # si usas otro proveedor, cámbialo en el .env
CORREO_CARPETA = "INBOX"
CORREO_MAXIMO = 6                   # cuántos correos cuenta como mucho
CORREO_BRIEFING = True              # incluir "tienes N correos sin leer" en el resumen del día
# Remitentes o asuntos que consideras importantes (se buscan en minúsculas).
CORREO_VIP = ()
CORREO_ASUNTOS_IMPORTANTES = (
    "factura", "recibo", "banco", "pedido", "envío", "envio", "urgente",
    "cita", "reserva", "seguridad", "contraseña", "password", "pago",
)

# --- Telegram (avisos al móvil y órdenes por escrito) ---
# Necesita TELEGRAM_TOKEN y TELEGRAM_CHAT_ID en el .env.
TELEGRAM_ACTIVADO = True

# Avisos automáticos al móvil:
AVISO_ARRANQUE_ACTIVADO = True   # "Equipo encendido a las HH:MM" al arrancar el PC
AVISOS_APPS_ACTIVADOS = True     # "Se ha abierto: Chrome" cada vez que aparece una ventana
VIGILANTE_INTERVALO = 3.0        # segundos entre comprobaciones de ventanas

# Conversación por Telegram: si le mandas una nota de voz, contesta con otra nota de voz.
TELEGRAM_RESPUESTA_VOZ = True

# --- Detector de palmadas (python main.py --palmadas) ---
UMBRAL_PALMADAS = 2500
TIEMPO_MAXIMO_ENTRE_PALMADAS = 1.0
MAX_CHUNKS_SONIDO_CORTO = 3

# --- Crear documentos en la carpeta jarvis ---
CARPETA_BASE = Path.home() / "Documents" / "Jarvis"

# --- Datos del programa (JSON) ---
# Todo lo que el asistente guarda en disco vive aquí, no suelto en la raíz del proyecto.
CARPETA_DATOS = Path(__file__).resolve().parent.parent / "datos"
ARCHIVO_APPS = CARPETA_DATOS / "apps_instaladas.json"      # apps escaneadas de Windows
ARCHIVO_CONSUMO = CARPETA_DATOS / "consumo.json"           # tokens gastados por día
ARCHIVO_MEMORIA = CARPETA_DATOS / "memoria.json"           # datos personales que recuerda
ARCHIVO_CONVERSACION = CARPETA_DATOS / "conversacion.json" # historial de charla
ARCHIVO_RECORDATORIOS = CARPETA_DATOS / "recordatorios.json"  # recordatorios pendientes

WIFI_REENCENDER_MIN = 10  # minutos hasta que Jarvis vuelve a encender el wifi solo (0 = no lo hace)

# Aviso cuando el día lleve gastados más tokens de los aquí indicados (0 = sin límite).
LIMITE_TOKENS_DIA = 0

# --- Pensamiento crítico ---
# Pide confirmación antes de cerrar un programa o apagar el wifi/bluetooth.
# Contesta "sí"/"vale"/"hazlo" para confirmar; cualquier otra cosa lo cancela.
CONFIRMAR_ACCIONES_DELICADAS = True

# --- Copia de seguridad automática (la programa herramientas/programar_copia.py) ---
DESTINO_COPIAS = Path("E:/Copias Jarvis")  # carpeta en el USB; cámbiala si la unidad es otra
MANTENER_COPIAS = 14                        # cuántas copias guardar (las más antiguas se borran)


# --- Ajustes cambiados desde el panel (python herramientas/ajustes.py) ---
# Este archivo no se toca: el panel guarda en config/ajustes_usuario.json y esos valores
# mandan sobre los de arriba. Aquí queda una copia de los originales para poder restaurar.
VALORES_POR_DEFECTO = {clave: valor for clave, valor in globals().items()
                       if clave.isupper() and not isinstance(valor, Path)}


def _aplicar_ajustes_usuario():
    """Aplica los ajustes que haya guardados desde el panel."""
    import json

    ruta = Path(__file__).with_name("ajustes_usuario.json")
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001  (sin archivo, o roto: se usan los valores por defecto)
        return
    if not isinstance(datos, dict):
        return
    for clave, valor in datos.items():
        if not isinstance(clave, str) or not clave.isupper():
            continue
        if clave not in VALORES_POR_DEFECTO:
            continue  # no se permite tocar cualquier cosa
        original = VALORES_POR_DEFECTO[clave]
        try:
            if isinstance(original, bool):
                valor = bool(valor)
            elif isinstance(original, int):
                valor = int(valor)
            elif isinstance(original, float):
                valor = float(valor)
        except Exception:  # noqa: BLE001
            continue
        globals()[clave] = valor


_aplicar_ajustes_usuario()
