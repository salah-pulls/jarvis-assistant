"""Pruebas de piezas sueltas: procesos, Google Calendar, autoarranque y diagnóstico."""
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import herramientas.autoarranque as autoarranque
import herramientas.instalar_ocr as instalar_ocr
import modulos.google_calendar as google_calendar
from modulos import acciones_sistema, diagnostico


class ProcesosTests(unittest.TestCase):
    def test_plano_quita_espacios_y_tildes(self):
        self.assertEqual(acciones_sistema._plano("  Chrome  "), "chrome")
        self.assertEqual(acciones_sistema._plano("Música"), "musica")

    def test_candidatos_para_cerrar(self):
        candidatos = acciones_sistema._candidatos_cerrar("chrome")
        self.assertTrue(candidatos)
        self.assertTrue(all(isinstance(c, str) for c in candidatos))

    def test_matar_proceso_inexistente(self):
        proceso = MagicMock()
        proceso.name.return_value = "fantasma.exe"
        proceso.terminate.side_effect = OSError("no")
        with patch.object(acciones_sistema.psutil, "Process", return_value=proceso), \
             patch("builtins.print"):
            resultado = acciones_sistema._matar(proceso)
        self.assertIn(resultado, (True, False))


class GoogleTests(unittest.TestCase):
    def test_sin_credenciales_no_esta_configurado(self):
        with patch.dict("os.environ", {"GOOGLE_CLIENT_ID": "", "GOOGLE_CLIENT_SECRET": ""}):
            self.assertFalse(google_calendar.configurado())

    def test_sin_token_no_autorizado(self):
        with patch.object(google_calendar, "_leer_token", return_value=None):
            self.assertFalse(google_calendar.autorizado())

    def test_fecha_iso(self):
        self.assertTrue(google_calendar._fecha_iso(datetime(2026, 11, 20, 10, 30))
                        .startswith("2026-11-20T10:30:00"))

    def test_listar_sin_autorizar_devuelve_vacio(self):
        with patch.object(google_calendar, "autorizado", return_value=False):
            eventos = google_calendar.listar_eventos(datetime(2026, 11, 20),
                                                     datetime(2026, 11, 21))
        self.assertEqual(eventos, [])

    def test_listar_si_falla_la_red_devuelve_vacio(self):
        with patch.object(google_calendar, "autorizado", return_value=True), \
             patch.object(google_calendar, "_cabeceras", return_value={}), \
             patch.object(google_calendar.requests, "get",
                          side_effect=OSError("sin red")), \
             patch("builtins.print"):
            eventos = google_calendar.listar_eventos(datetime(2026, 11, 20),
                                                     datetime(2026, 11, 21))
        self.assertEqual(eventos, [])


class AutoarranqueTests(unittest.TestCase):
    def test_sin_guion_no_crea_nada(self):
        ok, mensaje = autoarranque._crear_acceso("x.lnk", "Jarvis", guion="Z:/no/existe.py")
        self.assertFalse(ok)
        self.assertIn("No encuentro", mensaje)

    def test_crea_el_acceso(self):
        with tempfile.TemporaryDirectory() as carpeta:
            guion = Path(carpeta) / "main.py"
            guion.write_text("print('hola')", encoding="utf-8")
            destino = Path(carpeta) / "Jarvis.lnk"
            destino.write_bytes(b"lnk")
            with patch.object(autoarranque, "_powershell",
                              return_value=(True, "")) as powershell, \
                 patch.object(autoarranque, "_python_sin_consola",
                              return_value="pythonw.exe"):
                ok, devuelto = autoarranque._crear_acceso(
                    str(destino), "Jarvis", guion=str(guion))
        self.assertTrue(ok)
        self.assertEqual(devuelto, str(destino))
        self.assertIn("CreateShortcut", powershell.call_args.args[0])

    def test_rutas_del_autoarranque(self):
        self.assertTrue(autoarranque._carpeta_inicio().lower().endswith("startup"))


class DiagnosticoTests(unittest.TestCase):
    def test_anotar_sin_activar_no_peta(self):
        with patch.object(diagnostico, "_ACTIVO", False):
            diagnostico.anotar("prueba")  # no debe lanzar

    def test_anotar_escribe_la_linea(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "actividad.log"
            archivo = open(ruta, "a", encoding="utf-8")
            try:
                with patch.object(diagnostico, "_ACTIVO", True), \
                     patch.object(diagnostico, "_abrir", return_value=archivo):
                    diagnostico.anotar("hola")
            finally:
                archivo.close()
            self.assertIn("hola", ruta.read_text(encoding="utf-8"))


class InstalarOcrTests(unittest.TestCase):
    def test_busca_el_ejecutable(self):
        ruta = instalar_ocr.ejecutable()
        self.assertTrue(ruta is None or Path(ruta).name == "tesseract.exe")

    def test_si_no_hay_tesseract_avisa(self):
        with patch.object(instalar_ocr, "POSIBLES_TESSERACT", []), \
             patch("builtins.print"):
            self.assertEqual(instalar_ocr.main(), 1)


if __name__ == "__main__":
    unittest.main()
