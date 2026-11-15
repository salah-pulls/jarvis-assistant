"""Pruebas del cerebro: normalización de la acción que devuelve Groq."""
import unittest

from modulos import cerebro


class NormalizarAccionTests(unittest.TestCase):
    def test_accion_normal(self):
        accion = cerebro._normalizar_accion('{"accion": "abrir_app", "parametro": "chrome"}')
        self.assertEqual(accion["accion"], "abrir_app")
        self.assertEqual(accion["parametro"], "chrome")

    def test_tilde_y_mayusculas(self):
        accion = cerebro._normalizar_accion('{"acción": "ABRIR_APP", "parametro": " Chrome "}')
        self.assertEqual(accion["accion"], "abrir_app")
        self.assertEqual(accion["parametro"], "Chrome")

    def test_parametro_vacio(self):
        accion = cerebro._normalizar_accion('{"accion": "briefing"}')
        self.assertEqual(accion["parametro"], "")

    def test_campo_compuesto_se_convierte_en_texto(self):
        accion = cerebro._normalizar_accion(
            '{"accion": "crear_documento", "parametro": "nota", "contenido": ["a", "b"]}'
        )
        self.assertIsInstance(accion["contenido"], str)

    def test_sin_accion_lanza_error(self):
        with self.assertRaises(ValueError):
            cerebro._normalizar_accion('{"foo": 1}')

    def test_no_es_objeto(self):
        with self.assertRaises(ValueError):
            cerebro._normalizar_accion('["abrir_app"]')

    def test_accion_no_dict_no_revienta(self):
        self.assertIsNone(cerebro.ejecutar_accion(None))


class PensamientoCriticoTests(unittest.TestCase):
    """Las acciones delicadas se preguntan antes de hacerlas."""

    def setUp(self):
        self._responder = cerebro.responder
        self.mensajes = []
        cerebro.responder = lambda texto: self.mensajes.append(texto)
        cerebro.cancelar_pendiente()

    def tearDown(self):
        cerebro.responder = self._responder
        cerebro.cancelar_pendiente()

    def test_cerrar_app_pide_confirmacion(self):
        resultado = cerebro.ejecutar_accion({"accion": "cerrar_app", "parametro": "chrome"})
        self.assertEqual(resultado, "confirmar")
        self.assertIn("chrome", self.mensajes[-1])
        self.assertIsNotNone(cerebro._pendiente)

    def test_cancelar_borra_lo_pendiente(self):
        cerebro.ejecutar_accion({"accion": "cerrar_app", "parametro": "chrome"})
        cerebro.cancelar_pendiente()
        self.assertIsNone(cerebro._pendiente)

    def test_confirmar_ejecuta(self):
        from modulos import acciones_sistema

        original = acciones_sistema.cerrar_app
        acciones_sistema.cerrar_app = lambda nombre: f"cerrado {nombre} (simulado)"
        try:
            cerebro.ejecutar_accion({"accion": "cerrar_app", "parametro": "chrome"})
            cerebro.confirmar_pendiente()
        finally:
            acciones_sistema.cerrar_app = original
        self.assertIn("cerrado chrome", self.mensajes[-1])
        self.assertIsNone(cerebro._pendiente)

    def test_radio_apagar_es_delicada(self):
        self.assertTrue(cerebro._es_delicada("radio", {"estado": "apagar"}))
        self.assertFalse(cerebro._es_delicada("radio", {"estado": "encender"}))
        self.assertTrue(cerebro._es_delicada("cerrar_app", {}))
        self.assertFalse(cerebro._es_delicada("abrir_app", {}))

    def test_suspender_es_delicada(self):
        self.assertTrue(cerebro._es_delicada("suspender_pc", {}))
        self.assertFalse(cerebro._es_delicada("bloquear_pc", {}))

    def test_rango_prevision(self):
        self.assertEqual(cerebro._rango_prevision("hoy"), (0, 1))
        self.assertEqual(cerebro._rango_prevision("mañana"), (1, 1))
        self.assertEqual(cerebro._rango_prevision("pasado mañana"), (2, 1))
        self.assertEqual(cerebro._rango_prevision("7 días"), (0, 7))
        self.assertEqual(cerebro._rango_prevision("la semana"), (0, 7))
        self.assertEqual(cerebro._rango_prevision(""), (0, 3))


if __name__ == "__main__":
    unittest.main()
