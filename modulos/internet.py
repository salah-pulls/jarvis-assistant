"""Consultas rápidas a APIs gratuitas: divisas, cripto.

Sin claves:
  - Frankfurter (tipos de cambio del BCE): https://api.frankfurter.app
  - CoinGecko (precio de criptomonedas): https://api.coingecko.com
"""
from __future__ import annotations

import re
import unicodedata

import requests

TIMEOUT = 8

# Palabras que puede decir el usuario -> código ISO.
MONEDAS = {
    "euro": "EUR", "euros": "EUR", "eur": "EUR",
    "dolar": "USD", "dolares": "USD", "usd": "USD", "dolar americano": "USD",
    "libra": "GBP", "libras": "GBP", "gbp": "GBP",
    "yen": "JPY", "yenes": "JPY", "jpy": "JPY",
    "franco": "CHF", "francos": "CHF", "chf": "CHF",
    "peso": "MXN", "pesos": "MXN", "mxn": "MXN",
    "real": "BRL", "reales": "BRL", "brl": "BRL",
    "corona": "SEK", "coronas": "SEK", "sek": "SEK",
    "zloty": "PLN", "pln": "PLN", "lira": "TRY", "liras": "TRY", "try": "TRY",
}

CRIPTOS = {
    "bitcoin": "bitcoin", "btc": "bitcoin",
    "ethereum": "ethereum", "ether": "ethereum", "eth": "ethereum",
    "dogecoin": "dogecoin", "doge": "dogecoin",
    "solana": "solana", "sol": "solana",
    "cardano": "cardano", "ada": "cardano",
    "ripple": "ripple", "xrp": "ripple",
    "litecoin": "litecoin", "ltc": "litecoin",
    "bnb": "binancecoin", "binance": "binancecoin",
    "polkadot": "polkadot", "dot": "polkadot",
}

NOMBRES_BONITOS = {
    "bitcoin": "el bitcoin", "ethereum": "el ethereum", "dogecoin": "el dogecoin",
    "solana": "el solana", "cardano": "el cardano", "ripple": "el ripple",
    "litecoin": "el litecoin", "binancecoin": "el BNB", "polkadot": "el polkadot",
}


def _normalizar(texto):
    descompuesto = unicodedata.normalize("NFKD", (texto or "").lower())
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


def _cantidad(texto):
    """Primer número de la frase ('50', '50,5', 'mil')."""
    limpio = _normalizar(texto).replace(",", ".")
    if "mil" in limpio and not re.search(r"\d", limpio):
        return 1000.0
    encontrado = re.search(r"\d+(?:\.\d+)?", limpio)
    return float(encontrado.group()) if encontrado else None


def _monedas_en(texto):
    limpio = _normalizar(texto)
    return [MONEDAS[palabra] for palabra in re.findall(r"[a-z]+", limpio) if palabra in MONEDAS]


def convertir_divisa(parametro):
    """'50 dolares a euros' -> frase con el cambio. Devuelve texto hablado."""
    monedas = _monedas_en(parametro)
    cantidad = _cantidad(parametro) or 1.0

    origen = monedas[0] if monedas else "EUR"
    destino = monedas[1] if len(monedas) > 1 else ("USD" if origen == "EUR" else "EUR")
    if origen == destino:
        return "Es la misma moneda, no hay nada que convertir."

    try:
        respuesta = requests.get(
            "https://api.frankfurter.app/latest",
            params={"from": origen, "to": destino},
            timeout=TIMEOUT,
        )
        datos = respuesta.json()
        tasa = datos["rates"][destino]
    except Exception as e:
        print(f"No pude consultar el cambio: {e}")
        return "Ahora mismo no puedo mirar el cambio de moneda."

    total = cantidad * float(tasa)
    return (f"{cantidad:g} {origen} son {total:.2f} {destino} "
            f"(1 {origen} = {float(tasa):.4f} {destino}).")


def _miles(valor):
    """67483 -> '67.483' (sin tocar las comas de la frase)."""
    return f"{float(valor):,.0f}".replace(",", ".")


def precio_cripto(parametro):
    """'bitcoin' -> precio en euros. Devuelve texto hablado."""
    limpio = _normalizar(parametro)
    elegida = None
    for palabra in re.findall(r"[a-z]+", limpio):
        if palabra in CRIPTOS:
            elegida = CRIPTOS[palabra]
            break
    if elegida is None:
        return "No sé de qué criptomoneda me hablas."

    try:
        respuesta = requests.get(
            "https://api.coingecko.com/api/v3/simple/price",
            params={"ids": elegida, "vs_currencies": "eur,usd"},
            timeout=TIMEOUT,
        )
        datos = respuesta.json().get(elegida) or {}
        euros = datos.get("eur")
        dolares = datos.get("usd")
    except Exception as e:
        print(f"No pude consultar la cripto: {e}")
        return "Ahora mismo no puedo mirar el precio de las criptomonedas."

    if euros is None:
        return "No he encontrado el precio de esa criptomoneda."

    nombre = NOMBRES_BONITOS.get(elegida, elegida)
    texto = f"{nombre.capitalize()} está a {_miles(euros)} euros"
    if dolares is not None:
        texto += f", unos {_miles(dolares)} dólares"
    return texto + "."


if __name__ == "__main__":
    print(convertir_divisa("50 dolares a euros"))
    print(precio_cripto("bitcoin"))
