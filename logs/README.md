# Registros de Jarvis

Todo lo que escribe el asistente va aquí, separado por tipo. Un archivo por día.

```
logs/
├── actividad/   actividad-AAAA-MM-DD.log    qué va haciendo (micrófono, orbe, lo que oye,
│                                            a quién oye, la acción, lo que contesta, apagado...)
├── fallos/
│   ├── excepciones-AAAA-MM-DD.log           errores de Python con su traza completa
│   └── nativos-AAAA-MM-DD.log               volcado de hilos si el proceso muere por un
│                                            fallo de un driver (audio, OpenGL...)
└── copias/       copias-AAAA-MM-DD.log       resultado de las copias de seguridad
```

En `actividad/` queda la conversación completa: `oído:` lo que entiende, `Jarvis dice:` lo
que contesta en voz alta, `telegram dice:` lo que manda al móvil, y avisos de `vigilancia:`
y `portero:`.

- Puedes borrar los archivos viejos sin miedo: se vuelven a crear solos.
- Si el asistente se cierra solo, mira primero `fallos/`.
- Si el archivo del día pasa de 1 MB, se vacía al arrancar de nuevo.
- Se activa desde `main.py` (`modulos/diagnostico.py`); si `python main.py` no se puede
  escribir aquí, el asistente funciona igual, solo que sin registros.
