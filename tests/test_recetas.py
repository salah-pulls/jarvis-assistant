"""Pruebas de recetas (modelo simulado, sin red)."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from modulos import recetas

RECETA = {
    "nombre": "Tortilla de patatas",
    "comensales": 4,
    "ingredientes": ["4 patatas", "6 huevos", "1 cebolla", "aceite de oliva", "sal"],
    "pasos": ["Pela y corta las patatas.", "Pochas la cebolla.",
              "Bate los huevos y mezcla.", "Cuaja la tortilla a fuego medio."],
    "consejo": "Que repose dos minutos antes de cortarla.",
}


def _respuesta(contenido):
    eleccion = MagicMock()
    eleccion.message.content = contenido
    respuesta = MagicMock()
    respuesta.choices = [eleccion]
    respuesta.usage = MagicMock(prompt_tokens=10, completion_tokens=20, total_tokens=30)
    return respuesta


class BuscarTests(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        self.ruta = Path(self.carpeta.name) / "recetas.json"
        self._original = recetas.RECETARIO
        recetas.RECETARIO = self.ruta

    def tearDown(self):
        recetas.RECETARIO = self._original
        self.carpeta.cleanup()

    def _cliente(self, contenido):
        cliente = MagicMock()
        cliente.chat.completions.create.return_value = _respuesta(contenido)
        return cliente

    def test_pide_la_receta_y_la_guarda(self):
        with patch("modulos.cerebro._obtener_cliente",
                   return_value=self._cliente(json.dumps(RECETA))), \
             patch("modulos.cerebro._anotar_consumo"):
            receta = recetas.buscar("tortilla de patatas")

        self.assertEqual(receta["nombre"], "Tortilla de patatas")
        self.assertEqual(len(receta["ingredientes"]), 5)
        self.assertTrue(self.ruta.exists())
        self.assertIn("tortilla de patatas", self.ruta.read_text(encoding="utf-8"))

    def test_la_segunda_vez_no_llama_al_modelo(self):
        with patch("modulos.cerebro._obtener_cliente",
                   return_value=self._cliente(json.dumps(RECETA))) as cliente, \
             patch("modulos.cerebro._anotar_consumo"):
            recetas.buscar("tortilla")
            recetas.buscar("tortilla")
        self.assertEqual(cliente.call_count, 1)

    def test_json_que_no_sirve(self):
        with patch("modulos.cerebro._obtener_cliente",
                   return_value=self._cliente("{}")), \
             patch("modulos.cerebro._anotar_consumo"):
            self.assertIsNone(recetas.buscar("platillo volante"))

    def test_si_el_modelo_falla_devuelve_none(self):
        with patch("modulos.cerebro._obtener_cliente", side_effect=OSError("sin red")):
            self.assertIsNone(recetas.buscar("tortilla"))

    def test_plato_vacio(self):
        self.assertIsNone(recetas.buscar("   "))


class ExplicarTests(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        self.ruta = Path(self.carpeta.name) / "recetas.json"
        self.ruta.write_text(json.dumps({"tortilla": RECETA}), encoding="utf-8")
        self._original = recetas.RECETARIO
        recetas.RECETARIO = self.ruta

    def tearDown(self):
        recetas.RECETARIO = self._original
        self.carpeta.cleanup()

    def test_dice_ingredientes_y_pasos(self):
        texto = recetas.explicar("tortilla")
        self.assertIn("Tortilla de patatas", texto)
        self.assertIn("4 patatas", texto)
        self.assertIn("1) Pela", texto)
        self.assertIn("Consejo", texto)

    def test_sin_receta_avisa(self):
        with patch.object(recetas, "buscar", return_value=None):
            texto = recetas.explicar("sopa de piedras")
        self.assertIn("No tengo una receta", texto)

    def test_con_lo_que_tengo(self):
        with patch.object(recetas, "explicar", return_value="Receta X") as explicar:
            self.assertEqual(recetas.con_lo_que_tengo("huevos y patatas"), "Receta X")
        explicar.assert_called_once()
        self.assertIn("huevos y patatas", explicar.call_args.args[0])

    def test_con_lo_que_tengo_sin_ingredientes(self):
        self.assertIn("ingredientes", recetas.con_lo_que_tengo(""))

    def test_recetario_vacio(self):
        recetas.RECETARIO = Path(self.carpeta.name) / "nada.json"
        self.assertIn("ninguna receta", recetas.recetario())


class EjecutarTests(unittest.TestCase):
    def test_reparte_por_accion(self):
        with patch.object(recetas, "explicar", return_value="a") as explicar:
            self.assertEqual(recetas.ejecutar("receta", "tortilla"), "a")
            explicar.assert_called_once_with("tortilla")
        with patch.object(recetas, "con_lo_que_tengo", return_value="b"):
            self.assertEqual(recetas.ejecutar("receta_con", "arroz"), "b")
        self.assertIn("No sé", recetas.ejecutar("volar"))


if __name__ == "__main__":
    unittest.main()
