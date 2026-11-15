"""Pruebas del lector de lanzadores (Steam y Epic) con archivos de ejemplo."""
import unittest
from pathlib import Path

from modulos import launchers

ACF = """
"AppState"
{
	"appid"		"105600"
	"name"		"Terraria"
	"StateFlags"		"4"
	"installdir"		"Terraria"
}
"""

ACF_NO_INSTALADO = """
"AppState"
{
	"appid"		"999"
	"name"		"Juego a medias"
	"StateFlags"		"2"
	"installdir"		"Medias"
}
"""

ITEM = """{
  "DisplayName": "Fortnite",
  "AppName": "Fortnite",
  "InstallLocation": "C:\\\\Program Files\\\\Epic Games\\\\Fortnite",
  "LaunchExecutable": "FortniteGame/Binaries/Win64/FortniteBootstrapper.exe"
}"""

ITEM_SIN_EXE = """{
  "DisplayName": "Contenido de Fortnite",
  "AppName": "aa31f9e94e844b299ca757d1d0b97a09",
  "InstallLocation": "C:\\\\Program Files\\\\Epic Games\\\\Fortnite",
  "LaunchExecutable": ""
}"""


class LecturaTests(unittest.TestCase):
    def setUp(self):
        self.archivos = []

    def tearDown(self):
        for ruta in self.archivos:
            Path(ruta).unlink(missing_ok=True)

    def _escribir(self, nombre, contenido):
        ruta = Path(nombre).resolve()
        ruta.write_text(contenido, encoding="utf-8")
        self.archivos.append(ruta)
        return ruta

    def test_lee_acf_instalado(self):
        ruta = self._escribir("_appmanifest_test.acf", ACF)
        info = launchers.leer_acf(ruta)
        self.assertEqual(info["nombre"], "Terraria")
        self.assertEqual(info["appid"], "105600")
        self.assertTrue(info["instalado"])

    def test_juego_no_instalado_se_salta(self):
        archivos = [self._escribir("_a_ok.acf", ACF),
                    self._escribir("_a_no.acf", ACF_NO_INSTALADO)]
        juegos = launchers._juegos_de_archivos(archivos)
        self.assertEqual([j["nombre"] for j in juegos], ["Terraria"])
        self.assertEqual(juegos[0]["destino"], "steam://rungameid/105600")

    def test_lee_item_de_epic(self):
        ruta = self._escribir("_item_test.item", ITEM)
        info = launchers.leer_item(ruta)
        self.assertEqual(info["nombre"], "Fortnite")
        self.assertEqual(info["appname"], "Fortnite")
        self.assertTrue(info["ejecutable"].startswith("FortniteGame"))

    def test_epic_sin_ejecutable_se_salta(self):
        archivos = [self._escribir("_e_fort.item", ITEM),
                    self._escribir("_e_dlc.item", ITEM_SIN_EXE)]
        juegos = launchers._juegos_de_items(archivos)
        self.assertEqual([j["nombre"] for j in juegos], ["Fortnite"])
        self.assertTrue(juegos[0]["destino"].startswith("com.epicgames.launcher://apps/Fortnite"))

    def test_sin_duplicados(self):
        archivos = [self._escribir("_d1.item", ITEM), self._escribir("_d2.item", ITEM)]
        self.assertEqual(len(launchers._juegos_de_items(archivos)), 1)


class SistemaTests(unittest.TestCase):
    def test_detecta_steam_o_epic(self):
        detectados = launchers.lanzadores_detectados()
        self.assertIn("Steam", detectados)
        self.assertIn("Epic", detectados)

    def test_hay_juegos(self):
        juegos = launchers.juegos()
        self.assertGreater(len(juegos), 0)
        for juego in juegos:
            self.assertIn(juego["tipo"], ("uri", "ruta"))
            self.assertTrue(juego["destino"])


if __name__ == "__main__":
    unittest.main()
