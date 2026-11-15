"""Pruebas del dictado (sin escribir de verdad en ninguna ventana)."""
import unittest
from unittest.mock import patch

from modulos import dictado


class DictadoTests(unittest.TestCase):
    def test_eventos_por_caracter(self):
        eventos = dictado.eventos_tecla("ab")
        self.assertEqual(len(eventos), 4)  # a↓ a↑ b↓ b↑
        self.assertEqual(eventos[0][0], ord("a"))
        self.assertTrue(eventos[0][1] & dictado._KEYEVENTF_UNICODE)
        self.assertTrue(eventos[1][1] & dictado._KEYEVENTF_KEYUP)

    def test_acentos(self):
        self.assertEqual(len(dictado.eventos_tecla("ñ")), 2)
        self.assertEqual(dictado._unidades("ñ"), [241])

    def test_texto_vacio(self):
        self.assertEqual(dictado.eventos_tecla(""), [])
        self.assertFalse(dictado.escribir(""))

    def test_fin(self):
        for palabra in ("fin", "Fin.", "para", "basta", "fin del dictado", "ya está"):
            self.assertTrue(dictado.es_fin(palabra), palabra)

    def test_no_es_fin(self):
        for frase in ("hola que tal", "final del partido", "mañana voy al cine"):
            self.assertFalse(dictado.es_fin(frase), frase)

    def test_dictar_escribe_y_para(self):
        """Simula dos frases y luego 'fin', sin micrófono ni voz."""
        frases = ["hola mundo", "segunda frase", "fin"]
        escritos, dichos = [], []

        class MicrofonoFalso:
            def __enter__(self):
                return "fuente"

            def __exit__(self, *args):
                return False

        with patch("modulos.stt.microfono", MicrofonoFalso()), \
             patch("modulos.stt._grabar_frase", side_effect=lambda orbe, fuente: "audio"), \
             patch("modulos.stt._transcribir", side_effect=lambda audio: frases.pop(0)), \
             patch.object(dictado, "escribir", side_effect=lambda t: escritos.append(t) or True):
            total = dictado.dictar(decir=dichos.append)

        self.assertEqual(total, 2)
        self.assertEqual(escritos, ["hola mundo ", "segunda frase "])
        self.assertTrue(any("Dictado activo" in d for d in dichos))


if __name__ == "__main__":
    unittest.main()
