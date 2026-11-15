"""Utilidades de texto para reconocer órdenes (sin audio ni dependencias pesadas).

Se separaron de stt.py para poder probarlas sin abrir el micrófono.
"""
from __future__ import annotations

import difflib
import re
import unicodedata


def normalizar(texto):
    """Minúsculas y sin acentos: 'JÁRVIS' y 'jarvis' quedan igual."""
    descompuesto = unicodedata.normalize("NFKD", (texto or "").lower())
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


def palabras(texto):
    """Lista de palabras en minúsculas y sin acentos."""
    return re.findall(r"[a-z0-9]+", normalizar(texto))


def contiene_wake_word(texto, wakes, parecido=0.75):
    """True si alguna palabra se parece (o es igual) a una de las palabras clave."""
    objetivos = [normalizar(w).strip() for w in wakes if w and str(w).strip()]
    if not objetivos:
        return False
    for palabra in palabras(texto):
        for objetivo in objetivos:
            if palabra == objetivo:
                return True
            if difflib.SequenceMatcher(None, palabra, objetivo).ratio() >= parecido:
                return True
    return False


def es_orden_de_parar(texto, frases):
    """True si la frase es exactamente una de las palabras de "cállate" (corta y limpia)."""
    limpio = " ".join(palabras(texto))
    if not limpio or len(limpio.split()) > 4:
        return False
    return limpio in {" ".join(palabras(f)) for f in frases if f}


# Respuestas que valen como "sí" cuando Jarvis pide confirmación.
AFIRMACIONES = ("si", "claro", "vale", "adelante", "hazlo", "confirma", "confirmo",
                "perfecto", "de acuerdo", "ok", "okey", "venga", "correcto")


def es_afirmacion(texto):
    """True si la frase es un sí corto ('sí', 'sí hazlo', 'vale, adelante')."""
    trozos = palabras(texto)
    if not trozos:
        return False
    limpio = " ".join(trozos)
    if limpio in AFIRMACIONES:
        return True
    # Frases de hasta tres palabras que empiecen por un "sí" ("si hazlo ya").
    return len(trozos) <= 3 and trozos[0] in AFIRMACIONES


def es_solo_wake_word(texto, wakes, relleno=()):
    """True si lo dicho no aporta nada más que el nombre ("Jarvis", "oye Jarvis").

    Sirve para saber que el usuario ha llamado al asistente pero todavía no ha dicho
    la orden, y seguir escuchando en vez de responder "no te he entendido".
    """
    relleno_normalizado = {normalizar(p) for p in relleno if p}
    trozos = palabras(texto)
    if not trozos:
        return False
    for palabra in trozos:
        if palabra in relleno_normalizado:
            continue
        if contiene_wake_word(palabra, wakes):
            continue
        return False
    return True
