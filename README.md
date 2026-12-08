# JarvisAssistant

Asistente de voz para Windows 11 tipo Jarvis: wake word ("Jarvis"), órdenes al PC, briefing,
música con Spotify, voz con Fish Audio y un orbe de plasma flotante en OpenGL.

Flujo: **Micrófono (SpeechRecognition) → Cerebro (Groq) → Acciones (Python) → Voz (Fish Audio) + Orbe (OpenGL)**.

## Instalación

1. Instala Python 3.13 desde python.org (marca **Add python.exe to PATH**).
2. En la carpeta del proyecto:

   ```
   pip install -r requirements.txt
   ```

3. Crea un `.env` en la raíz con tus claves (las que uses; Spotify y el clima son opcionales):

   | Variable | Dónde conseguirla |
   |---|---|
   | `GROQ_API_KEY` | console.groq.com |
   | `FISHAUDIO_API_KEY` | fish.audio (solo se ve al crearla) |
   | `OPENWEATHER_API_KEY` | openweathermap.org (puede tardar hasta 2 h en activarse) |
   | `SPOTIFY_CLIENT_ID` / `SPOTIFY_CLIENT_SECRET` | developer.spotify.com/dashboard |
   | `SPOTIFY_REDIRECT_URI` | `http://127.0.0.1:8888/callback` (igual que en el panel de Spotify) |

4. Ajustes (ciudad, wake words, tiempos, voz...) en `config/settings.py`.

> **¿Se lo vas a pasar a otra persona?** Tienes la guía completa, con todo lo que hay que
> cambiar (ciudad, cines, MAC, claves, atajos), en
> [`GUIA_INSTALACION.pdf`](GUIA_INSTALACION.pdf).

## Uso

```
python main.py             # "Jarvis, abre la calculadora" / "Jarvis, pon Alfa de mi playlist"
python main.py --palmadas  # dos palmadas = briefing
python main.py --sin-orbe  # sin ventana (para saber si el problema es el orbe o el audio)
```

Puedes decir **"Jarvis"** y hacer una pausa: seguirá escuchando hasta que digas la orden (o
te calles del todo), en vez de contestar "no te he entendido". También aguanta frases largas
de hasta 12 segundos seguidas (`LIMITE_FRASE`).

### Atajos (funcionan en segundo plano)

| Atajo | Qué hace |
|---|---|
| `Ctrl+Shift+J` | mostrar / ocultar el orbe |
| `Ctrl+Shift+S` | callar a Jarvis al momento |
| `Ctrl+Shift+P` | pausa de privacidad: apaga/enciende el micrófono sin cerrar nada |

Solo puede haber **un Jarvis a la vez**: si abres una segunda copia, se cierra sola (dos
instancias se pelearían por el micrófono y ejecutarían cada orden dos veces).

### Interrumpirle hablando

Mientras habla puedes decir **"para"**, **"basta"**, **"silencio"** o **"cállate"** y se calla.
Solo hace caso a frases cortas y a volumen alto (para no cortarse con su propia voz). Si tu
micrófono se oye a sí mismo y se corta solo, pon `INTERRUMPIR_POR_VOZ = False`.

### Recordatorios

> "Jarvis, recuérdame sacar la basura en 10 minutos"
> "Jarvis, recuérdame llamar a mamá a las 18:30"

Entiende "en N minutos/horas", "en media hora", "a las HH:MM" y "mañana a las HH:MM".
Se guardan en `datos/recordatorios.json` y sobreviven a reiniciar el programa.

El orbe aparece como widget transparente, pequeño, en la esquina inferior izquierda (se puede
arrastrar). **ESC cierra la ventana y apaga el asistente**; para ocultarlo sin apagarlo usa
`Ctrl+Shift+J`.

Colores: **azul** = en reposo esperando, **morado** = pensando, **cian** = hablando. El rojo
de "te estoy escuchando" está desactivado porque confundía (parecía que se quedaba pillado);
se puede recuperar con `ORBE_MOSTRAR_ESCUCHA = True`.

Tamaño, esquina y margen se cambian en `config/settings.py` (`ORBE_TAMANO`, `ORBE_ESQUINA`,
`ORBE_MARGEN`, `ORBE_RADIO`). El orbe puede latir con el micrófono (`ORBE_REACCIONA_AUDIO`),
pero viene desactivado: en algunos drivers de Windows abrir un segundo flujo de audio cierra
el programa de golpe.

Para depurar el orbe: `set ORB_GL_DEBUG=1` antes de arrancar muestra información de OpenGL
por consola.

## Modo conversación

