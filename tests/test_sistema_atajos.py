"""Pruebas de sistema (batería/datos del PC) y atajos de teclado."""
import json
import unittest
from unittest.mock import MagicMock, patch

from modulos import atajos, sistema


class BateriaTests(unittest.TestCase):
    def test_sobremesa_sin_bateria(self):
        with patch.object(sistema.psutil, "sensors_battery", return_value=None):
            self.assertIsNone(sistema.obtener_bateria())

    def test_con_bateria(self):
        falsa = MagicMock()
        falsa.percent = 76.4
        falsa.power_plugged = True
        with patch.object(sistema.psutil, "sensors_battery", return_value=falsa):
            datos = sistema.obtener_bateria()
        self.assertEqual(datos, {"porcentaje": 76, "cargando": True})


class ValidoTests(unittest.TestCase):
    def test_valores_genericos_no_valen(self):
        for valor in ("", None, "To Be Filled By O.E.M.", "Default string", "None"):
            self.assertFalse(sistema._valido(valor), valor)

    def test_valores_reales_si_valen(self):
        self.assertTrue(sistema._valido("Xeon E5-2690 v2"))


class DescripcionTests(unittest.TestCase):
    def setUp(self):
        sistema.descripcion_pc.cache_clear()

    def tearDown(self):
        sistema.descripcion_pc.cache_clear()

    def _json(self, datos):
        respuesta = MagicMock()
        respuesta.stdout = json.dumps(datos)
        return respuesta

    def test_junta_las_piezas(self):
        datos = {"fabricante": "ASUS", "modelo": "P9X79", "version": "",
                 "cpu": "Intel Xeon E5-2690 v2", "gpu": ["NVIDIA RTX 3070 Ti"],
                 "sistema": "Windows 11 Pro"}
        memoria = MagicMock()
        memoria.total = 32 * 1024 ** 3
        with patch.object(sistema.subprocess, "run", return_value=self._json(datos)), \
             patch.object(sistema.psutil, "virtual_memory", return_value=memoria):
            texto = sistema.descripcion_pc()
        self.assertIn("ASUS P9X79", texto)
        self.assertIn("Xeon", texto)
        self.assertIn("RTX 3070", texto)
        self.assertIn("32 GB", texto)

    def test_si_falla_powershell_al_menos_dice_la_ram(self):
        memoria = MagicMock()
        memoria.total = 16 * 1024 ** 3
        with patch.object(sistema.subprocess, "run", side_effect=OSError("no")), \
             patch.object(sistema.psutil, "virtual_memory", return_value=memoria):
            texto = sistema.descripcion_pc()
        self.assertIn("16 GB", texto)

    def test_guarda_el_resultado(self):
        datos = {"cpu": "Xeon"}
        memoria = MagicMock()
        memoria.total = 8 * 1024 ** 3
        with patch.object(sistema.subprocess, "run", return_value=self._json(datos)) as correr, \
             patch.object(sistema.psutil, "virtual_memory", return_value=memoria):
            sistema.descripcion_pc()
            sistema.descripcion_pc()
        self.assertEqual(correr.call_count, 1)  # lru_cache


class ParsearTests(unittest.TestCase):
    def test_combinacion_completa(self):
        modificadores, tecla = atajos._parsear("ctrl+shift+j")
        self.assertEqual(modificadores, atajos.MOD_CONTROL | atajos.MOD_SHIFT)
        self.assertEqual(tecla, 0x4A)

    def test_tecla_sola(self):
        self.assertEqual(atajos._parsear("j"), (0, 0x4A))

    def test_funcion_y_especiales(self):
        self.assertEqual(atajos._parsear("alt+f4"), (atajos.MOD_ALT, 0x73))
        self.assertEqual(atajos._parsear("ctrl+esc"), (atajos.MOD_CONTROL, 0x1B))
        self.assertEqual(atajos._parsear("win+space"), (atajos.MOD_WIN, 0x20))

    def test_cosas_que_no_entiende(self):
        for atajo in ("", "ctrl+", "shift+ñ", "tecla_rara", "ctrl+shift"):
            self.assertEqual(atajos._parsear(atajo), (None, None), atajo)


class RegistroTests(unittest.TestCase):
    def setUp(self):
        atajos._ids.clear()
        atajos._callbacks.clear()
        atajos._registrados.clear()
        atajos._hilo = None

    def tearDown(self):
        self.setUp()

    def test_registrar_valido(self):
        self.assertTrue(atajos.registrar("orbe", "ctrl+shift+j", lambda: None))
        self.assertIn("orbe", atajos._ids)

    def test_registrar_invalido(self):
        self.assertFalse(atajos.registrar("raro", "ctrl+ñ", lambda: None))

    def test_iniciar_sin_atajos(self):
        self.assertFalse(atajos.iniciar())


if __name__ == "__main__":
    unittest.main()
