"""Pruebas de red: volumen y radios (wifi/bluetooth) con llamadas simuladas."""
import unittest
from unittest.mock import MagicMock, patch

from modulos import red


class VolumenTests(unittest.TestCase):
    def test_pulsaciones_minimo_una(self):
        for porcentaje in (0, 1, 2, 3):
            self.assertGreaterEqual(red._pulsaciones(porcentaje), 1)

    def test_pulsaciones_proporcionales(self):
        self.assertEqual(red._pulsaciones(10), 5)
        self.assertEqual(red._pulsaciones(50), 25)

    def test_subir(self):
        with patch.object(red, "_pulsar") as pulsar:
            red.volumen_subir(10)
        pulsar.assert_called_once_with(red._VK_SUBIR, 5)

    def test_bajar(self):
        with patch.object(red, "_pulsar") as pulsar:
            red.volumen_bajar(20)
        pulsar.assert_called_once_with(red._VK_BAJAR, 10)

    def test_silenciar(self):
        with patch.object(red, "_pulsar") as pulsar:
            red.volumen_silenciar()
        pulsar.assert_called_once_with(red._VK_SILENCIO)

    def test_fijar_nivel(self):
        with patch.object(red, "_pulsar") as pulsar:
            red.volumen_fijar(80)
        llamadas = [c.args for c in pulsar.call_args_list]
        self.assertEqual(llamadas[0], (red._VK_BAJAR, 50))
        self.assertEqual(llamadas[1], (red._VK_SUBIR, 40))

    def test_fijar_cero_no_sube(self):
        with patch.object(red, "_pulsar") as pulsar:
            red.volumen_fijar(0)
        self.assertEqual(len(pulsar.call_args_list), 1)

    def test_fijar_recorta_fuera_de_rango(self):
        with patch.object(red, "_pulsar") as pulsar:
            red.volumen_fijar(500)
        self.assertEqual(pulsar.call_args_list[-1].args, (red._VK_SUBIR, 50))


class RadioTests(unittest.TestCase):
    def _respuesta(self, salida):
        falsa = MagicMock()
        falsa.stdout = salida
        falsa.stderr = ""
        return falsa

    def test_tipo_desconocido(self):
        ok, mensaje = red.cambiar_radio("microondas", True)
        self.assertFalse(ok)
        self.assertIn("no lo sé", mensaje)

    def test_allowed(self):
        with patch.object(red.subprocess, "run", return_value=self._respuesta("Allowed\n")):
            self.assertEqual(red.cambiar_radio("wifi", True), (True, ""))

    def test_sin_radio(self):
        with patch.object(red.subprocess, "run", return_value=self._respuesta("SIN_RADIO")):
            ok, mensaje = red.cambiar_radio("bluetooth", False)
        self.assertFalse(ok)
        self.assertIn("no tiene", mensaje)

    def test_resultado_inesperado(self):
        with patch.object(red.subprocess, "run", return_value=self._respuesta("Denied")):
            ok, mensaje = red.cambiar_radio("wifi", False)
        self.assertFalse(ok)
        self.assertIn("no me ha dejado", mensaje)

    def test_error_de_powershell(self):
        with patch.object(red.subprocess, "run", side_effect=OSError("sin powershell")):
            ok, mensaje = red.cambiar_radio("wifi", True)
        self.assertFalse(ok)


class TemporizadorTests(unittest.TestCase):
    def test_programar_y_restaurar(self):
        falso = MagicMock()
        with patch.object(red.threading, "Timer", return_value=falso) as crear, \
             patch.object(red, "cambiar_radio") as cambiar:
            red.programar_encendido("wifi", 5)
            self.assertIn("wifi", red._pendientes)
            crear.assert_called_once()
            self.assertTrue(falso.daemon)

            red.restaurar_pendientes()

        falso.cancel.assert_called_once()
        cambiar.assert_called_once_with("wifi", True)
        self.assertEqual(red._pendientes, {})


if __name__ == "__main__":
    unittest.main()
