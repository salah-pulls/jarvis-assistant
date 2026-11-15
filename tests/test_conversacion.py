"""Pruebas del modo debate de la conversación."""
import unittest

from modulos import conversacion


class DebateTests(unittest.TestCase):
    def tearDown(self):
        while conversacion.debate_activo():
            conversacion.alternar_debate()

    def test_empieza_apagado(self):
        self.assertFalse(conversacion.debate_activo())

    def test_alterna(self):
        self.assertTrue(conversacion.alternar_debate())
        self.assertTrue(conversacion.debate_activo())
        self.assertFalse(conversacion.alternar_debate())
        self.assertFalse(conversacion.debate_activo())

    def test_el_prompt_lo_incluye(self):
        conversacion.alternar_debate()
        self.assertIn("MODO DEBATE", conversacion._sistema())

    def test_sin_debate_no_aparece(self):
        self.assertNotIn("MODO DEBATE", conversacion._sistema())


if __name__ == "__main__":
    unittest.main()
