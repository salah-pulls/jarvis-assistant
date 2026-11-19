"""Pruebas de la recarga automática (sin reiniciar nada de verdad)."""
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from modulos import recarga


class HuellaTests(unittest.TestCase):
    def test_huella_incluye_python_y_env(self):
        datos = recarga.huella(Path("."))
        self.assertTrue(any(ruta.endswith(".py") for ruta in datos))
        self.assertIn(str(Path(".env")), datos)

    def test_detecta_cambios(self):
        antes = {"a.py": 1.0, "b.py": 2.0}
        ahora = {"a.py": 1.0, "b.py": 3.0, "c.py": 4.0}
        self.assertEqual(recarga.cambios(antes, ahora), ["b.py", "c.py"])

    def test_sin_cambios(self):
        datos = {"a.py": 1.0}
        self.assertEqual(recarga.cambios(datos, dict(datos)), [])

    def test_detecta_borrados(self):
        """Si se borra un archivo también hay que recargar (antes se ignoraba)."""
        self.assertEqual(recarga.cambios({"a.py": 1.0, "b.py": 2.0}, {"b.py": 2.0}), ["a.py"])


class LimiteTests(unittest.TestCase):
    def test_puede_recargar_al_principio(self):
        self.assertTrue(recarga.puede_recargar([], ahora=1000.0))

    def test_bloquea_tras_tres_seguidos(self):
        ahora = 1000.0
        historial = [ahora - 10, ahora - 5, ahora - 1]
        self.assertFalse(recarga.puede_recargar(historial, ahora=ahora))

    def test_permite_si_los_antiguos_ya_pasaron(self):
        ahora = 1000.0
        historial = [ahora - 1000, ahora - 900, ahora - 800]
        self.assertTrue(recarga.puede_recargar(historial, ahora=ahora))


class NombresTests(unittest.TestCase):
    def test_nombres_cortos(self):
        texto = recarga.nombres_cortos(["/a/b/stt.py", "/a/b/tts.py"])
        self.assertEqual(texto, "stt.py, tts.py")

    def test_resume_cuando_hay_muchos(self):
        rutas = [f"/x/f{i}.py" for i in range(5)]
        self.assertIn("y 2 más", recarga.nombres_cortos(rutas))


class VigilanciaTests(unittest.TestCase):
    def test_avisa_cuando_algo_cambia(self):
        llamadas = []
        huellas = [{"a.py": 1.0}, {"a.py": 2.0}, {"a.py": 2.0}, {"a.py": 2.0}]

        def falso_huella(raiz):
            return huellas.pop(0) if huellas else {"a.py": 2.0}

        parar = threading.Event()
        with patch.object(recarga, "huella", side_effect=falso_huella):
            hilo = threading.Thread(
                target=recarga.vigilar, args=(".", llamadas.append),
                kwargs={"intervalo": 0.01, "estabilidad": 0.02, "parar": parar})
            hilo.start()
            time.sleep(0.3)
            parar.set()
            hilo.join(timeout=2)

        self.assertTrue(llamadas, "no avisó del cambio")
        self.assertIn("a.py", llamadas[0])


if __name__ == "__main__":
    unittest.main()
