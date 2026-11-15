"""Pruebas de que el registro guarda lo que Jarvis dice (voz y Telegram)."""
import os
import unittest
from unittest.mock import patch

from modulos import telegram, tts


class LogsTests(unittest.TestCase):
    def test_la_voz_queda_registrada(self):
        with patch.object(tts, "_decir") as hablar, \
             patch.object(tts.diagnostico, "anotar") as anotar:
            tts.decir("Hola mundo")
        hablar.assert_called_once_with("Hola mundo")
        anotar.assert_called_with("Jarvis dice: Hola mundo")

    def test_texto_vacio_no_registra(self):
        with patch.object(tts, "_decir"), patch.object(tts.diagnostico, "anotar") as anotar:
            tts.decir("   ")
        anotar.assert_not_called()

    def test_telegram_queda_registrado(self):
        respuesta = type("Respuesta", (), {"status_code": 200, "text": "ok"})()
        with patch.dict(os.environ, {"TELEGRAM_TOKEN": "x", "TELEGRAM_CHAT_ID": "1"}), \
             patch.object(telegram.requests, "post", return_value=respuesta), \
             patch.object(telegram.diagnostico, "anotar") as anotar:
            self.assertTrue(telegram.enviar("hola desde el PC"))
        anotar.assert_called_with("telegram dice: hola desde el PC")


if __name__ == "__main__":
    unittest.main()
