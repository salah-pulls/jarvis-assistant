"""Pruebas de la grabación de voz (sin micrófono real)."""
import itertools
import unittest
from unittest.mock import patch

import speech_recognition as sr

from config import settings
from jarvis_orb import OrbState
from modulos import stt

FUERTE = b"\x00\x40" * 256   # señal de voz
SILENCIO = b"\x00\x00" * 256  # silencio


class _Flujo:
    def __init__(self, trozos):
        self._trozos = iter(trozos)

    def read(self, tamano):
        try:
            return next(self._trozos)
        except StopIteration:
            return b""


class _Fuente:
    SAMPLE_RATE = 16000
    SAMPLE_WIDTH = 2
    CHUNK = 512
    TROZO = 512

    def __init__(self, trozos):
        self.stream = _Flujo(trozos)


def _grabar(trozos, rojo, limite=2.0):
    estados = []
    with patch.object(settings, "ORBE_MOSTRAR_ESCUCHA", rojo), \
         patch.object(settings, "LIMITE_FRASE", limite), \
         patch.object(settings, "PAUSA_FIN_FRASE", 0.2), \
         patch.object(stt, "_ajustar_umbral_mic", return_value=100), \
         patch.object(stt, "_umbral_voz", return_value=50), \
         patch.object(stt, "_estado",
                      side_effect=lambda orbe, estado: estados.append(estado)):
        audio = stt._grabar_frase(None, _Fuente(trozos))
    return audio, estados


class GrabacionTests(unittest.TestCase):
    def test_sin_voz_no_devuelve_nada(self):
        audio, estados = _grabar([SILENCIO] * 5, rojo=True)
        self.assertIsNone(audio)
        self.assertNotIn(OrbState.LISTENING, estados)

    def test_devuelve_el_audio_cuando_hay_voz(self):
        audio, _ = _grabar([SILENCIO] * 2 + [FUERTE] * 3 + [SILENCIO] * 2, rojo=True)
        self.assertIsNotNone(audio)
        self.assertGreater(len(audio.get_raw_data()), 0)

    def test_rojo_en_vivo_cuando_se_activa(self):
        audio, estados = _grabar([FUERTE] * 4, rojo=True)
        self.assertIsNotNone(audio)
        self.assertIn(OrbState.LISTENING, estados)

    def test_sin_rojo_si_el_ajuste_esta_apagado(self):
        audio, estados = _grabar([FUERTE] * 4, rojo=False)
        self.assertIsNotNone(audio)
        self.assertNotIn(OrbState.LISTENING, estados)

    def test_no_se_queda_pegado_con_habla_infinita(self):
        """Con alguien hablando sin parar, corta por el límite de la frase."""
        audio, _ = _grabar(itertools.repeat(FUERTE), rojo=False, limite=0.2)
        self.assertIsNotNone(audio)

    def test_voz_muy_floja_se_ignora(self):
        # Por debajo del umbral de voz: no se considera que estés hablando.
        flojo = b"\x14\x00" * 256  # valor 20, muy por debajo de 50
        audio, estados = _grabar([flojo] * 5, rojo=True)
        self.assertIsNone(audio)
        self.assertNotIn(OrbState.LISTENING, estados)


class EstadosTests(unittest.TestCase):
    def test_todos_los_estados_del_orbe_existen(self):
        """Evita fallos como usar OrbState.TALKING cuando el estado es SPEAKING."""
        import ast
        import pathlib

        usados = set()
        for ruta in pathlib.Path("modulos").glob("*.py"):
            arbol = ast.parse(ruta.read_text(encoding="utf-8"))
            for nodo in ast.walk(arbol):
                if (isinstance(nodo, ast.Attribute)
                        and isinstance(nodo.value, ast.Name)
                        and nodo.value.id == "OrbState"):
                    usados.add(nodo.attr)
        faltan = sorted(n for n in usados if not hasattr(OrbState, n))
        self.assertEqual(faltan, [], f"estados que no existen: {faltan}")


if __name__ == "__main__":
    unittest.main()