Di **"Jarvis, activa el modo charla"** (o "modo conversación") y podrás hablarle sin decir
"Jarvis" en cada frase: contesta preguntas, charla y sigue aceptando órdenes normales.
Para salir, di **"adiós"** o **"salir"**.

En este modo no se descarta nada de lo que oiga: si hay una tele o gente hablando cerca,
también les contestará. Es el precio de no necesitar la palabra clave.

La conversación se guarda en `datos/conversacion.json` (últimos turnos), así que al reiniciar
Jarvis se acuerda de lo que hablabais.

## Pensamiento crítico

Jarvis razona antes de contestar y no te da la razón por defecto:

- Si la premisa es falsa o la petición se contradice, **lo dice y explica por qué**
  ("no, el Sol no gira alrededor de la Tierra; es al revés").
- Distingue lo que sabe de lo que cree, y admite cuando no lo sabe en vez de inventar cifras.
- Si le propones algo peor que otra opción, te lo dice.
- Antes de **cerrar un programa** o **apagar el wifi/bluetooth**, pregunta: "¿seguro?".
  Contestas "sí" (o "vale", "hazlo") para confirmar; cualquier otra cosa lo cancela.
  Se desactiva con `CONFIRMAR_ACCIONES_DELICADAS = False` en `config/settings.py`.

El carácter y las reglas están en `PERSONALIDAD` (`modulos/conversacion.py`): se pueden
retocar sin tocar el resto del programa.

## Voz y oído

**Oído**: la transcripción usa **Groq Whisper** (`whisper-large-v3-turbo`, la misma clave que
el cerebro). Entiende mejor acentos y nombres que Google, y si falla (sin clave, sin red,
límite) cae a Google automáticamente. Se controla con `USAR_GROQ_WHISPER` y
`GROQ_WHISPER_MODELO`.

**Voz**: Fish Audio genera el audio frase a frase (el modelo `s2.1-pro-free` no gasta
créditos). La petición lleva tiempo máximo, así que nunca se queda colgada: si no contesta en
15 s, pasa a la voz de Windows (`VOZ_DE_EMERGENCIA`). Ojo: si Windows no tiene voces SAPI
instaladas, ese respaldo no suena.

## Internet y memoria

**Búsqueda real**: cuando preguntas algo de actualidad (precios, noticias, "quién es…",
estrenos, resultados) o dices "busca"/"averigua", Jarvis consulta internet **antes** de
contestar y responde con esos datos. Todo sin claves de API:

- **Bing RSS** para resultados generales,
- **Google News RSS** para noticias,
- **Wikipedia** para personas, lugares y conceptos.

Se apaga con `USAR_BUSQUEDA_WEB = False`.

**Memoria automática**: apunta lo que cuentas sin que se lo pidas ("me llamo…", "vivo en…",
"mi perro se llama…", "mi cumpleaños es…") en `datos/memoria.json`, y cuando le corriges
("no, la capital es Lisboa") lo guarda en `datos/correcciones.json` para no repetir el error.

**Ventanas**: "maximiza", "minimiza", "restaura", "mueve la ventana a la otra pantalla" y
"cierra la ventana" (esta última pregunta antes). Con `modulos/ventanas.py`, usando la API de
Windows (sin dependencias).

Todo eso se desactiva desde `config/settings.py` (`MEMORIA_AUTOMATICA`, `USAR_BUSQUEDA_WEB`).

## Cine y series

**Carteleras reales de tus cines** (sin clave): **Yelmo La Maquinista** y **Ocine Màgic
Badalona**, con horarios de hoy, mañana o el día que pidas:

- "¿qué ponen hoy en el Yelmo?"
- "a qué hora dan Clayface en el Ocine"
- "cartelera del magic el domingo"

Solo aparecen las sesiones que quedan por empezar, así que nunca te manda a una que ya ha
pasado. Los datos se leen de publicine.net.

**Ficha de cualquier película**: "de qué va Oppenheimer" → sinopsis desde Wikipedia.

**Con una clave gratis de TMDB** (2 minutos) además: cartelera general de España, nota,
reparto, en qué plataformas está y recomendaciones por género.

