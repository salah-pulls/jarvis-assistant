"""Pruebas del OCR de pantalla (sin capturar ni leer de verdad)."""
import unittest
from unittest.mock import patch

from PIL import Image

from modulos import pantalla


class _MotorFalso:
    """Imita a pytesseract.image_to_data con unas palabras fijas."""

    class Output:
        DICT = "dict"

    def __init__(self, palabras):
        self._palabras = palabras

    def image_to_data(self, imagen, lang=None, output_type=None, config=None):
        self.lang = lang
        self.config = config
        return {
            "text": [p["texto"] for p in self._palabras],
            "left": [p["x"] for p in self._palabras],
            "top": [p["y"] for p in self._palabras],
            "width": [p["ancho"] for p in self._palabras],
            "height": [p["alto"] for p in self._palabras],
            "conf": [p["conf"] for p in self._palabras],
            "block_num": [0 for _ in self._palabras],
            "par_num": [0 for _ in self._palabras],
            "line_num": [p.get("linea", 0) for p in self._palabras],
        }


PALABRAS = [
    {"texto": "Jugar", "x": 100, "y": 200, "ancho": 80, "alto": 30, "conf": "95", "linea": 1},
    {"texto": "Nueva", "x": 100, "y": 300, "ancho": 60, "alto": 25, "conf": "92", "linea": 2},
    {"texto": "partida", "x": 170, "y": 300, "ancho": 90, "alto": 25, "conf": "90", "linea": 2},
    {"texto": "Ajustes", "x": 100, "y": 400, "ancho": 90, "alto": 25, "conf": "88", "linea": 3},
]


def _imagen():
    return Image.new("RGB", (400, 300))


class DeteccionTests(unittest.TestCase):
    def test_coordenadas_suman_el_origen(self):
        with patch.object(pantalla, "_motor", return_value=_MotorFalso(PALABRAS)):
            detectadas = pantalla._datos(_imagen(), origen=(300, 100), escala=1.0)
        jugar = next(d for d in detectadas if d["texto"] == "Jugar")
        self.assertEqual(jugar["x"], 400)
        self.assertEqual(jugar["y"], 300)

    def test_escala_deshace_el_reescalado(self):
        with patch.object(pantalla, "_motor", return_value=_MotorFalso(PALABRAS)):
            detectadas = pantalla._datos(_imagen(), origen=(0, 0), escala=0.5)
        jugar = next(d for d in detectadas if d["texto"] == "Jugar")
        self.assertEqual(jugar["x"], 200)
        self.assertEqual(jugar["ancho"], 160)

    def test_se_descarta_lo_de_poca_confianza(self):
        ruido = [{"texto": "xx", "x": 0, "y": 0, "ancho": 5, "alto": 5, "conf": "10"}]
        with patch.object(pantalla, "_motor", return_value=_MotorFalso(ruido)):
            self.assertEqual(pantalla._datos(_imagen()), [])


class BusquedaTests(unittest.TestCase):
    def test_encuentra_palabra_exacta(self):
        with patch.object(pantalla, "_motor", return_value=_MotorFalso(PALABRAS)):
            hallado = pantalla._buscar_en(pantalla._datos(_imagen()), "jugar")
        self.assertEqual(hallado["texto"], "Jugar")

    def test_encuentra_por_linea(self):
        with patch.object(pantalla, "_motor", return_value=_MotorFalso(PALABRAS)):
            hallado = pantalla._buscar_en(pantalla._datos(_imagen()), "nueva partida")
        self.assertEqual(hallado["texto"], "Nueva partida")

    def test_ignora_tildes_y_mayusculas(self):
        with patch.object(pantalla, "_motor", return_value=_MotorFalso(PALABRAS)):
            hallado = pantalla._buscar_en(pantalla._datos(_imagen()), "AJUSTES")
        self.assertEqual(hallado["texto"], "Ajustes")

    def test_parecido_aunque_el_ocr_falle(self):
        torcido = [{"texto": "P1ay", "x": 10, "y": 20, "ancho": 40, "alto": 20,
                    "conf": "80"}]
        with patch.object(pantalla, "_motor", return_value=_MotorFalso(torcido)):
            hallado = pantalla._buscar_en(pantalla._datos(_imagen()), "play")
        self.assertIsNotNone(hallado)
        self.assertEqual(hallado["texto"], "P1ay")

    def test_si_no_esta_devuelve_none(self):
        with patch.object(pantalla, "_motor", return_value=_MotorFalso(PALABRAS)):
            self.assertIsNone(pantalla._buscar_en(pantalla._datos(_imagen()), "salir"))


class PulsarTests(unittest.TestCase):
    def test_pulsa_en_el_centro(self):
        with patch.object(pantalla, "disponible", return_value=True), \
             patch.object(pantalla, "buscar",
                          return_value={"texto": "Jugar", "x": 100, "y": 200,
                                        "ancho": 80, "alto": 30}), \
             patch("modulos.control.clic") as clic:
            respuesta = pantalla.pulsar("jugar")
        clic.assert_called_once_with("140,215")
        self.assertIn("Jugar", respuesta)

    def test_si_no_lo_ve_lo_dice(self):
        with patch.object(pantalla, "disponible", return_value=True), \
             patch.object(pantalla, "buscar", return_value=None):
            self.assertIn("No veo", pantalla.pulsar("play"))

    def test_sin_tesseract_avisa(self):
        with patch.object(pantalla, "disponible", return_value=False):
            self.assertIn("Tesseract", pantalla.pulsar("play"))


class CapturaTests(unittest.TestCase):
    def test_detecta_captura_negra(self):
        negra = Image.new("RGB", (50, 50), (0, 0, 0))
        self.assertTrue(pantalla._es_negra(negra))

    def test_captura_con_contenido_no_es_negra(self):
        clara = Image.new("RGB", (50, 50), (200, 200, 200))
        self.assertFalse(pantalla._es_negra(clara))

    def test_si_sale_negra_devuelve_none(self):
        negra = Image.new("RGB", (50, 50), (0, 0, 0))
        with patch.object(pantalla, "ventana_activa", return_value=("V", (0, 0, 50, 50))), \
             patch.object(pantalla, "_capturar_ventana", return_value=None), \
             patch("pyautogui.screenshot", return_value=negra):
            imagen, origen = pantalla.captura()
        self.assertIsNone(imagen)

    def test_usa_printwindow_si_funciona(self):
        buena = Image.new("RGB", (50, 50), (180, 180, 180))
        with patch.object(pantalla, "ventana_activa", return_value=("V", (10, 20, 50, 50))), \
             patch.object(pantalla, "_capturar_ventana", return_value=buena):
            imagen, origen = pantalla.captura()
        self.assertEqual(imagen.size, (50, 50))
        self.assertEqual(origen, (10, 20))


class LeerTests(unittest.TestCase):
    def test_junta_las_lineas(self):
        with patch.object(pantalla, "_motor", return_value=_MotorFalso(PALABRAS)), \
             patch.object(pantalla, "captura", return_value=(_imagen(), (0, 0))):
            texto = pantalla.leer()
        self.assertIn("Jugar", texto)
        self.assertIn("Nueva partida", texto)

    def test_sin_texto(self):
        with patch.object(pantalla, "palabras", return_value=[]):
            self.assertIn("No veo texto", pantalla.leer_en_voz())


if __name__ == "__main__":
    unittest.main()
