"""Pruebas del control de consumo (migración, sumas, archivo roto)."""
import json
import tempfile
import unittest
from pathlib import Path

from modulos import consumo


class _Respuesta:
    def __init__(self, entrada, salida):
        self.usage = type("Uso", (), {
            "prompt_tokens": entrada,
            "completion_tokens": salida,
            "total_tokens": entrada + salida,
        })()


class ConsumoTests(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        self.ruta = Path(self.carpeta.name) / "consumo.json"
        self._original = consumo.ARCHIVO
        self._avisado = consumo._avisado
        consumo.ARCHIVO = self.ruta
        consumo._avisado = False

    def tearDown(self):
        consumo.ARCHIVO = self._original
        consumo._avisado = self._avisado
        self.carpeta.cleanup()

    def test_archivo_inexistente(self):
        self.assertEqual(consumo._cargar()["total"]["peticiones"], 0)
        self.assertIn("ninguna petición", consumo.resumen())

    def test_migra_formato_viejo(self):
        self.ruta.write_text(json.dumps({"fecha": "2026-01-01", "peticiones": 7, "tokens": 900}),
                             encoding="utf-8")
        datos = consumo._cargar()
        self.assertEqual(datos["total"]["peticiones"], 7)
        self.assertEqual(datos["total"]["entrada"], 900)

    def test_suma_entrada_y_salida(self):
        consumo.registrar(_Respuesta(100, 20), "cerebro")
        consumo.registrar(_Respuesta(300, 80), "conversacion")
        datos = consumo._cargar()
        self.assertEqual(datos["total"]["peticiones"], 2)
        self.assertEqual(datos["total"]["entrada"], 400)
        self.assertEqual(datos["total"]["salida"], 100)
        self.assertEqual(datos["ultimo_origen"], "conversacion")

    def test_resumen_incluye_totales(self):
        consumo.registrar(_Respuesta(1000, 200), "cerebro")
        texto = consumo.resumen()
        self.assertIn("1200", texto)
        self.assertIn("1 peticiones", texto)

    def test_archivo_corrupto_no_revienta(self):
        self.ruta.write_text("{esto no es json", encoding="utf-8")
        self.assertEqual(consumo._cargar()["total"]["peticiones"], 0)
        consumo.registrar(_Respuesta(10, 1), "cerebro")
        self.assertEqual(consumo._cargar()["total"]["peticiones"], 1)

    def test_detalle_dias(self):
        consumo.registrar(_Respuesta(10, 1), "cerebro")
        dias = consumo.detalle_dias()
        self.assertEqual(len(dias), 1)
        self.assertEqual(dias[0][1]["peticiones"], 1)


if __name__ == "__main__":
    unittest.main()