1. Crea una cuenta en [themoviedb.org](https://www.themoviedb.org/signup).
2. Ajustes → **API** → solicita una clave (uso personal).
3. Copia la **API Key (v3 auth)** al `.env`:
   ```
   TMDB_API_KEY=tu_clave
   ```

Ejemplos: "¿qué hay en cartelera?", "¿dónde puedo ver Dune?", "recomiéndame una película".

## Juegos (Steam y Epic)

Los juegos no salen en el menú Inicio, así que el escáner los saca **del propio lanzador**
(`modulos/launchers.py`):

| Lanzador | De dónde los lee | Cómo los abre |
|---|---|---|
| **Steam** | `libraryfolders.vdf` + `appmanifest_*.acf` de cada biblioteca | `steam://rungameid/<id>` |
| **Epic** | manifiestos `.item` de `%ProgramData%\Epic\...\Manifests` | `com.epicgames.launcher://apps/<AppName>` |
| **Epic sin manifiesto** | carpetas con `.egstore` y un `.exe` con el nombre del juego | ruta del ejecutable |

```
python herramientas/escaner_apps.py      # vuelve a escanear (incluye los juegos)
```

Después: *"Jarvis, abre Fortnite"*, *"abre Rocket League"*, *"abre Terraria"*.

## Resumen del día (briefing)

"Jarvis, buenos días" o "resumen del día" ya no es un texto fijo: recoge **tus** datos
(hora, tiempo, agenda y recordatorios) y **lo redacta el modelo** cada vez con otras palabras:

> *"Son las 23:48 de este domingo 15 de noviembre, con 16 grados y cielo claro. No tienes nada
> pendiente en la agenda ni recordatorios. Buen descanso."*

- Incluye la **agenda de hoy** y los **recordatorios pendientes** (solo si hay).
- Ya no dice la fase lunar ni la hora del amanecer; la calidad del aire solo si es mala.
- Si el modelo falla, usa un texto corto de respaldo (nunca se queda mudo).

## Recarga automática (sin cerrar y abrir)

Si cambias cualquier `.py` o el `.env`, Jarvis **se reinicia solo** en un par de segundos:

```
16:13:36 recarga automática por: texto.py
16:13:37 ===== arranque (pid 14468) =====
```

- Espera a que los archivos dejen de cambiar (**3 s**) para no reiniciar a mitad de guardar.
- Suelta el candado de instancia única antes de lanzar la copia nueva (si no, la nueva se
  cerraba sola y Jarvis se quedaba muerto).
- Si el código nuevo estuviera roto, tras **3 reinicios seguidos** deja de intentarlo.
- Al volver, **lo dice en voz alta**: *"Se ha instalado una actualización. Incluye mejoras en
  la voz y en la escucha."* (los cambios en `tests/` no generan aviso).
- Se apaga con `RECARGA_AUTOMATICA = False` (o desde el panel, en *Avanzado*).

## Si Jarvis deja de responder

Tiene dos redes de seguridad:

1. **La reproducción tiene tope** (90 s por frase): si el audio se queda colgado, reinicia la
   salida en vez de quedarse mudo para siempre.
2. **Vigilante**: si el bucle lleva 8 minutos sin avanzar, reinicia el audio; si llega a 20,
   reinicia el propio Jarvis. Deja un `datos/latido.txt` para que el portero lo sepa.
3. **La escucha también tiene tope** (la frase máxima + 5 s): si el micrófono se queda mudo a
   mitad, se corta, **el orbe vuelve a azul** y se reintenta; tras 4 intentos vacíos reabre el
   micrófono por si el dispositivo se ha quedado tonto.

El portero, además, reinicia a Jarvis si lo ve abierto pero sin latido durante 10 minutos, y
te avisa por Telegram. Para ver cómo está todo:

```
python herramientas/portero.py --estado
```

**Con el nombre delante nunca se calla**: si la frase lleva "Jarvis", contesta siempre (antes
podía confundirte con una conversación ajena y no hacerte caso).

## Encender el PC desde el móvil (Wake-on-LAN) y encender Jarvis por Telegram

**Jarvis apagado, pero el PC encendido**: hay un *portero* (`herramientas/portero.py`) que
arranca con Windows y no gasta casi nada. Si Jarvis no está funcionando, escucha Telegram y
en cuanto le escribes algo lo enciende:

```
tú (móvil): hola
bot:        Encendiendo Jarvis… dame unos segundos.
```

Si Jarvis ya está encendido, el portero no hace nada (no se pelea por el bot). Se instala con
`python herramientas/autoarranque.py --portero` o creando el acceso en la carpeta Inicio.

**PC apagado**: ahí Telegram no puede ayudar (nadie está escuchando). Se usa **Wake-on-LAN**:

1. En el móvil instala una app gratuita tipo **"Wake On Lan"**.
2. Datos que te da `python herramientas/wol.py`:
   - **MAC**: `40-A8-F0-CA-03-83`
   - **IP**: `192.168.1.139` (o difusión `255.255.255.255`), **puerto 9**
3. En Windows, para que el PC acepte el paquete:
   - Administrador de dispositivos → **Adaptadores de red** → tu tarjeta → Propiedades:
     - *Administración de energía*: marca **"Permitir que este dispositivo active el equipo"**.
     - *Opciones avanzadas*: **Wake on Magic Packet** → *Enabled*.
   - En la BIOS/UEFI: **Wake on LAN / Power on by PCI-E** → *Enabled*.
4. El **inicio rápido** ya está desactivado (`HiberbootEnabled=0`), que es lo que suele
   impedir despertar desde apagado.

Desde fuera de casa haría falta abrir el puerto en el router o una VPN; en la red de casa
funciona directo.

## Dictado en el cursor

> "Jarvis, dicta"

Jarvis dice *"Te escucho. Di fin para terminar."* y a partir de ahí **escribe lo que hablas
en la ventana que tengas delante**: WhatsApp, Word, el navegador, donde esté el cursor.

- Respeta **tildes, ñ y signos** (escribe con la API de Windows, carácter a carácter).
- Cada frase se escribe seguida de un espacio.
- Se termina diciendo **"fin"**, "para" o "basta" (esas palabras no se escriben).
- Si no puede escribir en la ventana activa, te avisa y para.

## Control del PC (ver lo abierto, escribir y hacer clic)

Funciona **por voz** y **por Telegram** (`modulos/control.py`):

| Le dices | Qué hace |
|---|---|
| "¿qué aplicaciones tengo abiertas?" | Lista las ventanas abiertas con su programa |
| "escribe hola mundo" | Escribe ese texto en la ventana que tengas delante |
| "pulsa enter" / "pulsa control s" | Pulsa una tecla o combinación |
| "haz clic en 800, 400" | Mueve el ratón y hace clic ahí |
| "clic derecho" / "doble clic en 300,200" | Clic derecho o doble |
| "pon chrome delante" | Trae esa ventana al frente |
| "pulsa guardar" | Pulsa el botón por su nombre (ver sección siguiente) |

Desde el móvil, por Telegram, lo mismo por escrito:

```
¿qué tengo abierto?
escribe: mañana no puedo ir
pulsa enter
clic derecho en 640, 480
```

- Escribe **con tildes y eñes** (usa la API de Windows, no el portapapeles).
- Todo lo que hace queda anotado en `logs/actividad/` (`control: …`).
- Necesita que **el PC no esté bloqueado** (si está en la pantalla de bloqueo, el teclado y
  el ratón no llegan a ninguna ventana).

## Leer la pantalla y pulsar botones

> "Jarvis, dale a play" · "Jarvis, pulsa guardar" · "Jarvis, léeme lo que pone"

Hay dos caminos y Jarvis prueba los dos en ese orden:

1. **Accesibilidad de Windows** (`modulos/accesibilidad.py`, librería `uiautomation`): busca
   el botón **por su nombre**, aunque solo se vea un icono. Funciona en programas normales
   (Chrome, Word, Telegram, el Explorador…) y es exacto e instantáneo.
2. **OCR** (`modulos/pantalla.py`, Tesseract): lee el texto dibujado en la ventana y hace clic
   sobre él. Es lo que sirve en **juegos**, donde no hay botones accesibles.

### Instalación del OCR (una vez)

```
winget install UB-Mannheim.TesseractOCR
pip install -r requirements.txt
python herramientas/instalar_ocr.py
```

El último paso comprueba que todo está y descarga el **idioma español** en `tessdata/`
(no hace falta administrador ni tocar Archivos de programa).

### Cómo se usa

| Le dices | Qué hace |
|---|---|
| "pulsa guardar" / "pulsa aceptar" | Pulsa ese botón por su nombre (iconos incluidos) |
| "¿qué botones hay?" | Lista los botones de la ventana activa |
| "dale a jugar" / "pulsa play" | Busca ese texto en pantalla y hace clic |
| "léeme lo que pone" | Lee el texto de la ventana activa y te lo cuenta |

- Captura **solo la ventana activa** (más rápido y más privado que todo el escritorio).
- Usa `PrintWindow`, que funciona aunque la ventana esté tapada.
- Si la captura sale en negro (pantalla completa exclusiva), te lo dice: ponlo en ventana.
- OCR en ~2,5 s; tolera errores ("P1ay", "Ajuste5") y tildes.
- No entiende botones **sin nombre accesible ni texto** (un icono raro): para eso están las
  coordenadas ("haz clic en 800, 400").

## Correo (resumen de no leídos)

> "Jarvis, ¿tengo correos?" · "Jarvis, algo importante en el correo?" · "Jarvis, busca el correo de la factura"

Lee los **no leídos** por IMAP (sin marcar nada como leído) y te cuenta primero los importantes:
facturas, bancos, pedidos, citas, seguridad… Los remitentes que tú quieras se añaden en
`CORREO_VIP` dentro de `config/settings.py`.

### Configuración (5 minutos, Gmail)

1. Cuenta de Google → **Seguridad** → activa la **verificación en dos pasos** (hace falta).
2. En **Contraseñas de aplicaciones** crea una (nombre: "Jarvis") y copia las 16 letras.
3. En el `.env`:
   ```
   EMAIL_DIRECCION=tucorreo@gmail.com
   EMAIL_APP_PASSWORD=abcd efgh ijkl mnop
   EMAIL_IMAP=imap.gmail.com
   ```
4. Prueba: *"Jarvis, ¿tengo correos?"*.

- Solo **lee**: nunca borra, mueve ni marca como leído.
- El resumen del día incluye *"3 correos sin leer"* (se apaga con `CORREO_BRIEFING = False`).
- Otros proveedores: cambia `EMAIL_IMAP` (p. ej. `imap.outlook.com`).

## Órdenes propias (rutinas)

Puedes enseñarle tus propias frases y que haga varias cosas de golpe:

```
"Jarvis, cuando diga modo trabajo, abre Visual Studio Code, Chrome, Discord
 y DeepSeek Harness y pon la playlist Alfa"
```

A partir de ahí:

```
"Jarvis, modo trabajo"   → abre las cuatro apps y pone la playlist
"Jarvis, modo juego"     → Steam, Discord, Chrome y la playlist Alfa
"Jarvis, buenas noches"  → volumen al 20 y pausa la música
```

- Se guardan en `datos/ordenes.json`.
- Se ejecutan **por voz y por Telegram** (escribe "modo trabajo" al bot).
- Verlas: *"¿qué órdenes tengo?"*. Borrar: *"borra la orden modo trabajo"*.
- Dentro de una rutina **no pregunta** confirmación (así lo pediste): puede cerrar apps
  o cambiar el volumen directamente.
- Si una acción falla, sigue con las demás y te cuenta lo que sí hizo.

## Recetas de cocina

> "Jarvis, ¿cómo se hace la carbonara?" · "Jarvis, ¿qué cocino con huevos y patatas?"

Jarvis pide la receta al modelo en **JSON** (ingredientes con cantidades + pasos cortos +
un consejo) y te la cuenta en voz alta sin listas raras:

> *"Tortilla de patatas. Ingredientes: 2 patatas medianas; 1 cebolla; 4 huevos; aceite de
> oliva; sal. Pasos: 1) Freír las patatas y la cebolla…"*

