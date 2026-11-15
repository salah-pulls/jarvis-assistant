"""Pruebas del control de instancia única."""
import unittest

from modulos import instancia


class InstanciaTests(unittest.TestCase):
    def test_no_permite_dos_jarvis(self):
        if instancia.existe():
            # Ya hay uno (por ejemplo, el que uses a diario): no debemos dejar arrancar otro.
            self.assertFalse(instancia.tomar())
        else:
            self.assertTrue(instancia.tomar())
            self.assertFalse(instancia.tomar())
            self.assertTrue(instancia.existe())

    def test_existe_devuelve_bool(self):
        self.assertIsInstance(instancia.existe(), bool)

    def test_liberar_no_deja_el_mutex_tomado(self):
        """Sin esto, la copia nueva del reinicio automático no podía arrancar."""
        instancia.liberar()
        if instancia.existe():
            self.skipTest("hay un Jarvis corriendo ahora mismo")
        self.assertTrue(instancia.tomar())
        self.assertTrue(instancia.existe())
        instancia.liberar()
        self.assertFalse(instancia.existe())


if __name__ == "__main__":
    unittest.main()
