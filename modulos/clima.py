import os
import time
from datetime import datetime

import ephem
import requests
from dotenv import load_dotenv

from config import settings

load_dotenv()

API_KEY = os.getenv("OPENWEATHER_API_KEY")
TIMEOUT = 8  # segundos máximos por petición


def obtener_calidad_aire(lat, lon):
    respuesta = requests.get(
        "https://api.openweathermap.org/data/2.5/air_pollution",
        params={"lat": lat, "lon": lon, "appid": API_KEY},
        timeout=TIMEOUT,
    )
    datos = respuesta.json()
    indice = datos["list"][0]["main"]["aqi"]
    niveles = {1: "buena", 2: "aceptable", 3: "moderada", 4: "mala", 5: "muy mala"}
    return niveles.get(indice, "desconocida")


def obtener_fase_lunar():
    """
    luna.phase es solo el % iluminado (no distingue creciente de menguante).
    Para saberlo miramos qué llega antes: la próxima luna llena o la próxima nueva.
    Si la llena llega antes, la luna está creciendo.
    """
    ahora = ephem.now()
    iluminacion = ephem.Moon(ahora).phase
    creciente = ephem.next_full_moon(ahora) < ephem.next_new_moon(ahora)

    if iluminacion < 3:
        return "luna nueva"
    if iluminacion > 97:
        return "luna llena"
    if 40 <= iluminacion <= 60:
        return "cuarto creciente" if creciente else "cuarto menguante"
    return "luna creciente" if creciente else "luna menguante"


def obtener_clima():
    """Devuelve un diccionario con el clima, o None si algo falla."""
    if not API_KEY:
        print("Falta OPENWEATHER_API_KEY en el archivo .env")
        return None

    try:
        respuesta = requests.get(
            "https://api.openweathermap.org/data/2.5/weather",
            params={"q": settings.CIUDAD, "appid": API_KEY, "units": "metric", "lang": "es"},
            timeout=TIMEOUT,
        )
        datos = respuesta.json()

        if respuesta.status_code != 200 or "main" not in datos:
            print(f"OpenWeather devolvió un error: {datos.get('message', respuesta.status_code)}")
            return None

        sunrise = datos["sys"]["sunrise"]
        sunset = datos["sys"]["sunset"]
        ahora = time.time()

        try:
            calidad_aire = obtener_calidad_aire(datos["coord"]["lat"], datos["coord"]["lon"])
        except Exception:
            calidad_aire = None

        return {
            "temperatura": datos["main"]["temp"],
            "descripcion": datos["weather"][0]["description"],
            "sensacion_termica": datos["main"]["feels_like"],
            "humedad": datos["main"]["humidity"],
            "amanecer": datetime.fromtimestamp(sunrise).strftime("%H:%M"),
            "atardecer": datetime.fromtimestamp(sunset).strftime("%H:%M"),
            "ya_amanecio": ahora >= sunrise,
            "ya_atardecio": ahora >= sunset,
            "calidad_aire": calidad_aire,
            "fase_lunar": obtener_fase_lunar(),
        }

    except Exception as e:
        print(f"No pude obtener el clima: {e}")
        return None


# ------------------------------------------------------------------ previsión (Open-Meteo)
# Gratis y sin clave. Se buscan las coordenadas de la ciudad una vez y se guardan.
_coordenadas = None

DIAS = ["hoy", "mañana", "pasado mañana"]


def _coordenadas_ciudad():
    """(lat, lon) de la ciudad configurada, usando el geocodificador de Open-Meteo."""
    global _coordenadas
    if _coordenadas is not None:
        return _coordenadas
    respuesta = requests.get(
        "https://geocoding-api.open-meteo.com/v1/search",
        params={"name": settings.CIUDAD, "count": 1, "language": "es"},
        timeout=TIMEOUT,
    )
    resultados = respuesta.json().get("results") or []
    if not resultados:
        raise RuntimeError(f"No encuentro la ciudad {settings.CIUDAD}")
    _coordenadas = (resultados[0]["latitude"], resultados[0]["longitude"])
    return _coordenadas


def prevision(dias=3, desde=0):
    """Días con máxima, mínima y probabilidad de lluvia (Open-Meteo, sin clave).

    `desde` es el desplazamiento: 1 = empezar mañana.
    """
    dias = max(1, min(7, int(dias)))
    desde = max(0, min(6, int(desde)))
    lat, lon = _coordenadas_ciudad()
    respuesta = requests.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": lat,
            "longitude": lon,
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
            "timezone": "Europe/Madrid",
            "forecast_days": min(7, desde + dias),
        },
        timeout=TIMEOUT,
    )
    diario = respuesta.json().get("daily") or {}
    if not diario.get("time"):
        raise RuntimeError("Open-Meteo no devolvió previsión")

    lluvias = diario.get("precipitation_probability_max") or [None] * len(diario["time"])
    resultado = []
    for indice, fecha in enumerate(diario["time"]):
        resultado.append({
            "fecha": fecha,
            "maxima": diario["temperature_2m_max"][indice],
            "minima": diario["temperature_2m_min"][indice],
            "lluvia": lluvias[indice] if indice < len(lluvias) else None,
        })
    return resultado[desde:desde + dias]


def describir_prevision(dias=3, desde=0):
    """Frase corta para decir en voz alta con la previsión."""
    try:
        datos = prevision(dias, desde)
    except Exception as e:
        print(f"No pude obtener la previsión: {e}")
        return "Ahora mismo no puedo mirar la previsión del tiempo."

    partes = []
    for indice, dia in enumerate(datos):
        posicion = desde + indice
        nombre = DIAS[posicion] if posicion < len(DIAS) else dia["fecha"]
        trozo = f"{nombre}: {dia['maxima']:.0f} de máxima y {dia['minima']:.0f} de mínima"
        if dia.get("lluvia") is not None:
            trozo += f", {dia['lluvia']:.0f}% de lluvia"
        partes.append(trozo)
    return f"En {settings.CIUDAD}, " + "; ".join(partes) + "."


if __name__ == "__main__":
    print(obtener_clima())
    print(describir_prevision(3))
