"""Cine y series.

Tres niveles:
  - Carteleras de cines concretos (Yelmo La Maquinista y Ocine Màgic Badalona), leídas
    de publicine.net. Solo hay que decir "¿qué ponen hoy en el Yelmo?".
  - Sin clave: ficha y sinopsis desde Wikipedia (funciona ya).
  - Con TMDB_API_KEY en el .env (gratis en themoviedb.org): año, nota, reparto y en qué
    plataformas está una película.
"""
from __future__ import annotations

import os
import re
from datetime import datetime, timedelta
from urllib.parse import quote

import requests

from config import settings

_API = "https://api.themoviedb.org/3"
_CABECERAS = {"User-Agent": "JarvisAssistant/1.0"}
_TIMEOUT = 10


def _clave_tmdb():
    from dotenv import load_dotenv

    load_dotenv()
    return (os.getenv("TMDB_API_KEY") or "").strip()


def hay_tmdb():
    return bool(_clave_tmdb())


def _tmdb(ruta, **parametros):
    """Llamada a TMDB. Devuelve el JSON o None si falla."""
    parametros["api_key"] = _clave_tmdb()
    parametros.setdefault("language", "es-ES")
    try:
        respuesta = requests.get(_API + ruta, params=parametros,
                                 headers=_CABECERAS, timeout=_TIMEOUT)
        if respuesta.status_code != 200:
            print(f"[cine] TMDB {respuesta.status_code} en {ruta}")
            return None
        return respuesta.json()
    except Exception as e:  # noqa: BLE001
        print(f"[cine] TMDB no respondió: {e}")
        return None


# ------------------------------------------------------------------ sin clave
def _wikipedia(titulo):
    """Ficha básica desde Wikipedia: 'Oppenheimer (película)'."""
    try:
        busqueda = requests.get(
            "https://es.wikipedia.org/w/api.php",
            params={"action": "query", "list": "search", "srsearch": f"{titulo} película",
                    "format": "json", "srlimit": 1, "utf8": 1},
            headers=_CABECERAS, timeout=_TIMEOUT,
        ).json()
        encontrados = busqueda.get("query", {}).get("search", [])
        if not encontrados:
            return None
        nombre = encontrados[0]["title"]
        resumen = requests.get(
            f"https://es.wikipedia.org/api/rest_v1/page/summary/{quote(nombre)}",
            headers=_CABECERAS, timeout=_TIMEOUT,
        ).json()
    except Exception as e:  # noqa: BLE001
        print(f"[cine] Wikipedia no respondió: {e}")
        return None

    extracto = (resumen.get("extract") or "").strip()
    if not extracto:
        return None
    return {"titulo": resumen.get("title") or nombre, "sinopsis": extracto[:700]}


def _limpiar(texto, maximo=600):
    texto = " ".join(str(texto or "").split())
    return texto[:maximo]


# ------------------------------------------------------------------ API pública
def cartelera(limite=5):
    """Películas en cartelera (España) o, si no hay clave, lo dice claro."""
    if not hay_tmdb():
        return ("Para la cartelera necesito una clave gratis de TMDB (themoviedb.org → "
                "Ajustes → API). Sin ella puedo contarte de qué va una película, pero no "
                "qué hay en el cine.")

    datos = _tmdb("/movie/now_playing", region="ES", page=1)
    if not datos or not datos.get("results"):
        return "Ahora mismo no puedo mirar la cartelera."

    peliculas = datos["results"][:limite]
    titulos = [f"{p.get('title', '?')} ({str(p.get('release_date', ''))[:4]})"
               for p in peliculas]
    return "En cartelera: " + "; ".join(titulos) + "."


def ficha(titulo, con_plataformas=True):
    """'De qué va X' y, si hay clave, año, nota y dónde verla."""
    titulo = (titulo or "").strip()
    if not titulo:
        return "¿De qué película me hablas?"

    if not hay_tmdb():
        datos = _wikipedia(titulo)
        if not datos:
            return f"No encuentro la película {titulo}."
        return f"{datos['titulo']}: {datos['sinopsis']}"

    busqueda = _tmdb("/search/movie", query=titulo, page=1)
    if not busqueda or not busqueda.get("results"):
        datos = _wikipedia(titulo)
        if datos:
            return f"{datos['titulo']}: {datos['sinopsis']}"
        return f"No encuentro la película {titulo}."

    pelicula = busqueda["results"][0]
    partes = [f"{pelicula.get('title', '?')} ({str(pelicula.get('release_date', ''))[:4]})"]
    nota = pelicula.get("vote_average")
    if nota:
        partes.append(f"nota {float(nota):.1f} sobre 10")
    sinopsis = _limpiar(pelicula.get("overview"), 400)
    if sinopsis:
        partes.append(sinopsis)

    if con_plataformas:
        plataformas = donde_ver(pelicula.get("id"))
        if plataformas:
            partes.append("Se puede ver en " + ", ".join(plataformas) + ".")

    return ". ".join(p.rstrip(".") for p in partes) + "."


