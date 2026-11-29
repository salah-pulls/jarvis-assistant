# Datos del asistente

Aquí viven los archivos que Jarvis lee y escribe. Puedes editarlos a mano con cuidado
(JSON válido) o borrarlos: se vuelven a crear cuando hacen falta.

| Archivo | Qué guarda |
|---|---|
| `apps_instaladas.json` | Apps de Windows escaneadas (`Nombre` → `app_id`). También los juegos de Steam/Epic (con `tipo` y `lanzador`). |
| `apps_instaladas_anterior.json` | Copia de la base anterior, que se hace al volver a escanear. |
| `consumo.json` | Peticiones y tokens gastados en Groq: total histórico y desglose por día. |
| `memoria.json` | Datos personales que le has pedido recordar ("recuerda que mi perro se llama Toby"). Se crea al guardar el primero. |
| `correcciones.json` | Correcciones que le has hecho ("no, es al revés") para no repetir el error. |
| `conversacion.json` | Últimos turnos de la charla, para que se acuerde al reiniciar. |
| `agenda.json` | Eventos apuntados por voz (si Google Calendar está enlazado, también van allí). |
| `google_token.json` | Permiso de Google Calendar (secreto: no lo compartas). |
| `latido.txt` | Marca de "sigo vivo" que escribe Jarvis; la usa el portero. |
| `cerrado.txt` | Marca del último cierre limpio (para no resucitarlo cuando se lo pides). |
| `actualizacion.json` | Qué cambió en la última recarga automática, para decirlo al arrancar. |
| `recetas.json` | Recetas ya consultadas, para no volver a pedirlas al modelo. |
| `ordenes.json` | Órdenes propias ("modo trabajo", "buenas noches") y sus acciones. |
| `_audio/` | Audios temporales, solo si el sistema no deja usar la carpeta temporal. |
| `recordatorios.json` | Recordatorios pendientes (qué y cuándo). |

## Escanear apps

```
python herramientas/escaner_apps.py
```

Al ejecutarlo **borra la base actual** (dejando copia en `apps_instaladas_anterior.json`) y
la rellena desde cero con lo que haya instalado ahora: las apps desinstaladas desaparecen.
Si el escaneo falla, restaura la copia automáticamente.

## Consumo

Mira cuánto llevas gastado en cualquier momento:

```
python -m modulos.consumo
```

O díselo a Jarvis ("¿cuánto llevas gastado?") y te lo cuenta en voz alta: peticiones y
tokens de hoy, total desde el principio y cuándo fue la última.

`consumo.json` tiene esta forma:

```json
{
  "total": {"peticiones": 42, "entrada": 12000, "salida": 900},
  "dias": {
    "2026-11-03": {"peticiones": 5, "entrada": 1500, "salida": 120}
  },
  "ultima": "2026-11-03 14:55:12",
  "ultimo_origen": "cerebro"
}
```

Se cuenta todo lo que gasta Groq: tanto las órdenes (cerebro) como el chat (conversación).
Las rutas están centralizadas en `config/settings.py` (`CARPETA_DATOS`, `ARCHIVO_APPS`,
`ARCHIVO_CONSUMO`, `ARCHIVO_MEMORIA`).
