"""Pruebas del panel de ajustes (sin abrir la ventana)."""
import json
import unittest
from pathlib import Path

from config import settings
from herramientas import ajustes


class ConvertirTests(unittest.TestCase):
    def test_entero_valido(self):
        self.assertEqual(ajustes.convertir("X", "5", "int", (0, 10)), 5)

    def test_entero_fuera_de_rango(self):
        with self.assertRaises(ValueError):
            ajustes.convertir("X", "50", "int", (0, 10))

    def test_decimal_con_coma(self):
        self.assertEqual(ajustes.convertir("X", "2,5", "float", (0, 5)), 2.5)

    def test_vacio_falla(self):
        with self.assertRaises(ValueError):
            ajustes.convertir("X", "  ", "int", (0, 10))

    def test_lista_invalida(self):
        with self.assertRaises(ValueError):
            ajustes.convertir("X", "otro", "lista", ("a", "b"))

    def test_lista_valida(self):
        self.assertEqual(ajustes.convertir("X", "a", "lista", ("a", "b")), "a")

    def test_bool(self):
        self.assertTrue(ajustes.convertir("X", True, "bool", None))
        self.assertFalse(ajustes.convertir("X", False, "bool", None))


class GuardarTests(unittest.TestCase):
    def setUp(self):
        self.original = ajustes.ARCHIVO
        self.ruta = Path("_ajustes_prueba.json").resolve()
        self.ruta.unlink(missing_ok=True)
        ajustes.ARCHIVO = self.ruta

    def tearDown(self):
        ajustes.ARCHIVO = self.original
        self.ruta.unlink(missing_ok=True)

    def test_guarda_solo_lo_que_cambia(self):
        valores = ajustes.valores_actuales()
        valores["CIUDAD"] = "Madrid"
        cuantos = ajustes.guardar(valores)
        self.assertEqual(cuantos, 1)
        self.assertEqual(ajustes.leer_guardados(), {"CIUDAD": "Madrid"})

    def test_sin_cambios_no_deja_archivo(self):
        valores = ajustes.valores_actuales()
        self.assertEqual(ajustes.guardar(valores), 0)
        self.assertFalse(self.ruta.exists())

    def test_borrar(self):
        self.ruta.write_text(json.dumps({"CIUDAD": "Madrid"}), encoding="utf-8")
        ajustes.borrar_guardados()
        self.assertFalse(self.ruta.exists())


class PanelTests(unittest.TestCase):
    def test_las_claves_del_panel_existen(self):
        for clave in ajustes.CLAVES:
            self.assertTrue(hasattr(settings, clave), f"falta {clave} en settings.py")

    def test_hay_valores_por_defecto(self):
        self.assertIn("CIUDAD", settings.VALORES_POR_DEFECTO)

    def test_valores_actuales_cubre_el_panel(self):
        valores = ajustes.valores_actuales()
        for clave in ajustes.CLAVES:
            self.assertIn(clave, valores)


if __name__ == "__main__":
    unittest.main()
