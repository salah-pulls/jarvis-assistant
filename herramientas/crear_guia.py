"""Genera la guía de instalación de JarvisAssistant para otro PC (DOCX).

Herramienta de documentación: necesita python-docx y el intérprete del entorno de trabajo,
no las dependencias del asistente.

    pip install python-docx
    python herramientas/crear_guia.py
"""
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor

AZUL = RGBColor(0x1F, 0x3B, 0x73)


def titulo(documento, texto, nivel):
    encabezado = documento.add_heading(texto, level=nivel)
    for run in encabezado.runs:
        run.font.color.rgb = AZUL
    return encabezado


def tabla(documento, cabeceras, filas):
    tabla_ = documento.add_table(rows=1, cols=len(cabeceras))
    tabla_.style = "Light Grid Accent 1"
    for indice, texto in enumerate(cabeceras):
        celda = tabla_.rows[0].cells[indice]
        celda.text = texto
        for parrafo in celda.paragraphs:
            for run in parrafo.runs:
                run.bold = True
    for fila in filas:
        celdas = tabla_.add_row().cells
        for indice, texto in enumerate(fila):
            celdas[indice].text = str(texto)
    documento.add_paragraph()


def codigo(documento, texto):
    parrafo = documento.add_paragraph()
    run = parrafo.add_run(texto)
    run.font.name = "Consolas"
    run.font.size = Pt(9)
    parrafo.paragraph_format.left_indent = Pt(18)


