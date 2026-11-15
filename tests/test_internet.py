"""Pruebas de divisas y cripto con respuestas simuladas (sin red)."""
import unittest
from unittest.mock import patch

from modulos import internet


class RespuestaFalsa:
    def __init__(self, datos):
        self._datos = datos

    def json(self):
        return self._datos


class CantidadTests(unittest.TestCase):
    def test_numero(self):
        self.assertEqual(internet._cantidad("50 dolares"), 50.0)

    def test_decimal_con_coma(self):
        self.assertEqual(internet._cantidad("50,5 euros"), 50.5)

    def test_mil(self):
        self.assertEqual(internet._cantidad("mil euros"), 1000.0)

    def test_sin_numero(self):
        self.assertIsNone(internet._cantidad("dolares"))


class MonedasTests(unittest.TestCase):
    def test_dos_monedas(self):
        self.assertEqual(internet._monedas_en("50 dolares a euros"), ["USD", "EUR"])

    def test_una_moneda(self):
        self.assertEqual(internet._monedas_en("dolares"), ["USD"])

    def test_con_acentos(self):
        self.assertEqual(internet._monedas_en("dólares"), ["USD"])


class ConversionTests(unittest.TestCase):
    @patch("modulos.internet.requests.get")
    def test_conversion(self, peticion):
        peticion.return_value = RespuestaFalsa({"rates": {"USD": 1.1}})
        texto = internet.convertir_divisa("100 euros a dolares")
        self.assertIn("110.00", texto)

    @patch("modulos.internet.requests.get", side_effect=OSError("sin red"))
    def test_sin_red(self, peticion):
        self.assertIn("no puedo mirar", internet.convertir_divisa("100 euros a dolares").lower())

    def test_misma_moneda(self):
        self.assertIn("misma moneda", internet.convertir_divisa("10 euros a euros"))


class CriptoTests(unittest.TestCase):
    @patch("modulos.internet.requests.get")
    def test_precio(self, peticion):
        peticion.return_value = RespuestaFalsa({"bitcoin": {"eur": 60000, "usd": 65000}})
        texto = internet.precio_cripto("como esta el bitcoin")
        self.assertIn("60.000", texto)

    def test_desconocida(self):
        self.assertIn("no sé", internet.precio_cripto("marscoin").lower())

    @patch("modulos.internet.requests.get", side_effect=OSError("sin red"))
    def test_sin_red(self, peticion):
        self.assertIn("no puedo mirar", internet.precio_cripto("bitcoin").lower())


if __name__ == "__main__":
    unittest.main()
