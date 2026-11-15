"""Búsqueda en internet sin claves de API.

Fuentes:
  - Bing RSS  -> resultados generales (título, resumen y enlace)
  - Google News RSS -> noticias recientes
  - Wikipedia -> resumen de personas, lugares y conceptos

Se usa desde el chat: "busca ..." / "averigua ..." o cuando la pregunta es de
actualidad (precios, noticias, "quién es", versiones nuevas...).
"""
from __future__ import annotations

import html
import re
from urllib.parse import quote

import requests

_CABECERAS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"),
    "Accept-Language": "es-ES,es;q=0.9,en;q=0.6",
}
_TIMEOUT = 10


def _limpiar(texto):
    """Quita etiquetas HTML y espacios sobrantes."""
    texto = re.sub(r"<[^>]+>", "", texto or "")
    return re.sub(r"\s+", " ", html.unescape(texto)).strip()


# ------------------------------------------------------------------ fuentes
def buscar_bing(texto, limite=4):
    """Resultados generales con el RSS de Bing (sin clave)."""
    try:
        respuesta = requests.get("https://www.bing.com/search",
                                 params={"q": texto, "format": "rss"},
                                 headers=_CABECERAS, timeout=_TIMEOUT)
        xml = respuesta.text
    except Exception as e:  # noqa: BLE001
        print(f"[buscador] Bing no respondió: {e}")
        return []

    resultados = []
    for bloque in re.findall(r"<item>(.*?)</item>", xml, re.S)[:limite]:
        titulo = re.search(r"<title>(.*?)</title>", bloque, re.S)
        enlace = re.search(r"<link>(.*?)</link>", bloque, re.S)
        descripcion = re.search(r"<description>(.*?)</description>", bloque, re.S)
        if not titulo:
            continue
        resultados.append({
            "titulo": _limpiar(titulo.group(1)),
            "resumen": _limpiar(descripcion.group(1)) if descripcion else "",
            "url": _limpiar(enlace.group(1)) if enlace else "",
            "fuente": "Bing",
        })
    return [r for r in resultados if r["titulo"]]


def buscar_noticias(texto, limite=4):
    """Titulares recientes con Google News (RSS, sin clave)."""
    try:
        respuesta = requests.get("https://news.google.com/rss/search",
                                 params={"q": texto, "hl": "es", "gl": "ES", "ceid": "ES:es"},
                                 headers=_CABECERAS, timeout=_TIMEOUT)
        xml = respuesta.text
    except Exception as e:  # noqa: BLE001
        print(f"[buscador] Google News no respondió: {e}")
        return []

    resultados = []
    for bloque in re.findall(r"<item>(.*?)</item>", xml, re.S)[:limite]:
        titulo = re.search(r"<title>(.*?)</title>", bloque, re.S)
        enlace = re.search(r"<link>(.*?)</link>", bloque, re.S)
        fuente = re.search(r"<source[^>]*>(.*?)</source>", bloque, re.S)
        if not titulo:
            continue
        resultados.append({
            "titulo": _limpiar(titulo.group(1)),
            "resumen": "",
            "url": _limpiar(enlace.group(1)) if enlace else "",
            "fuente": _limpiar(fuente.group(1)) if fuente else "Google News",
        })
    return [r for r in resultados if r["titulo"]]


def buscar_wikipedia(texto, limite=1):
    """Resumen de Wikipedia del primer artículo que coincida."""
    try:
        busqueda = requests.get(
            "https://es.wikipedia.org/w/api.php",
            params={"action": "query", "list": "search", "srsearch": texto,
                    "format": "json", "srlimit": limite, "utf8": 1},
            headers=_CABECERAS, timeout=_TIMEOUT,
        ).json()
        titulos = [x["title"] for x in busqueda.get("query", {}).get("search", [])]
    except Exception as e:  # noqa: BLE001
        print(f"[buscador] Wikipedia no respondió: {e}")
        return []

    resultados = []
    for titulo in titulos[:limite]:
        try:
            datos = requests.get(
                f"https://es.wikipedia.org/api/rest_v1/page/summary/{quote(titulo)}",
                headers=_CABECERAS, timeout=_TIMEOUT,
            ).json()
        except Exception:  # noqa: BLE001
            continue
        extracto = (datos.get("extract") or "").strip()
        if extracto:
            resultados.append({
                "titulo": datos.get("title") or titulo,
                "resumen": extracto[:600],
                "url": (datos.get("content_urls", {}).get("desktop", {}) or {}).get("page", ""),
                "fuente": "Wikipedia",
            })
    return resultados


# ------------------------------------------------------------------ combinada
_PALABRAS_NOTICIA = ("noticia", "noticias", "última hora", "ultima hora", "actualidad",
                     "ayer", "hoy", "esta semana", "este mes", "novedades")
_PALABRAS_ENTIDAD = ("quién es", "quien es", "quién fue", "quien fue", "quién era",
                     "qué es", "que es", "qué significa", "que significa")
_PREFIJOS = ("quién es ", "quien es ", "quién fue ", "quien fue ", "quién era ",
             "qué es ", "que es ", "qué significa ", "que significa ")


def _sin_prefijo(texto):
    """'quién es Pedro Sánchez' -> 'Pedro Sánchez' (mejora la búsqueda)."""
    limpio = texto.strip()
    bajo = limpio.lower()
    for prefijo in _PREFIJOS:
        if bajo.startswith(prefijo):
            return limpio[len(prefijo):].strip()
    return limpio


def es_pregunta_de_actualidad(texto):
    """True si la pregunta pide datos que cambian (precios, noticias, versiones...)."""
    limpio = (texto or "").lower()
    claves = _PALABRAS_NOTICIA + (
        "precio", "cuánto cuesta", "cuanto cuesta", "cotización", "cotizacion",
        "quién es", "quien es", "quién fue", "quien fue", "quién ganó", "quien gano",
        "resultado de", "cuándo sale", "cuando sale", "estreno",
        "última versión", "ultima version", "ha muerto", "murió", "falleció",
        "busca ", "buscar ", "averigua", "investiga", "en internet", "en google",
    )
    return any(clave in limpio for clave in claves)


def buscar(texto, limite=4):
    """Resultados combinados según el tipo de pregunta."""
    limpio = (texto or "").strip()
    if not limpio:
        return []

    bajo = limpio.lower()
    consulta = _sin_prefijo(limpio)

    if any(p in bajo for p in _PALABRAS_ENTIDAD):
        # Personas y conceptos: primero Wikipedia, que acierta mucho más que un buscador.
        resultados = buscar_wikipedia(consulta, 1)
        if not resultados:
            resultados = buscar_bing(consulta, limite)
    elif any(p in bajo for p in _PALABRAS_NOTICIA):
        resultados = buscar_noticias(limpio, limite)
        if not resultados:
            resultados = buscar_bing(limpio, limite)
    else:
        resultados = buscar_bing(limpio, limite)

    if not resultados:
        resultados = buscar_wikipedia(consulta, 1)
    return resultados[:limite]


def contexto(resultados, maximo=1400):
    """Texto listo para meter en el prompt del modelo."""
    if not resultados:
        return ""
    lineas = []
    for indice, dato in enumerate(resultados, 1):
        trozo = f"{indice}. {dato['titulo']}"
        if dato.get("resumen"):
            trozo += f" — {dato['resumen']}"
        if dato.get("fuente"):
            trozo += f" ({dato['fuente']})"
        lineas.append(trozo)
    texto = "\n".join(lineas)
    return texto[:maximo]
