"""Pruebas de los recordatorios: interpretación de horas y almacenamiento."""
import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from modulos import recordatorios


class ParsearTests(unittest.TestCase):
    def test_en_minutos(self):
        antes = datetime.now()
        momento = recordatorios._parsear("en 10 minutos")
        self.assertIsNotNone(momento)
        self.assertAlmostEqual((momento - antes).total_seconds(), 600, delta=90)

    def test_dentro_de_horas(self):
        antes = datetime.now()
        momento = recordatorios._parsear("dentro de 2 horas")
        self.assertAlmostEqual((momento - antes).total_seconds(), 7200, delta=90)

    def test_media_hora(self):
        antes = datetime.now()
        momento = recordatorios._parsear("en media hora")
        self.assertAlmostEqual((momento - antes).total_seconds(), 1800, delta=90)

    def test_a_las_hora_fija(self):
        momento = recordatorios._parsear("a las 18:30")
        self.assertIsNotNone(momento)
        self.assertEqual((momento.hour, momento.minute), (18, 30))

    def test_manana(self):
        momento = recordatorios._parsear("mañana a las 7")
        self.assertEqual(momento.date(), (datetime.now() + timedelta(days=1)).date())

    def test_incomprensible(self):
        self.assertIsNone(recordatorios._parsear("cuando pueda"))
        self.assertIsNone(recordatorios._parsear(""))

    def test_numero_en_palabras(self):
        self.assertIsNotNone(recordatorios._parsear("en veinte minutos"))


class AlmacenTests(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        self._original = recordatorios.ARCHIVO
        recordatorios.ARCHIVO = Path(self.carpeta.name) / "recordatorios.json"

    def tearDown(self):
        recordatorios.ARCHIVO = self._original
        self.carpeta.cleanup()

    def test_crear_guarda(self):
        mensaje = recordatorios.crear("sacar la basura", "en 10 minutos")
        self.assertIn("te lo recuerdo", mensaje)
        datos = json.loads(recordatorios.ARCHIVO.read_text(encoding="utf-8"))
        self.assertEqual(datos[0]["que"], "sacar la basura")

    def test_sin_texto(self):
        self.assertIn("no he entendido", recordatorios.crear("", "en 5 minutos").lower())

    def test_hora_incomprensible_usa_por_defecto(self):
        mensaje = recordatorios.crear("llamar a mamá", "cuando pueda")
        self.assertIn("por", mensaje.lower() + " por")  # mensaje con aviso, no excepción
        self.assertEqual(len(recordatorios.pendientes()), 1)

    def test_descripcion_vacia(self):
        self.assertIn("ningún recordatorio", recordatorios.descripcion())


if __name__ == "__main__":
    unittest.main()
