"""Pruebas de la memoria automática y las correcciones (sin tocar los datos reales)."""
import json
import unittest
from pathlib import Path

from modulos import memoria


class MemoriaAutomaticaTests(unittest.TestCase):
    def setUp(self):
        self.original = memoria.ARCHIVO
        self.original_correcciones = memoria.ARCHIVO_CORRECCIONES
        self.ruta = Path("_memoria_prueba.json").resolve()
        self.ruta_corr = Path("_correcciones_prueba.json").resolve()
        self.ruta.unlink(missing_ok=True)
        self.ruta_corr.unlink(missing_ok=True)
        memoria.ARCHIVO = self.ruta
        memoria.ARCHIVO_CORRECCIONES = self.ruta_corr

    def tearDown(self):
        memoria.ARCHIVO = self.original
        memoria.ARCHIVO_CORRECCIONES = self.original_correcciones
        self.ruta.unlink(missing_ok=True)
        self.ruta_corr.unlink(missing_ok=True)

    def test_nombre(self):
        guardado = memoria.guardar_automatico("Hola, me llamo Salah")
        self.assertIn(("nombre", "salah"), guardado)

    def test_mascota(self):
        guardado = memoria.guardar_automatico("Mi perro se llama Toby")
        self.assertIn(("perro", "toby"), guardado)

    def test_no_repite_lo_que_ya_sabe(self):
        memoria.guardar_automatico("me llamo Salah")
        self.assertEqual(memoria.guardar_automatico("me llamo salah"), [])

    def test_correccion_detectada(self):
        self.assertTrue(memoria._es_correccion("no, es al revés"))
        self.assertTrue(memoria._es_correccion("te equivocas, eso no es así"))
        self.assertFalse(memoria._es_correccion("abre chrome"))

    def test_correccion_guardada(self):
        self.assertTrue(memoria.anotar_correccion("No, la capital es Lisboa"))
        self.assertFalse(memoria.anotar_correccion("No, la capital es Lisboa"))  # repetida
        datos = json.loads(self.ruta_corr.read_text(encoding="utf-8"))
        self.assertEqual(len(datos), 1)
        self.assertIn("Lisboa", memoria.texto_correcciones())


if __name__ == "__main__":
    unittest.main()
