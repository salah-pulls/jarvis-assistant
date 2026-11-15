"""Pruebas de la lógica de texto (wake word, normalización, palabras de parar)."""
import unittest

from modulos.texto import (contiene_wake_word, es_afirmacion, es_orden_de_parar,
                           es_solo_wake_word, normalizar, palabras)


class NormalizarTests(unittest.TestCase):
    def test_quita_acentos_y_mayusculas(self):
        self.assertEqual(normalizar("Adiós, Canción"), "adios, cancion")

    def test_texto_vacio(self):
        self.assertEqual(normalizar(""), "")
        self.assertEqual(normalizar(None), "")

    def test_palabras_sin_signos(self):
        self.assertEqual(palabras("Jarvis, ¿qué hora es?"), ["jarvis", "que", "hora", "es"])


class WakeWordTests(unittest.TestCase):
    WAKES = ["jarvis", "Yaris", "Harry"]

    def test_exacta(self):
        self.assertTrue(contiene_wake_word("Jarvis abre chrome", self.WAKES))

    def test_mayusculas_y_acentos(self):
        self.assertTrue(contiene_wake_word("JÁRVIS abre la calculadora", self.WAKES))

    def test_parecida(self):
        # "jarvi" (cortada) debe parecerse lo suficiente a "jarvis".
        self.assertTrue(contiene_wake_word("jarvi pon musica", ["jarvis"]))

    def test_transcripcion_habitual(self):
        # Google suele escribir "yervis"; está en la lista real de palabras clave.
        self.assertTrue(contiene_wake_word("yervis pon musica", ["jarvis", "yervis"]))

    def test_sin_wake_word(self):
        self.assertFalse(contiene_wake_word("voy a poner la mesa", self.WAKES))

    def test_lista_vacia(self):
        self.assertFalse(contiene_wake_word("jarvis", []))


class PararTests(unittest.TestCase):
    FRASES = ("para", "basta", "cállate")

    def test_para(self):
        self.assertTrue(es_orden_de_parar("Para.", self.FRASES))

    def test_basta_con_acentos(self):
        self.assertTrue(es_orden_de_parar("¡BASTA!", self.FRASES))

    def test_frase_larga_no_vale(self):
        self.assertFalse(es_orden_de_parar("para mañana tengo que ir al médico", self.FRASES))

    def test_otra_cosa(self):
        self.assertFalse(es_orden_de_parar("pon música", self.FRASES))


class AfirmacionTests(unittest.TestCase):
    def test_si(self):
        self.assertTrue(es_afirmacion("sí"))

    def test_si_hazlo(self):
        self.assertTrue(es_afirmacion("sí, hazlo"))

    def test_vale_adelante(self):
        self.assertTrue(es_afirmacion("vale, adelante"))

    def test_no(self):
        self.assertFalse(es_afirmacion("no"))

    def test_frase_larga_no_confirma(self):
        self.assertFalse(es_afirmacion("si quieres luego vamos al cine"))

    def test_vacio(self):
        self.assertFalse(es_afirmacion(""))


class SoloNombreTests(unittest.TestCase):
    WAKES = ["jarvis", "harvey"]
    RELLENO = ("oye", "eh", "por favor")

    def test_solo_el_nombre(self):
        self.assertTrue(es_solo_wake_word("Jarvis", self.WAKES, self.RELLENO))

    def test_nombre_con_muletilla(self):
        self.assertTrue(es_solo_wake_word("oye Jarvis", self.WAKES, self.RELLENO))

    def test_nombre_y_orden(self):
        self.assertFalse(es_solo_wake_word("Jarvis abre Chrome", self.WAKES, self.RELLENO))

    def test_sin_nombre(self):
        self.assertFalse(es_solo_wake_word("abre Chrome", self.WAKES, self.RELLENO))

    def test_vacio(self):
        self.assertFalse(es_solo_wake_word("", self.WAKES, self.RELLENO))


if __name__ == "__main__":
    unittest.main()
