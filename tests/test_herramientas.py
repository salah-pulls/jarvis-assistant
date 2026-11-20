"""Pruebas de las propias herramientas de comprobación (auditoría y prueba general)."""
import unittest
from unittest.mock import patch

import herramientas.auditoria as auditoria
import herramientas.prueba_general as prueba_general


class AuditoriaTests(unittest.TestCase):
    def test_encuentra_los_python_del_proyecto(self):
        archivos = list(auditoria.archivos_py())
        self.assertGreater(len(archivos), 20)
        self.assertTrue(all(archivo.suffix == ".py" for archivo in archivos))

    def test_requirements_no_tiene_faltantes(self):
        self.assertEqual(auditoria.revisar_requirements(), [])

    def test_ajustes_coherentes(self):
        self.assertEqual(auditoria.revisar_ajustes(), [])

    def test_acciones_del_prompt_con_codigo(self):
        self.assertEqual(auditoria.revisar_prompt(), [])

    def test_env_documentadas(self):
        self.assertEqual(auditoria.revisar_env(), [])

    def test_copias_excluyen_lo_pesado(self):
        self.assertEqual(auditoria.revisar_copias(), [])

    def test_datos_documentados(self):
        self.assertEqual(auditoria.revisar_datos_doc(), [])


class PruebaGeneralTests(unittest.TestCase):
    def test_recorta_textos_largos(self):
        self.assertEqual(prueba_general._texto("a" * 200), "a" * 90)

    def test_texto_corto_igual(self):
        self.assertEqual(prueba_general._texto("hola"), "hola")

    def test_texto_de_none(self):
        self.assertEqual(prueba_general._texto(None), "")

    def test_quita_saltos_de_linea(self):
        self.assertEqual(prueba_general._texto("a\nb"), "a b")

    def test_ajustes_del_panel(self):
        ok, mensaje = prueba_general.ajustes()
        self.assertTrue(ok)
        self.assertIn("ajustes", mensaje)

    def test_ventanas_y_monitores(self):
        ok, mensaje = prueba_general.ventanas()
        self.assertIsInstance(ok, bool)
        self.assertTrue(mensaje)

    def test_instancia_unica(self):
        ok, mensaje = prueba_general.instancia()
        self.assertIsInstance(ok, bool)
        self.assertTrue(mensaje)


if __name__ == "__main__":
    unittest.main()
