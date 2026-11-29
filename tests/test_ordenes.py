"""Pruebas de las órdenes propias (rutinas)."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from modulos import ordenes


class AprenderTests(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        self.ruta = Path(self.carpeta.name) / "ordenes.json"
        self._original = ordenes.ARCHIVO
        ordenes.ARCHIVO = self.ruta

    def tearDown(self):
        ordenes.ARCHIVO = self._original
        self.carpeta.cleanup()

    def _interpretar(self, texto):
        respuestas = {
            "abre chrome": {"accion": "abrir_app", "parametro": "chrome"},
            "abre discord": {"accion": "abrir_app", "parametro": "discord"},
            "abre visual studio code": {"accion": "abrir_app", "parametro": "visual studio code"},
            "pon la playlist alfa": {"accion": "reproducir_playlist", "parametro": "Alfa"},
            "pausa la musica": {"accion": "pausar_musica", "parametro": ""},
            "pon el volumen al 20": {"accion": "volumen", "parametro": "fijar", "cantidad": "20"},
        }
        return respuestas.get(texto.lower(), {"accion": "desconocido", "parametro": ""})

    def test_aprende_varias_cosas(self):
        with patch("modulos.cerebro.interpretar_orden", side_effect=self._interpretar):
            respuesta = ordenes.aprender(
                "cuando diga modo trabajo, abre chrome, discord y pon la playlist Alfa")
        self.assertIn("modo trabajo", respuesta)
        guardadas = json.loads(self.ruta.read_text(encoding="utf-8"))
        acciones = guardadas["modo trabajo"]["acciones"]
        self.assertEqual(len(acciones), 3)
        self.assertEqual(acciones[0]["accion"], "abrir_app")
        self.assertEqual(acciones[1]["parametro"], "discord")
        self.assertEqual(acciones[2]["accion"], "reproducir_playlist")

    def test_los_trozos_sin_verbo_heredan_abrir(self):
        with patch("modulos.cerebro.interpretar_orden", side_effect=self._interpretar):
            ordenes.aprender("cuando diga trabajo, abre chrome y discord")
        acciones = json.loads(self.ruta.read_text(encoding="utf-8"))["trabajo"]["acciones"]
        self.assertEqual([a["parametro"] for a in acciones], ["chrome", "discord"])

    def test_sin_formato_avisa(self):
        self.assertIn("cuando diga", ordenes.aprender("abre chrome"))

    def test_si_no_entiende_ninguna_accion(self):
        with patch("modulos.cerebro.interpretar_orden",
                   return_value={"accion": "desconocido"}):
            self.assertIn("No he sabido", ordenes.aprender("cuando diga nada, blah blah"))

    def test_sobrescribe_la_misma(self):
        with patch("modulos.cerebro.interpretar_orden", side_effect=self._interpretar):
            ordenes.aprender("cuando diga modo cine, abre chrome")
            ordenes.aprender("cuando diga modo cine, abre discord")
        guardadas = json.loads(self.ruta.read_text(encoding="utf-8"))
        self.assertEqual(guardadas["modo cine"]["acciones"][0]["parametro"], "discord")


class CoincideTests(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        self.ruta = Path(self.carpeta.name) / "ordenes.json"
        self.ruta.write_text(json.dumps({
            "modo trabajo": {"nombre": "modo trabajo",
                             "acciones": [{"accion": "abrir_app", "parametro": "chrome"}]},
            "modo juego": {"nombre": "modo juego",
                           "acciones": [{"accion": "abrir_app", "parametro": "steam"}]},
        }), encoding="utf-8")
        self._original = ordenes.ARCHIVO
        ordenes.ARCHIVO = self.ruta

    def tearDown(self):
        ordenes.ARCHIVO = self._original
        self.carpeta.cleanup()

    def test_coincide_exacto(self):
        self.assertEqual(ordenes.coincide("modo trabajo")["nombre"], "modo trabajo")

    def test_con_jarvis_y_relleno(self):
        self.assertEqual(ordenes.coincide("Jarvis, modo juego")["nombre"], "modo juego")
        self.assertEqual(ordenes.coincide("pon el modo trabajo por favor")["nombre"],
                         "modo trabajo")

    def test_no_coincide_si_no_esta(self):
        self.assertIsNone(ordenes.coincide("abre chrome"))

    def test_texto_vacio(self):
        self.assertIsNone(ordenes.coincide(""))


class EjecutarTests(unittest.TestCase):
    def test_ejecuta_todas_y_resume(self):
        orden = {"nombre": "modo trabajo", "acciones": [
            {"accion": "abrir_app", "parametro": "chrome"},
            {"accion": "abrir_app", "parametro": "discord"},
        ]}
        ejecutadas = []

        def falso_ejecutar(accion, **kw):
            ejecutadas.append(accion["parametro"])
            from modulos import cerebro
            cerebro._responder(f"Abriendo {accion['parametro']}.")

        with patch("modulos.cerebro.ejecutar_accion", side_effect=falso_ejecutar):
            resumen = ordenes.ejecutar(orden)

        self.assertEqual(ejecutadas, ["chrome", "discord"])
        self.assertIn("Abriendo chrome", resumen)
        self.assertIn("Abriendo discord", resumen)

    def test_sin_respuestas_dice_hecho(self):
        with patch("modulos.cerebro.ejecutar_accion", return_value=None):
            resumen = ordenes.ejecutar({"nombre": "prueba", "acciones": [
                {"accion": "abrir_app", "parametro": "chrome"}]})
        self.assertIn("hecho", resumen.lower())

    def test_si_una_accion_falla_sigue(self):
        def falso(accion, **kw):
            if accion["parametro"] == "chrome":
                raise RuntimeError("no")
            from modulos import cerebro
            cerebro._responder("Discord abierto.")

        with patch("modulos.cerebro.ejecutar_accion", side_effect=falso):
            resumen = ordenes.ejecutar({"nombre": "x", "acciones": [
                {"accion": "abrir_app", "parametro": "chrome"},
                {"accion": "abrir_app", "parametro": "discord"}]})
        self.assertIn("Discord abierto", resumen)


class GestionTests(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        self.ruta = Path(self.carpeta.name) / "ordenes.json"
        self._original = ordenes.ARCHIVO
        ordenes.ARCHIVO = self.ruta

    def tearDown(self):
        ordenes.ARCHIVO = self._original
        self.carpeta.cleanup()

    def test_listar_vacio(self):
        self.assertIn("ninguna orden", ordenes.listar())

    def test_listar_con_datos(self):
        self.ruta.write_text(json.dumps({
            "modo trabajo": {"nombre": "modo trabajo", "acciones": []},
        }), encoding="utf-8")
        self.assertIn("modo trabajo", ordenes.listar())

    def test_borrar(self):
        self.ruta.write_text(json.dumps({
            "modo trabajo": {"nombre": "modo trabajo", "acciones": []},
        }), encoding="utf-8")
        self.assertIn("borrada", ordenes.borrar("modo trabajo"))
        self.assertNotIn("modo trabajo", ordenes.listar())

    def test_borrar_inexistente(self):
        self.assertIn("No tengo", ordenes.borrar("fantasma"))

    def test_reparte_acciones(self):
        with patch.object(ordenes, "aprender", return_value="a") as aprender:
            self.assertEqual(ordenes.ejecutar_accion("crear_orden", "x"), "a")
            aprender.assert_called_once_with("x")
        with patch.object(ordenes, "listar", return_value="b"):
            self.assertEqual(ordenes.ejecutar_accion("listar_ordenes"), "b")
        with patch.object(ordenes, "borrar", return_value="c"):
            self.assertEqual(ordenes.ejecutar_accion("borrar_orden", "x"), "c")
        self.assertIsNone(ordenes.ejecutar_accion("volar"))


if __name__ == "__main__":
    unittest.main()
