"""Pruebas de las acciones del sistema: nombres de proceso y protecciones."""
import os
import unittest

from modulos import acciones_sistema as acciones


class CerrarAppTests(unittest.TestCase):
    def test_equivalentes(self):
        self.assertEqual(acciones._candidatos_cerrar("vscode"), {"vscode", "code"})
        self.assertEqual(acciones._candidatos_cerrar("word"), {"word", "winword"})
        self.assertEqual(acciones._candidatos_cerrar("chrome"), {"chrome"})

    def test_no_cierra_procesos_del_sistema(self):
        for nombre in ("python", "cmd", "lsass"):
            self.assertIn("no voy a cerrar", acciones.cerrar_app(nombre).lower())

    def test_nombre_vacio(self):
        self.assertIn("no sé qué programa", acciones.cerrar_app("").lower())

    def test_carpetas_dinamicas(self):
        # Las rutas se construyen con el usuario actual, no hardcodeadas.
        inicio = os.path.expanduser("~")
        for ruta in acciones.CARPETAS.values():
            self.assertTrue(ruta.startswith(inicio))

    def test_capturas_en_imagenes_del_usuario(self):
        self.assertTrue(acciones.CAPTURAS.endswith("Capturas_Jarvis"))


if __name__ == "__main__":
    unittest.main()
