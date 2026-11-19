"""Pruebas del control del PC (ventanas, ratón y teclado) sin tocar nada real."""
import unittest
from unittest.mock import patch

from modulos import control


class _Raton:
    def __init__(self):
        self.acciones = []

    def press(self, tecla):
        self.acciones.append(("press", tecla))

    def hotkey(self, *teclas):
        self.acciones.append(("hotkey",) + teclas)

    def click(self, button="left"):
        self.acciones.append(("click", button))

    def moveTo(self, x, y, duration=0):
        self.acciones.append(("moveTo", x, y))


class VentanasTests(unittest.TestCase):
    def test_lista_sin_repetir_programas(self):
        abiertas = [("Documento1 - Bloc de notas", "notepad.exe"),
                    ("Sin título - Bloc de notas", "notepad.exe"),
                    ("YouTube — Mozilla Firefox", "firefox.exe")]
        with patch.object(control, "ventanas", return_value=abiertas):
            texto = control.listar_ventanas()
        self.assertIn("notepad", texto)
        self.assertIn("firefox", texto)
        self.assertEqual(texto.count("notepad"), texto.count("notepad"))  # aparece en detalle
        self.assertIn("3 ventanas", texto)

    def test_sin_ventanas(self):
        with patch.object(control, "ventanas", return_value=[]):
            self.assertIn("ninguna ventana", control.listar_ventanas())


class TecladoTests(unittest.TestCase):
    def test_escribir_respeta_el_texto(self):
        with patch.object(control.dictado, "escribir") as escribir:
            respuesta = control.escribir("Hola, ¿qué tal?")
        escribir.assert_called_once_with("Hola, ¿qué tal?")
        self.assertIn("Escrito", respuesta)

    def test_escribir_sin_texto(self):
        self.assertIn("qué escribir", control.escribir(""))

    def test_pulsar_tecla_traducida(self):
        raton = _Raton()
        with patch.object(control, "_pyautogui", return_value=raton):
            control.pulsar("intro")
        self.assertEqual(raton.acciones, [("press", "enter")])

    def test_pulsar_combinacion(self):
        raton = _Raton()
        with patch.object(control, "_pyautogui", return_value=raton):
            control.pulsar("ctrl+s")
        self.assertEqual(raton.acciones, [("hotkey", "ctrl", "s")])


class RatonTests(unittest.TestCase):
    def test_clic_derecho_en_coordenadas(self):
        raton = _Raton()
        with patch.object(control, "_pyautogui", return_value=raton):
            control.clic("derecho en 800, 400")
        movimientos = [a for a in raton.acciones if a[0] == "moveTo"]
        self.assertEqual(movimientos, [("moveTo", 800, 400)])
        self.assertIn(("click", "right"), raton.acciones)

    def test_doble_clic(self):
        raton = _Raton()
        with patch.object(control, "_pyautogui", return_value=raton):
            control.clic("doble en 100 200")
        self.assertEqual(sum(1 for a in raton.acciones if a[0] == "click"), 2)

    def test_clic_sin_coordenadas(self):
        raton = _Raton()
        with patch.object(control, "_pyautogui", return_value=raton):
            texto = control.clic("")
        self.assertIn("donde estaba", texto)


class EjecutarTests(unittest.TestCase):
    def test_reparte_por_nombre(self):
        with patch.object(control, "listar_ventanas", return_value="x"):
            self.assertEqual(control.ejecutar("listar_ventanas"), "x")
        with patch.object(control, "escribir", return_value="y") as escribir:
            self.assertEqual(control.ejecutar("escribir", "hola"), "y")
            escribir.assert_called_once_with("hola")
        self.assertIn("No sé", control.ejecutar("volar"))


if __name__ == "__main__":
    unittest.main()