- Cada receta se **guarda** en `datos/recetas.json`: la segunda vez es instantánea.
- Si el modelo falla, lo dice en vez de inventarse los pasos.
- "¿Qué puedo cocinar con X?" busca un plato con esos ingredientes.

## Series y dónde ver (con TMDB)

Con la clave gratis de TMDB en el `.env` (`TMDB_API_KEY`):

| Le dices | Qué hace |
|---|---|
| "dónde puedo ver Dune" | Busca la **película** y dice en qué plataformas está (España) |
| "en qué plataforma está Severance" | Si no es película, la busca como **serie** |
| "de qué va Severance" | Ficha de serie: año, nota, temporadas, sinopsis |
| "recomiéndame una comedia" | Sugerencias populares |

Sin clave, Jarvis te lo dice y sigue funcionando lo demás (carteleras de tus cines,
fichas por Wikipedia).

## Agenda (con Google Calendar)

**Ya funciona sin configurar nada**: "apunta al dentista el viernes a las 10" y "¿qué tengo
mañana?" se guardan en `datos/agenda.json`. Entiende hoy, mañana, pasado mañana, días de la
semana, "12 de diciembre" y "12/12", con hora o sin ella (sin hora = 9:00).

**Para que además salga en tu Google Calendar** (una vez, 5 minutos):

