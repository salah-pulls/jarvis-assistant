"""Pruebas de las herramientas de mantenimiento (copias, escáner, tareas, procesos)."""
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import herramientas.copia_seguridad as copia_seguridad
import herramientas.escaner_apps as escaner_apps
import herramientas.parar_jarvis as parar_jarvis
import herramientas.programar_copia as programar_copia


class CopiaSeguridadTests(unittest.TestCase):
    def test_crea_el_zip_y_omite_lo_que_no_toca(self):
        with tempfile.TemporaryDirectory() as carpeta:
            destino = Path(carpeta)
            with patch.object(copia_seguridad, "_log"):
                resultado = copia_seguridad.crear_copia(destino, mantener=2)
            self.assertIsNotNone(resultado)
            self.assertTrue(resultado.exists())
            with zipfile.ZipFile(resultado) as paquete:
                nombres = paquete.namelist()
            self.assertIn("main.py", nombres)
            self.assertIn("requirements.txt", nombres)
            self.assertFalse(any("__pycache__" in n for n in nombres))
            self.assertFalse(any(n.startswith("logs/") for n in nombres))

    def test_rota_las_copias_viejas(self):
        with tempfile.TemporaryDirectory() as carpeta:
            destino = Path(carpeta)
            viejas = []
            for indice in range(3):
                ruta = destino / f"JarvisAssistant_2026-01-0{indice + 1}_1200.zip"
                ruta.write_bytes(b"x")
                viejas.append(ruta)
            with patch.object(copia_seguridad, "_log"):
                copia_seguridad.crear_copia(destino, mantener=2)
            restantes = list(destino.glob("JarvisAssistant_*.zip"))
            self.assertEqual(len(restantes), 2)

    def test_sin_usb_no_falla(self):
        with patch.object(copia_seguridad, "_log"):
            self.assertIsNone(copia_seguridad.crear_copia(Path("Z:/no/existe"), 2))


class EscanerTests(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        self.base = Path(self.carpeta.name)
        self.apps = self.base / "apps_instaladas.json"
        self.copia = self.base / "apps_instaladas_anterior.json"

    def tearDown(self):
        self.carpeta.cleanup()

    def test_contar_apps(self):
        self.apps.write_text(json.dumps({"Chrome": "chrome", "Word": "word"}),
                             encoding="utf-8")
        with patch.object(escaner_apps, "ARCHIVO_APPS", str(self.apps)):
            self.assertEqual(escaner_apps._contar_apps(), 2)

    def test_contar_sin_archivo(self):
        with patch.object(escaner_apps, "ARCHIVO_APPS", str(self.apps)):
            self.assertEqual(escaner_apps._contar_apps(), 0)

    def test_vaciar_guarda_copia(self):
        self.apps.write_text(json.dumps({"A": "a"}), encoding="utf-8")
        with patch.object(escaner_apps, "ARCHIVO_APPS", str(self.apps)), \
             patch.object(escaner_apps, "ARCHIVO_COPIA", str(self.copia)), \
             patch.object(escaner_apps, "CARPETA_DATOS", str(self.base)), \
             patch("builtins.print"):
            self.assertTrue(escaner_apps._vaciar_base())
        self.assertFalse(self.apps.exists())
        self.assertTrue(self.copia.exists())

    def test_vaciar_sin_base_previa(self):
        with patch.object(escaner_apps, "ARCHIVO_APPS", str(self.apps)), \
             patch.object(escaner_apps, "ARCHIVO_COPIA", str(self.copia)), \
             patch.object(escaner_apps, "CARPETA_DATOS", str(self.base)):
            self.assertFalse(escaner_apps._vaciar_base())


class ProgramarTests(unittest.TestCase):
    def test_sin_script_no_programa(self):
        with patch.object(programar_copia, "SCRIPT", "Z:/no/existe.py"):
            self.assertFalse(programar_copia.programar("12:00"))

    def test_programa_la_tarea(self):
        with patch.object(programar_copia.os.path, "exists", return_value=True), \
             patch.object(programar_copia, "_python_sin_consola", return_value="pythonw.exe"), \
             patch.object(programar_copia, "_ejecutar", return_value=(True, "ok")) as ejecutar, \
             patch.object(programar_copia, "_configurar_reintento"), \
             patch("builtins.print"):
            self.assertTrue(programar_copia.programar("12:00"))
        # La primera llamada crea la tarea; la segunda es solo para comprobarla.
        creacion = ejecutar.call_args_list[0].args[0]
        self.assertEqual(creacion[0], "schtasks")
        self.assertIn("/Create", creacion)
        self.assertIn("12:00", creacion)
        self.assertIn(programar_copia.NOMBRE_TAREA, creacion)


class PararJarvisTests(unittest.TestCase):
    def _proceso(self, pid, cmdline):
        proceso = MagicMock()
        proceso.info = {"pid": pid, "name": "pythonw.exe", "cmdline": cmdline}
        return proceso

    def test_encuentra_solo_los_de_jarvis(self):
        procesos = [
            self._proceso(1, ["pythonw.exe", "C:/JarvisAssistant-version actual/main.py"]),
            self._proceso(2, ["chrome.exe", "--type=renderer"]),
            self._proceso(3, ["python.exe", "otra_cosa.py"]),
        ]
        with patch.object(parar_jarvis.psutil, "process_iter", return_value=procesos):
            encontrados = parar_jarvis.copias()
        self.assertEqual([pid for pid, _ in encontrados], [1])

    def test_sin_copias(self):
        with patch.object(parar_jarvis.psutil, "process_iter", return_value=[]):
            self.assertEqual(parar_jarvis.copias(), [])


if __name__ == "__main__":
    unittest.main()
