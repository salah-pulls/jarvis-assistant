"""Pruebas de la previsión del tiempo (respuestas simuladas, sin red)."""
import unittest
from unittest.mock import patch

from modulos import clima


class _Respuesta:
    def __init__(self, datos):
        self._datos = datos
        self.status_code = 200
        self.text = ""

    def json(self):
        return self._datos


DIARIO = {
    "daily": {
        "time": ["2026-11-13", "2026-11-14", "2026-11-15"],
        "temperature_2m_max": [19.4, 20.2, 18.0],
        "temperature_2m_min": [11.1, 12.6, 10.0],
        "precipitation_probability_max": [0, 35, 80],
    }
}


class ClimaTests(unittest.TestCase):
    def test_prevision_tres_dias(self):
        with patch.object(clima, "_coordenadas_ciudad", return_value=(41.4, 2.2)), \
             patch.object(clima.requests, "get", return_value=_Respuesta(DIARIO)):
            dias = clima.prevision(3)
        self.assertEqual(len(dias), 3)
        self.assertEqual(dias[0]["maxima"], 19.4)
        self.assertEqual(dias[1]["lluvia"], 35)

    def test_prevision_desde_manana(self):
        with patch.object(clima, "_coordenadas_ciudad", return_value=(41.4, 2.2)), \
             patch.object(clima.requests, "get", return_value=_Respuesta(DIARIO)):
            dias = clima.prevision(1, desde=1)
        self.assertEqual(len(dias), 1)
        self.assertEqual(dias[0]["fecha"], "2026-11-14")

    def test_texto_de_la_prevision(self):
        with patch.object(clima, "_coordenadas_ciudad", return_value=(41.4, 2.2)), \
             patch.object(clima.requests, "get", return_value=_Respuesta(DIARIO)):
            texto = clima.describir_prevision(2)
        self.assertIn("máxima", texto)
        self.assertIn("lluvia", texto)
        self.assertTrue(texto.startswith("En "))

    def test_si_falla_avisa(self):
        with patch.object(clima, "_coordenadas_ciudad", side_effect=OSError("sin red")):
            texto = clima.describir_prevision(2)
        self.assertIn("no puedo mirar la previsión", texto)


if __name__ == "__main__":
    unittest.main()
