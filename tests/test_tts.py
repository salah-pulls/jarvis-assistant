"""Pruebas de la voz: que hablar no pete por un nombre mal importado."""
import unittest
from pathlib import Path
from unittest.mock import patch

from modulos import tts


class _Musica:
    def load(self, ruta):
        self.ruta = ruta

    def play(self):
        pass

    def get_busy(self):
        return False  # la frase "dura" cero

    def stop(self):
        pass

    def unload(self):
        pass


class HablarTests(unittest.TestCase):
    def test_hablar_por_partes_no_peta(self):
        """Regresión: faltaba 'import time' y la reproducción se cortaba con NameError."""
        def generar(texto, ruta):
            Path(ruta).write_bytes(b"\x00" * 4096)

        with patch.object(tts, "_generar_mp3", side_effect=generar), \
             patch.object(tts, "_CARPETA_AUDIO", str(Path("."))), \
             patch.object(tts.pygame, "mixer") as mezclador:
            mezclador.get_init.return_value = (44100, -16, 2)
            mezclador.music = _Musica()
            sono = tts.hablar_por_partes("Hola, esto es una prueba.")

        self.assertTrue(sono)

    def test_reiniciar_audio_no_peta(self):
        with patch.object(tts.pygame, "mixer") as mezclador:
            mezclador.get_init.return_value = (44100, -16, 2)
            self.assertIsInstance(tts.reiniciar_audio(), bool)


if __name__ == "__main__":
    unittest.main()
