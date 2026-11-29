"""Recetas de cocina: ingredientes y pasos, para contarlos en voz alta.

Se piden al modelo en formato JSON y se guardan en datos/recetas.json para no repetir la
llamada. Si el modelo falla, se dice lo que se pueda sin inventar.
"""
from __future__ import annotations

import json
import re
import threading

from config import settings

RECETARIO = settings.CARPETA_DATOS / "recetas.json"
_lock = threading.Lock()

_INSTRUCCION = (
    "Eres un cocinero que explica recetas en español, de forma clara y breve. "
    "Devuelve SOLO un JSON con esta forma: "
    '{"nombre": "...", "comensales": 2, "ingredientes": ["..."], "pasos": ["..."], '
    '"consejo": "..."}. '
    "Entre 4 y 8 ingredientes con cantidades, y entre 3 y 6 pasos cortos. "
    "Si el plato no existe o no lo conoces, devuelve {}."
)


def _normalizar(texto):
    from modulos.texto import normalizar
    return normalizar(texto or "").strip()


def _cargar():
    try:
        datos = json.loads(RECETARIO.read_text(encoding="utf-8"))
        return datos if isinstance(datos, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _guardar(datos):
    try:
        RECETARIO.parent.mkdir(parents=True, exist_ok=True)
        RECETARIO.write_text(json.dumps(datos, ensure_ascii=False, indent=2),
                             encoding="utf-8")
    except Exception as e:  # noqa: BLE001
        print(f"[recetas] no pude guardar: {e}")


def _pedir(plato):
    """Pide la receta al modelo y valida lo mínimo."""
    from modulos import cerebro

    respuesta = cerebro._obtener_cliente().chat.completions.create(
        model=settings.GROQ_MODELO_CEREBRO,
        messages=[
            {"role": "system", "content": _INSTRUCCION},
            {"role": "user", "content": plato},
        ],
        temperature=0.3,
        response_format={"type": "json_object"},
    )
    try:
        cerebro._anotar_consumo(respuesta)
    except Exception:  # noqa: BLE001
        pass

    texto = (respuesta.choices[0].message.content or "").strip()
    if texto.startswith("```"):
        texto = re.sub(r"^```[a-z]*\n?|```$", "", texto).strip()
    datos = json.loads(texto)
    if not isinstance(datos, dict) or not datos.get("pasos"):
        return None
    ingredientes = [str(i).strip() for i in datos.get("ingredientes") or [] if str(i).strip()]
    pasos = [str(p).strip() for p in datos.get("pasos") or [] if str(p).strip()]
    if not pasos:
        return None
    nombre = str(datos.get("nombre") or plato).strip()
    if nombre:
        nombre = nombre[0].upper() + nombre[1:]
    return {
        "nombre": nombre,
        "comensales": datos.get("comensales"),
        "ingredientes": ingredientes[:8],
        "pasos": pasos[:6],
        "consejo": str(datos.get("consejo") or "").strip(),
    }


def buscar(plato):
    """Receta de un plato (primero en el recetario, luego al modelo). None si no hay."""
    clave = _normalizar(plato)
    if not clave:
        return None

    with _lock:
        guardadas = _cargar()
    if clave in guardadas:
        return guardadas[clave]

    try:
        receta = _pedir(plato)
    except Exception as e:  # noqa: BLE001
        print(f"[recetas] el modelo no respondió: {e}")
        return None

    if receta:
        with _lock:
            guardadas = _cargar()
            guardadas[clave] = receta
            _guardar(guardadas)
    return receta


def explicar(plato):
    """Frase hablada con ingredientes y pasos."""
    receta = buscar(plato)
    if not receta:
        return (f"No tengo una receta de {plato}. Prueba con un plato más conocido "
                "o dime los ingredientes que tienes.")

    partes = [f"{receta['nombre']}."]
    if receta["ingredientes"]:
        partes.append("Ingredientes: " + "; ".join(receta["ingredientes"]) + ".")
    if receta["pasos"]:
        pasos = " ".join(f"{numero}) {paso}" for numero, paso in
                         enumerate(receta["pasos"], 1))
        partes.append("Pasos: " + pasos)
    if receta.get("consejo"):
        partes.append("Consejo: " + receta["consejo"])
    return " ".join(partes)


def con_lo_que_tengo(ingredientes):
    """Sugiere un plato con esos ingredientes."""
    ingredientes = str(ingredientes or "").strip()
    if not ingredientes:
        return "Dime qué ingredientes tienes."
    return explicar(f"una receta sencilla con {ingredientes}")


def recetario():
    """Lista de recetas guardadas."""
    with _lock:
        claves = sorted(_cargar())
    if not claves:
        return "Todavía no tengo ninguna receta guardada."
    return "Recetas guardadas: " + ", ".join(claves[:12]) + "."


def ejecutar(accion, parametro=""):
    if accion in ("receta", "receta_pasos"):
        return explicar(parametro)
    if accion in ("receta_con", "cocinar_con"):
        return con_lo_que_tengo(parametro)
    if accion in ("recetario", "listar_recetas"):
        return recetario()
    return "No sé qué receta quieres."