def main():
    documento = Document()

    estilo = documento.styles["Normal"]
    estilo.font.name = "Calibri"
    estilo.font.size = Pt(10.5)

    portada = documento.add_paragraph()
    portada.alignment = WD_ALIGN_PARAGRAPH.CENTER
    ejecucion = portada.add_run("JarvisAssistant")
    ejecucion.bold = True
    ejecucion.font.size = Pt(30)
    ejecucion.font.color.rgb = AZUL

    subtitulo = documento.add_paragraph()
    subtitulo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    texto_sub = subtitulo.add_run("Guía para instalarlo en otro PC")
    texto_sub.font.size = Pt(16)
    texto_sub.font.color.rgb = RGBColor(0x44, 0x44, 0x44)

    nota = documento.add_paragraph()
    nota.alignment = WD_ALIGN_PARAGRAPH.CENTER
    nota.add_run("Asistente de voz para Windows 11 · noviembre de 2026").italic = True

    documento.add_paragraph()

    # ---------------------------------------------------------------- 1
    titulo(documento, "1. Qué es", 1)
    documento.add_paragraph(
        "JarvisAssistant es un asistente de voz en español para Windows 11. Le dices "
        "«Jarvis» y te entiende: abre programas, pone música, apunta cosas en la agenda, "
        "consulta el tiempo, busca en internet, controla el ordenador, lee la pantalla y "
        "contesta hablando, con una bola de plasma flotante en la esquina."
    )
    documento.add_paragraph(
        "El reconocimiento y la voz usan servicios en la nube con claves propias (casi todas "
        "gratuitas), así que cada persona que lo instale necesita las suyas."
    )

    # ---------------------------------------------------------------- 2
    titulo(documento, "2. Qué NO viene en la descarga", 1)
    tabla(documento, ["No viene", "Por qué"], [
        [".env", "Contiene las claves privadas de cada usuario."],
        ["datos/ (salvo el README)", "Memoria, conversaciones, agenda, recordatorios y el "
                                     "token de Google."],
        ["logs/ (salvo el README)", "Registros de lo que se ha dicho y contestado."],
        [".cache", "Token de la sesión de Spotify."],
        ["tessdata/", "Datos de idioma del OCR: los descarga el instalador."],
    ])

    # ---------------------------------------------------------------- 3
    titulo(documento, "3. Requisitos", 1)
    for linea in [
        "Windows 10 u 11 (probado en Windows 11).",
        "Python 3.13 (64 bits), marcando «Add python.exe to PATH».",
        "Conexión a internet.",
        "Micrófono y altavoces o auriculares.",
        "Opcional: Tesseract para leer la pantalla (se explica abajo).",
    ]:
        documento.add_paragraph(linea, style="List Bullet")

    # ---------------------------------------------------------------- 4
    titulo(documento, "4. Instalación paso a paso", 1)

    titulo(documento, "4.1. Descargar el código", 2)
    documento.add_paragraph(
        "Si el repositorio es privado, hay que pedir acceso al dueño y aceptar la invitación "
        "de GitHub. Después, en GitHub Desktop: «Clone repository»."
    )

    titulo(documento, "4.2. Instalar las dependencias", 2)
    codigo(documento, "pip install -r requirements.txt")

    titulo(documento, "4.3. Crear el archivo .env", 2)
    documento.add_paragraph(
        "Copia .env.ejemplo como .env y rellena al menos GROQ_API_KEY."
    )
    codigo(documento, "copy .env.ejemplo .env")

    titulo(documento, "4.4. Primera prueba", 2)
    codigo(documento, "python herramientas/diagnostico.py")
    documento.add_paragraph("Y arrancarlo:")
    codigo(documento, "python main.py")

    # ---------------------------------------------------------------- 5
    titulo(documento, "5. Las claves: cuáles y dónde se consiguen", 1)
    tabla(documento, ["Variable", "¿Obligatoria?", "Dónde se saca"], [
        ["GROQ_API_KEY", "Sí", "console.groq.com → API Keys (gratis)"],
        ["FISHAUDIO_API_KEY", "Recomendada", "fish.audio → API Keys. Sin ella usa la voz de "
                                             "Windows (si hay voces instaladas)"],
        ["OPENWEATHER_API_KEY", "No", "openweathermap.org (puede tardar 2 h)"],
        ["TELEGRAM_TOKEN", "No", "Telegram → @BotFather → /newbot"],
        ["TELEGRAM_CHAT_ID", "No", "python -m modulos.telegram --id"],
        ["EMAIL_DIRECCION / EMAIL_APP_PASSWORD", "No",
         "Cuenta de Google → Seguridad → verificación en dos pasos → contraseñas de "
         "aplicaciones (16 letras)"],
        ["GOOGLE_CLIENT_ID / SECRET", "No", "Google Cloud → Calendar API → OAuth escritorio"],
        ["SPOTIFY_CLIENT_ID / SECRET", "No", "developer.spotify.com/dashboard"],
        ["TMDB_API_KEY", "No", "themoviedb.org → Ajustes → API"],
    ])
    documento.add_paragraph(
        "Nunca compartas tu .env. Si se filtra, hay que revocar esas claves y crear otras."
    )

    # ---------------------------------------------------------------- 6
    titulo(documento, "6. Qué hay que cambiar en el código", 1)
    tabla(documento, ["Archivo", "Qué cambiar", "Ejemplo"], [
        ["config/settings.py", "CIUDAD", "CIUDAD = \"Madrid\""],
        ["config/settings.py", "Atajos, si chocan con otros programas",
         "ATAJO_ORBE = \"ctrl+shift+j\""],
        ["config/settings.py", "DESTINO_COPIAS (USB)", "Path(\"E:/Copias Jarvis\")"],
        ["config/settings.py", "Tamaño y esquina del orbe",
         "ORBE_TAMANO = 360 · \"bottom-left\""],
        ["modulos/cine.py", "Sus cines", "_CINES = {\"yelmo\": (...)}"],
        ["herramientas/wol.py", "MAC de su PC", "MAC = \"AA-BB-CC-DD-EE-FF\""],
    ])
    documento.add_paragraph(
        "También se cambian sin tocar código desde el panel: python herramientas/ajustes.py"
    )

    # ---------------------------------------------------------------- 7
    titulo(documento, "7. Leer la pantalla y pulsar botones", 1)
    documento.add_paragraph(
        "Sirve para decir «Jarvis, pulsa guardar» o «Jarvis, dale a play». Se usan dos "
        "caminos, en este orden:"
    )
    for linea in [
        "Accesibilidad de Windows: busca el botón por su nombre (aunque solo se vea un "
        "icono). Exacto e instantáneo en programas normales.",
        "OCR (leer el texto de la pantalla): para juegos y programas sin botones accesibles.",
    ]:
        documento.add_paragraph(linea, style="List Bullet")
    documento.add_paragraph("Para el OCR hacen falta estas órdenes (una vez):")
    codigo(documento, "winget install UB-Mannheim.TesseractOCR\n"
                      "pip install -r requirements.txt\n"
                      "python herramientas/instalar_ocr.py")
    documento.add_paragraph(
        "El último paso descarga el idioma español en la carpeta tessdata/ (sin permisos de "
        "administrador)."
    )
    for linea in [
        "Lee solo la ventana activa: más rápido y más privado.",
        "OCR: 2-3 segundos por lectura; la accesibilidad es instantánea.",
        "Si la captura sale en negro (pantalla completa exclusiva), avisa: pon el juego en "
        "ventana o sin bordes.",
        "Botones sin nombre ni texto: se usan coordenadas («haz clic en 800, 400»).",
    ]:
        documento.add_paragraph(linea, style="List Bullet")

    # ---------------------------------------------------------------- 8
    titulo(documento, "8. Controlar el ordenador", 1)
    tabla(documento, ["Le dices", "Qué hace"], [
        ["¿qué aplicaciones tengo abiertas?", "Lista las ventanas y sus programas"],
        ["escribe hola mundo", "Escribe en la ventana activa (con tildes)"],
        ["pulsa enter / pulsa control s", "Pulsa una tecla o combinación"],
        ["haz clic en 800, 400", "Mueve el ratón y hace clic ahí"],
        ["pulsa guardar", "Pulsa un botón por su nombre (iconos incluidos)"],
        ["¿qué botones hay?", "Lista los botones de la ventana activa"],
        ["pon chrome delante", "Trae esa ventana al frente"],
    ])
    documento.add_paragraph(
        "Todo funciona también por Telegram, escribiendo la orden al bot."
    )

    # ---------------------------------------------------------------- 9
    titulo(documento, "9. Se actualiza solo", 1)
    documento.add_paragraph(
        "Si se cambia cualquier archivo .py o el .env, Jarvis se reinicia solo en un par de "
        "segundos y lo dice en voz alta: «Se ha instalado una actualización. Incluye mejoras "
        "en…». Si el código nuevo estuviera roto, tras 3 intentos deja de reiniciar."
    )
    documento.add_paragraph(
        "Al encenderse cuenta el día (hora, tiempo, agenda y recordatorios). Se puede apagar "
        "con BRIEFING_AL_ARRANCAR = False, RECARGA_AUTOMATICA = False y "
        "AVISO_ACTUALIZACION = False."
    )

    # ---------------------------------------------------------------- 10
    titulo(documento, "10. Telegram (opcional)", 1)
    for paso in [
        "Habla con @BotFather y crea un bot con /newbot.",
        "Copia el token en TELEGRAM_TOKEN (.env).",
        "Escribe «hola» al bot y ejecuta: python -m modulos.telegram --id",
        "Copia el número en TELEGRAM_CHAT_ID.",
        "Reinicia Jarvis.",
    ]:
        documento.add_paragraph(paso, style="List Number")

    # ---------------------------------------------------------------- 11
    titulo(documento, "11. Uso diario", 1)
    for ejemplo in [
        "«Jarvis, abre Chrome»",
        "«Jarvis, ¿qué tengo mañana?»",
        "«Jarvis, apunta al dentista el viernes a las 10»",
        "«Jarvis, resumen del día»",
        "«Jarvis, dale a play»",
        "«Jarvis, ¿cómo se hace la carbonara?»",
        "«Jarvis, dónde puedo ver Dune»",
        "«Jarvis, modo trabajo»",
        "«Jarvis, ¿tengo correos?»",
        "«Jarvis, apágate»",
    ]:
        documento.add_paragraph(ejemplo, style="List Bullet")
    documento.add_paragraph(
        "Y puedes enseñarle tus propias rutinas: «Jarvis, cuando diga modo trabajo, abre "
        "Chrome, Discord y pon la playlist Alfa». Luego basta con decir «modo trabajo»."
    )
    tabla(documento, ["Atajo", "Qué hace"], [
        ["Ctrl + Shift + J", "Mostrar u ocultar el orbe"],
        ["Ctrl + Shift + S", "Callarlo al instante"],
        ["Ctrl + Shift + P", "Apagar o encender el micrófono"],
    ])

    # ---------------------------------------------------------------- 12
    titulo(documento, "12. Si algo no funciona", 1)
    tabla(documento, ["Problema", "Qué mirar"], [
        ["No habla", "¿FISHAUDIO_API_KEY puesta? Sin ella usa la voz de Windows."],
        ["No me oye", "Sube el micrófono y baja UMBRAL_ENERGIA (por ejemplo a 100)."],
        ["Dice «no te he entendido»", "Habla más claro o añade «Jarvis» al principio."],
        ["No abre un programa", "python herramientas/escaner_apps.py"],
        ["No lee la pantalla", "python herramientas/instalar_ocr.py"],
        ["No pulsa un botón", "Prueba «léeme lo que pone» para ver si el OCR lee esa zona."],
        ["Se cierra solo", "Mira logs/fallos/; desactiva ORBE_REACCIONA_AUDIO."],
    ])

    # ---------------------------------------------------------------- 13
    titulo(documento, "13. Comandos útiles", 1)
    tabla(documento, ["Comando", "Para qué"], [
        ["python main.py", "Arrancar el asistente"],
        ["python main.py --sin-orbe", "Arrancar sin la bola flotante"],
        ["python herramientas/diagnostico.py", "Comprobar claves, micro, voz y APIs"],
        ["python herramientas/prueba_general.py", "Probar todo el sistema"],
        ["python herramientas/instalar_ocr.py", "Preparar la lectura de pantalla"],
        ["python herramientas/ajustes.py", "Panel de ajustes"],
        ["python herramientas/escaner_apps.py", "Volver a escanear apps y juegos"],
        ["python herramientas/parar_jarvis.py", "Cerrar copias sueltas"],
    ])

    # ---------------------------------------------------------------- 14
    titulo(documento, "14. Privacidad", 1)
    documento.add_paragraph(
        "La memoria, las conversaciones, la agenda y los registros se quedan en el PC "
        "(datos/ y logs/) y no se comparten. El .env contiene las claves: no se envía."
    )
    documento.add_paragraph(
        "La voz se manda a Groq para transcribirla y los textos a Fish Audio para "
        "convertirlos en voz. La lectura de pantalla es local (Tesseract), no sale del PC."
    )

    pie = documento.add_paragraph()
    pie.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pie.add_run("JarvisAssistant · guía de instalación").italic = True

    documento.save("GUIA_INSTALACION.docx")
    print("GUIA_INSTALACION.docx creado")


if __name__ == "__main__":
    main()