def _plataformas(ruta_id, tipo="movie"):
    """Nombres de plataformas (España) de una película o serie de TMDB."""
    if not hay_tmdb() or not ruta_id:
        return []
    datos = _tmdb(f"/{tipo}/{ruta_id}/watch/providers")
    if not datos:
        return []
    españa = (datos.get("results") or {}).get("ES") or {}
    nombres = []
    for grupo in ("flatrate", "free", "ads", "rent", "buy"):
        for proveedor in españa.get(grupo, []) or []:
            nombre = proveedor.get("provider_name")
            if nombre and nombre not in nombres:
                nombres.append(nombre)
    return nombres[:5]


def donde_ver(id_pelicula):
    """Plataformas (España) donde está disponible una película de TMDB."""
    return _plataformas(id_pelicula, "movie")


def _ficha_de(titulo, tipo, con_plataformas, sin_clave):
    """Parte común de película y serie: buscar en TMDB y montar la frase."""
    if not hay_tmdb():
        datos = _wikipedia(titulo)
        if not datos:
            return sin_clave.format(titulo=titulo)
        return f"{datos['titulo']}: {datos['sinopsis']}"

    busqueda = _tmdb(f"/search/{tipo}", query=titulo, page=1)
    if not busqueda or not busqueda.get("results"):
        datos = _wikipedia(titulo)
        if datos:
            return f"{datos['titulo']}: {datos['sinopsis']}"
        return sin_clave.format(titulo=titulo)

    ficha_tmdb = busqueda["results"][0]
    nombre = ficha_tmdb.get("title") or ficha_tmdb.get("name") or "?"
    fecha = ficha_tmdb.get("release_date") or ficha_tmdb.get("first_air_date") or ""
    partes = [f"{nombre} ({str(fecha)[:4]})"]
    nota = ficha_tmdb.get("vote_average")
    if nota:
        partes.append(f"nota {float(nota):.1f} sobre 10")
    if tipo == "tv" and ficha_tmdb.get("number_of_seasons"):
        temporadas = ficha_tmdb["number_of_seasons"]
        partes.append(f"{temporadas} temporada{'s' if temporadas != 1 else ''}")
    sinopsis = _limpiar(ficha_tmdb.get("overview"), 400)
    if sinopsis:
        partes.append(sinopsis)

    if con_plataformas:
        plataformas = _plataformas(ficha_tmdb.get("id"), tipo)
        if plataformas:
            partes.append("Se puede ver en " + ", ".join(plataformas) + ".")

    return ". ".join(p.rstrip(".") for p in partes) + "."


def ficha_serie(titulo, con_plataformas=True):
    """'De qué va X' cuando X es una serie."""
    titulo = (titulo or "").strip()
    if not titulo:
        return "¿De qué serie me hablas?"
    return _ficha_de(titulo, "tv", con_plataformas, "No encuentro la serie {titulo}.")


def donde_puedo_ver(titulo):
    """Dónde está disponible X, sea película o serie."""
    titulo = (titulo or "").strip()
    if not titulo:
        return "¿De qué película o serie me hablas?"
    if not hay_tmdb():
        return ("Para decirte dónde verlo necesito la clave gratis de TMDB "
                "(themoviedb.org). Sin ella puedo contarte de qué va.")

    for tipo, etiqueta in (("movie", "película"), ("tv", "serie")):
        busqueda = _tmdb(f"/search/{tipo}", query=titulo, page=1)
        resultados = (busqueda or {}).get("results") or []
        if not resultados:
            continue
        encontrado = resultados[0]
        nombre = encontrado.get("title") or encontrado.get("name") or titulo
        plataformas = _plataformas(encontrado.get("id"), tipo)
        if not plataformas:
            return f"{nombre} ({etiqueta}) no está en ninguna plataforma de España ahora mismo."
        return f"{nombre} ({etiqueta}) se puede ver en " + ", ".join(plataformas) + "."

    return f"No encuentro {titulo} ni como película ni como serie."


def recomendar(genero=""):
    """Sugerencias populares (necesita clave)."""
    if not hay_tmdb():
        return ("Para recomendarte películas necesito la clave gratis de TMDB. "
                "Dime una película y te cuento de qué va.")

    parametros = {"sort_by": "popularity.desc", "page": 1, "vote_count.gte": 200}
    generos = {"accion": 28, "comedia": 35, "drama": 18, "terror": 27,
               "ciencia ficcion": 878, "animacion": 16, "romance": 10749}
    limpio = (genero or "").lower().strip()
    for nombre, codigo in generos.items():
        if nombre in limpio:
            parametros["with_genres"] = codigo
            break

    datos = _tmdb("/discover/movie", **parametros)
    if not datos or not datos.get("results"):
        return "Ahora mismo no puedo recomendarte nada."
    titulos = [p.get("title", "?") for p in datos["results"][:5]]
    return "Te propongo: " + ", ".join(titulos) + "."


