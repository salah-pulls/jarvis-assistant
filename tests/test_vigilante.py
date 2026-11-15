"""Pruebas del vigilante de aplicaciones (sin abrir nada ni mandar mensajes)."""
import os
import unittest
from unittest.mock import patch

from modulos import vigilante


class VigilanteTests(unittest.TestCase):
    def test_ventanas_devuelve_pids_y_titulos(self):
        ventanas = vigilante._ventanas()
        self.assertIsInstance(ventanas, dict)
        for pid, titulo in ventanas.items():
            self.assertIsInstance(pid, int)
            self.assertTrue(titulo)

    def test_arranque_del_pc(self):
        self.assertIsInstance(vigilante.es_arranque_del_pc(), bool)

    def test_detecta_ventana_nueva(self):
        with patch.object(vigilante, "_nombre_proceso", return_value="chrome.exe"):
            nuevas = vigilante._nuevas({1, 2}, {1: "Vieja", 2: "Otra", 3: "Nueva pestaña"})
        self.assertEqual(nuevas, [(3, "Nueva pestaña")])

    def test_ignora_procesos_del_sistema(self):
        with patch.object(vigilante, "_nombre_proceso", return_value="TextInputHost.exe"):
            self.assertEqual(vigilante._nuevas(set(), {5: "Entrada"}), [])

    def test_ignora_pids_propios(self):
        with patch.object(vigilante, "_nombre_proceso", return_value="chrome.exe"):
            self.assertEqual(vigilante._nuevas(set(), {7: "Jarvis"}, ignorar={7}), [])

    def test_sin_telegram_no_envia(self):
        with patch.dict(os.environ, {"TELEGRAM_TOKEN": "", "TELEGRAM_CHAT_ID": ""}):
            self.assertFalse(vigilante.avisar_arranque(forzar=True))
            self.assertFalse(vigilante.iniciar())

    def test_aviso_de_arranque_solo_si_acaba_de_encender(self):
        with patch.object(vigilante, "es_arranque_del_pc", return_value=False), \
             patch.object(vigilante.telegram, "configurado", return_value=True), \
             patch.object(vigilante.telegram, "enviar") as enviar:
            self.assertFalse(vigilante.avisar_arranque())
            enviar.assert_not_called()

    def test_aviso_de_arranque_cuando_toca(self):
        with patch.object(vigilante, "es_arranque_del_pc", return_value=True), \
             patch.object(vigilante.telegram, "configurado", return_value=True), \
             patch.object(vigilante.telegram, "enviar", return_value=True) as enviar:
            self.assertTrue(vigilante.avisar_arranque())
            self.assertIn("Equipo encendido", enviar.call_args[0][0])


if __name__ == "__main__":
    unittest.main()
