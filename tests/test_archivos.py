"""Pruebas de creación de carpetas y documentos (en una carpeta temporal)."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from modulos import archivos


class LimpiarTests(unittest.TestCase):
    def test_quita_caracteres_prohibidos(self):
        self.assertEqual(archivos._limpiar('in<fo>rme:"/"|?*'), "informe")

    def test_quita_puntos_de_los_extremos(self):
        self.assertEqual(archivos._limpiar("..notas.."), "notas")

    def test_nombre_vacio(self):
        self.assertIsNone(archivos._limpiar("   "))
        self.assertIsNone(archivos._limpiar(None))

    def test_nombres_reservados_de_windows(self):
        self.assertIsNone(archivos._limpiar("CON"))
        self.assertIsNone(archivos._limpiar("lpt1"))

    def test_recorta_nombres_larguisimos(self):
        self.assertEqual(len(archivos._limpiar("a" * 200)), 80)


class SinRepetirTests(unittest.TestCase):
    def test_nombre_libre(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "nota.txt"
            self.assertEqual(archivos._sin_repetir(ruta), ruta)

    def test_anade_numero_si_existe(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "nota.txt"
            ruta.write_text("x", encoding="utf-8")
            self.assertEqual(archivos._sin_repetir(ruta).name, "nota (2).txt")

    def test_siguiente_numero_libre(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "nota.txt"
            ruta.write_text("x", encoding="utf-8")
            (Path(carpeta) / "nota (2).txt").write_text("y", encoding="utf-8")
            self.assertEqual(archivos._sin_repetir(ruta).name, "nota (3).txt")


class CrearTests(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        self.base = Path(self.carpeta.name)

    def tearDown(self):
        self.carpeta.cleanup()

    def _con_base(self):
        return patch.object(archivos.settings, "CARPETA_BASE", self.base)

    def test_crear_carpeta(self):
        with self._con_base(), patch.object(archivos, "_abrir") as abrir:
            respuesta = archivos.crear_carpeta("informes")
        self.assertTrue((self.base / "informes").is_dir())
        self.assertIn("creada", respuesta)
        abrir.assert_called_once()

    def test_carpeta_que_ya_existe(self):
        (self.base / "informes").mkdir()
        with self._con_base(), patch.object(archivos, "_abrir"):
            respuesta = archivos.crear_carpeta("informes")
        self.assertIn("ya existía", respuesta)

    def test_nombre_raro_no_crea_nada(self):
        with self._con_base():
            respuesta = archivos.crear_carpeta("///")
        self.assertIn("No he entendido", respuesta)

    def test_documento_anade_txt(self):
        with self._con_base(), patch.object(archivos, "_abrir"):
            respuesta = archivos.crear_documento("lista", "comprar pan")
        ruta = self.base / "lista.txt"
        self.assertTrue(ruta.exists())
        self.assertEqual(ruta.read_text(encoding="utf-8"), "comprar pan")
        self.assertIn("lista.txt", respuesta)

    def test_respeta_la_extension_permitida(self):
        with self._con_base(), patch.object(archivos, "_abrir"):
            archivos.crear_documento("apuntes.md", "hola")
        self.assertTrue((self.base / "apuntes.md").exists())

    def test_extension_rara_se_cambia(self):
        with self._con_base(), patch.object(archivos, "_abrir"):
            archivos.crear_documento("virus.exe", "x")
        self.assertTrue((self.base / "virus.exe.txt").exists())

    def test_documento_en_subcarpeta(self):
        with self._con_base(), patch.object(archivos, "_abrir"):
            archivos.crear_documento("nota", "x", carpeta="trabajo")
        self.assertTrue((self.base / "trabajo" / "nota.txt").exists())


if __name__ == "__main__":
    unittest.main()