# ------------------------------------------------------------------ carteleras de cines
# Rutas de publicine.net (cartelera con horarios, sin clave de API).
_CINES = {
    "yelmo": ("Yelmo La Maquinista", "barcelona/yelmo-westfield-la-maquinista"),
    "maquinista": ("Yelmo La Maquinista", "barcelona/yelmo-westfield-la-maquinista"),
    "ocine": ("Ocine Màgic Badalona", "badalona/cines-ocine-magic-badalona"),
    "magic": ("Ocine Màgic Badalona", "badalona/cines-ocine-magic-badalona"),
    "badalona": ("Ocine Màgic Badalona", "badalona/cines-ocine-magic-badalona"),
}
_CINE_POR_DEFECTO = "yelmo"
_WEB_CINES = "https://www.publicine.net/cartelera-cine/"
_DIAS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]


def _normalizar(texto):
    from modulos.texto import normalizar

    return normalizar(texto or "")


def _detectar_cine(texto):
    limpio = _normalizar(texto)
    for clave in ("yelmo", "maquinista", "ocine", "magic", "badalona"):
        if clave in limpio:
            return clave
    return _CINE_POR_DEFECTO


def _fecha_objetivo(texto):
    """Devuelve (dd/mm, etiqueta hablada) del día que pide el usuario."""
    limpio = _normalizar(texto)
    hoy = datetime.now()
    dias = 0
    if "pasado manana" in limpio:
        dias = 2
    elif "manana" in limpio:
        dias = 1
    else:
        for indice, nombre in enumerate(_DIAS):
            if nombre in limpio:
                dias = (indice - hoy.weekday()) % 7 or 7  # dicho en ese mismo día = la semana que viene
                break
    fecha = hoy + timedelta(days=dias)
    etiqueta = {0: "hoy", 1: "mañana", 2: "pasado mañana"}.get(
        dias, f"el {fecha.strftime('%d/%m')}")
    return fecha.strftime("%d/%m"), etiqueta


def _html_cine(clave):
    _, ruta = _CINES[clave]
    respuesta = requests.get(_WEB_CINES + ruta, headers=_CABECERAS, timeout=15)
    respuesta.encoding = "iso-8859-1"  # la web no es UTF-8 (si no, los acentos salen rotos)
    return respuesta.text


def _parsear_cartelera(html):
    """HTML de publicine -> [{'titulo':..., 'dias': {'06/11': {'etiqueta','horas'}}}]."""
    peliculas = []
    for bloque in re.split(r"<div class='cartellera'>", html)[1:]:
        encontrado = re.search(r"<h2>(.*?)</h2>", bloque, re.S)
        if not encontrado:
            continue
        titulo = _limpiar(encontrado.group(1))
        dias = {}
        for trozo in re.split(r"<div class='box_dia'>", bloque)[1:]:
            cabecera = re.search(r"<span class='dia'>(.*?)<br/>\s*(\d{2}/\d{2})</span>",
                                 trozo, re.S)
            if not cabecera:
                continue
            horas = re.findall(r"horari_pelicula'>(\d{2})\.(\d{2})", trozo)
            dias[cabecera.group(2)] = {
                "etiqueta": _limpiar(cabecera.group(1)),
                "horas": [f"{h}:{m}" for h, m in horas],
            }
        peliculas.append({"titulo": titulo, "dias": dias})
    return peliculas


def _coincide(titulo, texto):
    """True si la frase del usuario parece referirse a esa película."""
    consulta = _normalizar(texto)
    palabras = [p for p in re.findall(r"[a-z0-9]+", _normalizar(titulo)) if len(p) >= 4]
    return any(palabra in consulta for palabra in palabras)


def cartelera_cine(texto=""):
    """'¿qué ponen hoy en el Yelmo?' / '¿a qué hora dan Clayface en el Ocine?'."""
    clave = _detectar_cine(texto)
    nombre, _ = _CINES[clave]
    try:
        peliculas = _parsear_cartelera(_html_cine(clave))
    except Exception as e:  # noqa: BLE001
        print(f"[cine] no pude leer la cartelera: {e}")
        return f"Ahora mismo no puedo mirar la cartelera del {nombre}."

    if not peliculas:
        return f"No encuentro la cartelera del {nombre}."

    fecha, etiqueta = _fecha_objetivo(texto)
    funciones = [(p["titulo"], p["dias"][fecha]["horas"])
                 for p in peliculas
                 if p["dias"].get(fecha, {}).get("horas")]

    if not funciones:
        return f"En el {nombre} no hay funciones {etiqueta}."

    for titulo, horas in funciones:
        if _coincide(titulo, texto):
            return f"{titulo} en el {nombre} {etiqueta}: a las " + ", ".join(horas) + "."

    partes = [f"{titulo} ({', '.join(horas)})" for titulo, horas in funciones[:8]]
    return f"{nombre} {etiqueta}: " + "; ".join(partes) + "."
