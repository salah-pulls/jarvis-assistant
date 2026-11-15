"""Pruebas del aviso de actualización (qué se ha instalado)."""
import json
import unittest
from pathlib import Path

from modulos import actualizacion


class DescripcionTests(unittest.TestCase):
    def test_un_archivo(self):
        self.assertEqual(actualizacion.describir(["modulos/tts.py"]), "la voz")

    def test_dos_archivos(self):
        texto = actualizacion.describir(["modulos/stt.py", "modulos/tts.py"])
        self.assertIn("la voz", texto)
        self.assertIn("la escucha", texto)
        self.assertIn(" y ", texto)

    def test_muchos_archivos_se_resumen(self):
        motivos = ["a/cerebro.py", "b/conversacion.py", "c/agenda.py", "d/telegram.py"]
        self.assertEqual(actualizacion.describir(motivos), "varias partes del asistente")

    def test_desconocidos(self):
        self.assertEqual(actualizacion.describir(["raro.py"]), "varios archivos internos")

    def test_sin_motivos(self):
        self.assertEqual(actualizacion.describir([]), "")


class RegistroTests(unittest.TestCase):
    def setUp(self):
        self.ruta = Path("_actualizacion_prueba.json").resolve()
        self.ruta.unlink(missing_ok=True)

    def tearDown(self):
        self.ruta.unlink(missing_ok=True)

    def test_registrar_y_leer(self):
        with unittest.mock.patch.object(actualizacion, "ARCHIVO", self.ruta):
            self.assertTrue(actualizacion.registrar(["modulos/tts.py"]))
            datos = actualizacion.pendiente(self.ruta)
        self.assertEqual(datos["cambios"], ["modulos/tts.py"])

    def test_los_tests_no_cuentan_como_actualizacion(self):
        with unittest.mock.patch.object(actualizacion, "ARCHIVO", self.ruta):
            self.assertFalse(actualizacion.registrar(["tests/test_stt.py"]))
            self.assertFalse(self.ruta.exists())

    def test_sin_archivo_no_hay_pendiente(self):
        self.assertIsNone(actualizacion.pendiente(self.ruta))

    def test_archivo_roto(self):
        self.ruta.write_text("{esto no es json", encoding="utf-8")
        self.assertIsNone(actualizacion.pendiente(self.ruta))

    def test_anunciar_dice_y_borra(self):
        self.ruta.write_text(json.dumps({"cambios": ["modulos/tts.py"]}), encoding="utf-8")
        dicho = []
        mensaje = actualizacion.anunciar(dicho.append, ruta=self.ruta)
        self.assertIn("Se ha instalado una actualización", mensaje)
        self.assertIn("la voz", mensaje)
        self.assertEqual(dicho, [mensaje])
        self.assertFalse(self.ruta.exists())

    def test_anunciar_sin_nada_no_dice_nada(self):
        dicho = []
        self.assertEqual(actualizacion.anunciar(dicho.append, ruta=self.ruta), "")
        self.assertEqual(dicho, [])


if __name__ == "__main__":
    unittest.main()
