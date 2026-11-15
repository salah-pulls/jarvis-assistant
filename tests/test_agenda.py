"""Pruebas de la agenda (local) y del enlace con Google Calendar (simulado)."""
import os
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from modulos import agenda, google_calendar

SABADO = datetime(2026, 11, 7, 14, 0)


class CuandoTests(unittest.TestCase):
    def test_viernes_a_las_diez(self):
        inicio, fin = agenda.cuando("el viernes a las 10", SABADO)
        self.assertEqual(inicio, datetime(2026, 11, 13, 10, 0))
        self.assertEqual(fin.hour, 11)

    def test_manana(self):
        inicio, _ = agenda.cuando("mañana a las 17:30", SABADO)
        self.assertEqual(inicio, datetime(2026, 11, 8, 17, 30))

    def test_hoy(self):
        inicio, _ = agenda.cuando("hoy a las 20", SABADO)
        self.assertEqual(inicio, datetime(2026, 11, 7, 20, 0))

    def test_fecha_con_mes(self):
        inicio, _ = agenda.cuando("el 12 de diciembre a las 9", SABADO)
        self.assertEqual(inicio, datetime(2026, 12, 12, 9, 0))

    def test_fecha_con_barra(self):
        inicio, _ = agenda.cuando("12/12 a las 8", SABADO)
        self.assertEqual(inicio, datetime(2026, 12, 12, 8, 0))

    def test_solo_hora(self):
        inicio, _ = agenda.cuando("a las 19:00", SABADO)
        self.assertEqual(inicio, datetime(2026, 11, 7, 19, 0))

    def test_pasado_manana(self):
        inicio, _ = agenda.cuando("pasado mañana a las 11", SABADO)
        self.assertEqual(inicio, datetime(2026, 11, 9, 11, 0))

    def test_sin_hora_usa_las_nueve(self):
        inicio, _ = agenda.cuando("el lunes", SABADO)
        self.assertEqual(inicio, datetime(2026, 11, 9, 9, 0))

    def test_no_entiende(self):
        self.assertEqual(agenda.cuando("comer", SABADO), (None, None))
        self.assertEqual(agenda.cuando("", SABADO), (None, None))


class AgendaTests(unittest.TestCase):
    def setUp(self):
        self.original = agenda.ARCHIVO
        self.ruta = Path("_agenda_test.json").resolve()
        self.ruta.unlink(missing_ok=True)
        agenda.ARCHIVO = self.ruta
        # Sin Google: los tests no deben depender del calendario real del usuario.
        parche = patch("modulos.google_calendar.configurado", return_value=False)
        parche.start()
        self.addCleanup(parche.stop)

    def tearDown(self):
        agenda.ARCHIVO = self.original
        self.ruta.unlink(missing_ok=True)

    def test_apunta_y_ordena(self):
        agenda.anotar("Dentista", "hoy a las 20:00")
        agenda.anotar("Gym", "hoy a las 18:00")
        texto = agenda.que_tengo("hoy")
        self.assertIn("18:00 Gym", texto)
        self.assertIn("20:00 Dentista", texto)
        self.assertLess(texto.index("Gym"), texto.index("Dentista"))

    def test_dia_vacio(self):
        self.assertIn("nada apuntado", agenda.que_tengo("mañana"))

    def test_no_entiende_cuando(self):
        self.assertIn("no he entendido", agenda.anotar("Cosa", "algún día").lower())

    def test_sin_titulo(self):
        self.assertIn("qué quieres", agenda.anotar("", "mañana").lower())

    def test_guardado_en_disco(self):
        agenda.anotar("Cine", "mañana a las 21")
        self.assertTrue(self.ruta.exists())


class GoogleTests(unittest.TestCase):
    def test_sin_claves_no_configurado(self):
        with patch.dict(os.environ, {"GOOGLE_CLIENT_ID": "", "GOOGLE_CLIENT_SECRET": ""}):
            self.assertFalse(google_calendar.configurado())

    def test_con_claves_configurado(self):
        with patch.dict(os.environ, {"GOOGLE_CLIENT_ID": "a", "GOOGLE_CLIENT_SECRET": "b"}):
            self.assertTrue(google_calendar.configurado())

    def test_sin_token_no_lista(self):
        with patch.object(google_calendar, "_lee_token", create=True), \
             patch.object(google_calendar, "_leer_token", return_value=None):
            self.assertEqual(google_calendar.listar_eventos(datetime(2026, 11, 7),
                                                           datetime(2026, 11, 8)), [])
            self.assertIsNone(google_calendar.crear_evento("X", datetime(2026, 11, 7)))

    def test_autorizar_sin_claves(self):
        with patch.dict(os.environ, {"GOOGLE_CLIENT_ID": "", "GOOGLE_CLIENT_SECRET": ""}):
            self.assertFalse(google_calendar.autorizar(abrir_navegador=False))


if __name__ == "__main__":
    unittest.main()
