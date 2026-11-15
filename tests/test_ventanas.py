"""Pruebas de gestión de ventanas, sin mover ni cerrar nada de verdad."""
import unittest
from unittest.mock import patch

from modulos import ventanas


class VentanasTests(unittest.TestCase):
    def test_orden_desconocida(self):
        self.assertIn("no sé", ventanas.ejecutar("haz algo raro").lower())

    def test_monitores_devuelve_rectangulos(self):
        monitores = ventanas._monitores()
        self.assertGreaterEqual(len(monitores), 1)
        for izquierda, arriba, derecha, abajo in monitores:
            self.assertLess(izquierda, derecha)
            self.assertLess(arriba, abajo)

    def test_una_sola_pantalla(self):
        with patch.object(ventanas, "_monitores", return_value=[(0, 0, 1920, 1080)]):
            self.assertIn("una pantalla", ventanas.mover_a_otra_pantalla())

    def test_sin_ventana_activa(self):
        with patch.object(ventanas, "_activa", return_value=None):
            for funcion in (ventanas.maximizar, ventanas.minimizar,
                            ventanas.restaurar, ventanas.cerrar):
                self.assertIn("ninguna ventana", funcion())

    def test_ejecutar_elige_bien(self):
        with patch.object(ventanas, "maximizar", return_value="max"), \
             patch.object(ventanas, "minimizar", return_value="min"), \
             patch.object(ventanas, "cerrar", return_value="cer"), \
             patch.object(ventanas, "mover_a_otra_pantalla", return_value="mov"):
            self.assertEqual(ventanas.ejecutar("maximiza esto"), "max")
            self.assertEqual(ventanas.ejecutar("minimiza"), "min")
            self.assertEqual(ventanas.ejecutar("cierra la ventana"), "cer")
            self.assertEqual(ventanas.ejecutar("mándala a la otra pantalla"), "mov")


if __name__ == "__main__":
    unittest.main()
