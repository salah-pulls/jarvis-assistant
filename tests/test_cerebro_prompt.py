"""Coherencia entre el prompt del cerebro y el código que ejecuta las acciones."""
import re
import unittest
from pathlib import Path

from config import settings


def _prompt_y_codigo():
    texto = Path("modulos/cerebro.py").read_text(encoding="utf-8")
    inicio = texto.index("PLANTILLA_INSTRUCCIONES")
    primeras = texto.index('"""', inicio)
    fin = texto.index('"""', primeras + 3) + 3
    return texto[:fin], texto[fin:]


class PromptTests(unittest.TestCase):
    def test_todas_las_acciones_del_prompt_tienen_codigo(self):
        plantilla, codigo = _prompt_y_codigo()
        acciones = set(re.findall(r'"accion":\s*"([a-z_]+)"', plantilla))
        self.assertGreater(len(acciones), 30)
        faltan = sorted(a for a in acciones if f'"{a}"' not in codigo)
        self.assertEqual(faltan, [], f"acciones en el prompt sin código: {faltan}")


class AjustesUsadosTests(unittest.TestCase):
    def test_todos_los_ajustes_que_se_usan_existen(self):
        """Si el código hace settings.ALGO y ALGO no existe, peta en ejecución."""
        usados = set()
        for archivo in Path(".").rglob("*.py"):
            if "__pycache__" in archivo.parts or archivo.name.startswith("_"):
                continue
            if archivo.name == "test_cerebro_prompt.py":
                continue  # este propio archivo habla de settings.ALGO en el comentario
            texto = archivo.read_text(encoding="utf-8", errors="replace")
            usados |= set(re.findall(r"settings\.([A-Z][A-Z0-9_]+)", texto))
        # Los que van por getattr(settings, "X", ...) no se pueden comprobar aquí.
        faltan = sorted(n for n in usados
                        if not hasattr(settings, n) and n != "VALORES_POR_DEFECTO")
        self.assertEqual(faltan, [], f"ajustes usados que no existen: {faltan}")


if __name__ == "__main__":
    unittest.main()