1. En [console.cloud.google.com](https://console.cloud.google.com) crea un proyecto.
2. **APIs y servicios → Biblioteca** → busca **Google Calendar API** → *Habilitar*.
3. **Pantalla de consentimiento OAuth** → Externo → pon un nombre y tu correo → añádete
   como **usuario de prueba**.
4. **Credenciales → Crear credenciales → ID de cliente OAuth** → tipo **Aplicación de
   escritorio**. Copia el ID y el secreto al `.env`:
   ```
   GOOGLE_CLIENT_ID=...apps.googleusercontent.com
   GOOGLE_CLIENT_SECRET=...
   ```
5. Autoriza una vez (abre el navegador y das permiso):
   ```
   python -m modulos.google_calendar --autorizar
   ```
6. Comprueba con `python -m modulos.google_calendar --estado`.

A partir de ahí, cada evento que apuntes por voz se crea también en Google, y "¿qué tengo
hoy?" lee tus eventos de Google.

> Nota: si dejas la app en modo *Prueba*, Google caduca el permiso a los 7 días. Para que
> dure, publica la app (estado *En producción*); como es de uso personal, basta con aceptar
> el aviso de "app no verificada".

## Panel de ajustes

```
python herramientas/ajustes.py          # o por voz: "Jarvis, abre los ajustes"
```

Una ventana con casillas, números y desplegables para cambiar lo importante sin tocar
código: escucha, voz, conversación, orbe, avisos, atajos y confirmaciones.

- Guarda solo lo que cambias en `config/ajustes_usuario.json`; **`settings.py` no se toca**.
- Se aplica al **reiniciar Jarvis**.
- Botón **Restaurar** para volver a los valores originales.

## Telegram (avisos al móvil y órdenes por escrito)

1. En Telegram, habla con **@BotFather** → `/newbot` → dale un nombre. Te devuelve un token.
2. Añádelo al `.env`:
   ```
   TELEGRAM_TOKEN=123456789:AA...
   ```
3. Escribe **"hola"** al bot que acabas de crear y ejecuta:
   ```
   python -m modulos.telegram --id
   ```
   Copia tu `chat id` al `.env`:
   ```
   TELEGRAM_CHAT_ID=123456789
   ```
4. Reinicia Jarvis. Ya puedes:
   - **recibir** en el móvil los recordatorios y avisos;
   - **conversar**: cualquier mensaje que no sea una orden se contesta como charla (usa el
     mismo historial y la misma memoria que por voz);
   - **mandar notas de voz**: graba un audio en Telegram y lo transcribe; si
     `TELEGRAM_RESPUESTA_VOZ` está activo, **te contesta con otra nota de voz**;
   - **mandarle órdenes escritas** ("abre chrome", "resumen del día") y las ejecuta en el PC;
     las delicadas (cerrar una app, suspender) **se hacen sin preguntar** si vienen del móvil:
     ya lo estás pidiendo tú por escrito;
   - **apagarlo**: "apágate" desde el móvil lo cierra de verdad en el PC;
   - pedir **capturas de pantalla**: escribe "haz una captura" y te llega la imagen al chat
     (también si se lo pides por voz al PC).

Solo atiende al chat configurado: cualquier otro mensaje se ignora. Para probar sin reiniciar
nada: `python -m modulos.telegram --probar`.

**Avisos automáticos** (con Jarvis abierto):

| Cuándo | Mensaje |
|---|---|
| Se enciende el equipo | `🖥️ Equipo encendido a las 08:15.` (solo si el PC acaba de arrancar, no cada vez que reinicias Jarvis) |
| Se abre una aplicación | `🪟 Se ha abierto: WhatsApp` |

Se controlan con `AVISO_ARRANQUE_ACTIVADO` y `AVISOS_APPS_ACTIVADOS`; la comprobación de
ventanas va cada `VIGILANTE_INTERVALO` segundos (3 por defecto).

## Arranque con Windows y acceso directo

```
python herramientas/autoarranque.py                # acceso directo en el escritorio
python herramientas/autoarranque.py --inicio       # además, que arranque con Windows
python herramientas/autoarranque.py --quitar       # quita el del arranque
python herramientas/autoarranque.py --quitar-escritorio
```

Crea un acceso directo con `pythonw.exe` (sin ventana de consola) en el escritorio y/o en la
carpeta de Inicio de Windows.

## Copias de seguridad en el USB

Todos los días a las **12:00** se guarda un ZIP del proyecto en `E:\Copias Jarvis`, aunque
Jarvis esté cerrado (lo lanza el Programador de tareas de Windows).

```
python herramientas/copia_seguridad.py            # hacer una copia ahora
python herramientas/programar_copia.py            # programar la diaria de las 12:00
python herramientas/programar_copia.py --hora 21:30
python herramientas/programar_copia.py --quitar   # desactivarlas
```

- Incluye el código, `config/`, `datos/`, `.env` (con tus claves) y `.cache` (la sesión de
  Spotify), así el restore es completo. Excluye `logs/` y `__pycache__`.
- Guarda las últimas `MANTENER_COPIAS` (14): las más viejas se borran solas.
- Si el USB no está conectado, no hace nada y lo apunta en `logs/copias/`.
- Si el PC estaba apagado a esa hora, la copia se hace al encenderlo.
- Destino y cantidad en `config/settings.py` (`DESTINO_COPIAS`, `MANTENER_COPIAS`).

### Restaurar una copia

```
python herramientas/restaurar_copia.py                  # lista las copias del USB
python herramientas/restaurar_copia.py 2                # restaura la nº 2 en una carpeta nueva
python herramientas/restaurar_copia.py 2 --aqui         # encima del proyecto actual (pide confirmación)
python herramientas/restaurar_copia.py --archivo "E:\Copias Jarvis\JarvisAssistant_....zip"
python herramientas/restaurar_copia.py --carpeta D:\otra  # si el USB tiene otra letra
```

Por defecto **no toca nada**: extrae la copia en una carpeta nueva al lado del proyecto
(`JarvisAssistant_restaurado_AAAA-MM-DD_HHMM`). Luego solo hay que entrar, `pip install -r
requirements.txt` y `python main.py`.

## Subir a GitHub

El `.gitignore` ya está preparado para que **no se suban secretos ni datos personales**:

| Se queda fuera | Por qué |
|---|---|
| `.env` | tus claves (Groq, Fish, Telegram, Google, Spotify…) |
| `.cache/` | el token de Spotify |
| `datos/*` (salvo el README) | memoria, conversaciones, agenda, token de Google, apps |
| `logs/*` (salvo el README) | lo que has dicho y lo que ha contestado |
| `__pycache__/`, `.verify_tmp/`, `*.zip` | restos y copias |

Sí se sube `.env.ejemplo` (solo los nombres de las variables, sin valores).

### Con GitHub Desktop (lo más fácil, sin administrador)

1. Instala [GitHub Desktop](https://desktop.github.com) e inicia sesión.
2. **File → Add local repository** y elige esta carpeta.
3. Arriba pone *Publish repository*: desmarca "Keep this code private" si quieres que sea
   público (yo lo dejaría **privado**, es tu asistente personal).
4. *Publish*.

### Con Git instalado

```
git init
git add .
git status            # comprueba que NO aparece .env
git commit -m "Jarvis Assistant"
git branch -M main
git remote add origin https://github.com/TU_USUARIO/jarvis-assistant.git
git push -u origin main
```

> Si alguna vez subes el `.env` por error: **revoca las claves** (Groq, Fish, Telegram,
> Google, Spotify) y genera otras. Un `.env` en un repo público hay que considerarlo quemado.

## Registros

Todo va a la carpeta `logs/`, separado por tipo y con un archivo por día:

```
logs/
├── actividad/   actividad-AAAA-MM-DD.log    qué va haciendo (micrófono, orbe, lo que oye,
│                                            a quién oye, la acción, lo que contesta, apagado...)
└── fallos/
    ├── excepciones-AAAA-MM-DD.log           errores de Python con su traza
    └── nativos-AAAA-MM-DD.log               volcado de hilos si muere por un driver
```

En `actividad/` queda la conversación completa: `oído:` lo que entiende del micrófono,
`Jarvis dice:` lo que contesta en voz alta y `telegram dice:` lo que envía al móvil.

Si el asistente se cierra solo, mira primero en `logs/fallos/`. Puedes borrar los archivos
viejos sin miedo: se vuelven a crear solos. Detalles en `logs/README.md`.

Pruebas por separado:

```
python example_main.py --widget   # solo el orbe (sin micro)
python -m modulos.cerebro         # escribes la orden a mano
python -m modulos.tts             # prueba la voz
python -m modulos.briefing
python -m modulos.clima
python -m modulos.consumo         # cuánto llevas gastado en Groq
```

Tests automáticos (sin dependencias nuevas, `unittest`):

```
python -m unittest discover -s tests -t .
```

## Cerebro y acciones

`modulos/cerebro.py` llama a Groq (`openai/gpt-oss-20b`) y recibe un JSON con la acción:
abrir/cerrar apps, carpetas, web, búsqueda, Spotify, vídeos de YouTube, volumen,
wifi/bluetooth, briefing, capturas, documentos, memoria personal, recordatorios,
divisas y cripto, previsión del tiempo, bloquear o suspender el PC, control de la ventana
activa, buscar en internet, modo conversación, modo debate, diagnóstico y apagado.

Las apps que se pueden abrir salen de `datos/apps_instaladas.json` (AppIDs escaneados de
Windows). Para regenerarlo: `python herramientas/escaner_apps.py` — borra la base actual
(dejando copia en `datos/apps_instaladas_anterior.json`) y la rellena desde cero, así que
las apps desinstaladas desaparecen.

El chat libre usa `openai/gpt-oss-120b` (`modulos/conversacion.py`). Con **"Jarvis, activa el
debate"** pasa a defender la postura contraria a propósito (y lo mismo para quitarlo).

### Comprobar que todo funciona

```
python herramientas/diagnostico.py      # tabla: claves, micro, altavoces, Groq, voz, APIs, datos, Spotify
python herramientas/prueba_general.py   # 25 comprobaciones reales de todo el sistema
python herramientas/auditoria.py        # coherencia: requirements, ajustes, acciones, docs, restos
```

`prueba_general.py` prueba de verdad cada pieza (cerebro, conversación, búsqueda, divisas,
cripto, previsión, carteleras, voz, agenda, Google, Telegram, ventanas, dictado, memoria,
ajustes, vigilante, portero…). Opciones:

- `--sin-envios` → no manda nada a Telegram ni crea eventos en Google.
- `--rapido` → se salta las pruebas de red más lentas.

También por voz: "Jarvis, haz un diagnóstico" (dice en voz alta qué falla).

## Consumo de Groq

Todo lo que se gasta (órdenes y chat) se apunta en `datos/consumo.json`: total histórico,
desglose por día y última petición. Para verlo: `python -m modulos.consumo`, o pregúntale
en voz alta ("¿cuánto llevas gastado?").

Si quieres un aviso al pasar de cierto gasto diario, pon `LIMITE_TOKENS_DIA` en
`config/settings.py` (0 = sin límite). Avisa una vez al día por consola y en el registro.

## Estructura

```
JarvisAssistant/
├── main.py
├── config/settings.py        # todos los ajustes
├── modulos/
│   ├── stt.py                # escucha, wake word y orbe
│   ├── texto.py              # normalizar texto y detectar "Jarvis"
│   ├── nivel_audio.py        # nivel del micro en tiempo real (para el orbe)
│   ├── cerebro.py            # Groq + ejecución de acciones
│   ├── conversacion.py       # chat con personalidad (historial en disco)
│   ├── recordatorios.py      # "recuérdame..." y avisos
│   ├── telegram.py           # bot: avisos al móvil y órdenes escritas
│   ├── vigilante.py          # avisa al móvil de apps que se abren y del arranque
│   ├── atajos.py             # Ctrl+Shift+J / S / P
│   ├── internet.py           # divisas (Frankfurter) y cripto (CoinGecko)
│   ├── busqueda.py           # busca en internet sin claves (Bing/News/Wikipedia)
│   ├── cine.py               # fichas, cartelera y plataformas (Wikipedia + TMDB)
│   ├── agenda.py             # "apunta..." y "¿qué tengo mañana?"
│   ├── google_calendar.py    # enlace con Google Calendar (OAuth)
│   ├── dictado.py            # escribe lo que hablas en la ventana activa
│   ├── ventanas.py           # maximizar, mover, cerrar la ventana activa
│   ├── tts.py                # voz Fish Audio por frases, interrumpible
│   ├── briefing.py           # resumen del día
│   ├── clima.py              # OpenWeather, calidad del aire, fase lunar
│   ├── spotify_control.py    # canciones y playlists
│   ├── acciones_sistema.py   # apps, carpetas, procesos, capturas
│   ├── red.py                # wifi/bluetooth y volumen
│   ├── archivos.py           # crear carpetas y documentos
│   ├── memoria.py            # datos personales que recuerda
│   ├── consumo.py            # tokens consumidos por día
│   ├── launchers.py          # juegos de Steam y Epic (y cómo lanzarlos)
│   ├── sistema.py            # batería e info del PC
│   ├── diagnostico.py        # registros (logs/)
│   └── detector_palmadas.py  # disparador alternativo
├── herramientas/
│   ├── escaner_apps.py       # regenera la base de apps (incluye juegos)
│   ├── autoarranque.py       # accesos directos / arranque con Windows
│   ├── portero.py            # enciende Jarvis desde Telegram
│   ├── parar_jarvis.py       # cierra copias sueltas de Jarvis
│   ├── wol.py                # datos y prueba de Wake-on-LAN
│   ├── prueba_general.py     # prueba de todo el sistema (25 comprobaciones)
│   ├── auditoria.py          # revisa coherencia (requirements, ajustes, doc, restos)
│   ├── copia_seguridad.py    # copia el proyecto en un ZIP (USB)
│   ├── restaurar_copia.py    # lista y restaura una copia
│   ├── diagnostico.py        # comprueba micro, APIs, voz y datos
│   ├── ajustes.py            # panel de ajustes con ventana
│   └── programar_copia.py    # tarea diaria de las 12:00
├── tests/                    # pruebas con unittest
├── jarvis_orb/               # orbe OpenGL (widget layered transparente)
├── logs/                     # registros: actividad/ y fallos/
├── datos/                    # JSON: apps, consumo, memoria, charla y recordatorios
├── requirements.txt
└── .env                      # tus claves (no se sube a git)
```
