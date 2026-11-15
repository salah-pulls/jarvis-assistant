"""Pruebas de abrir apps: AppsFolder, protocolos (steam://) y ejecutables."""
import unittest
from unittest.mock import patch

from modulos import acciones_sistema


class AbrirAppTests(unittest.TestCase):
    def test_uri_se_abre_con_su_protocolo(self):
        with patch.object(acciones_sistema.os, "startfile") as abrir:
            texto = acciones_sistema._abrir_app_id("steam://rungameid/105600", "Terraria")
        abrir.assert_called_once_with("steam://rungameid/105600")
        self.assertIn("Terraria", texto)

    def test_uri_aunque_el_tipo_diga_shell(self):
        # Get-StartApps devuelve URIs en los accesos .url de Steam sin marcar el tipo.
        with patch.object(acciones_sistema.os, "startfile") as abrir:
            acciones_sistema._abrir_app_id("com.epicgames.launcher://apps/Fortnite",
                                          "Fortnite", "shell")
        abrir.assert_called_once()

    def test_ejecutable_se_lanza_con_popen(self):
        with patch.object(acciones_sistema.subprocess, "Popen") as lanzar:
            acciones_sistema._abrir_app_id(r"C:\juegos\RocketLeague.exe", "Rocket League",
                                          "ruta")
        self.assertEqual(lanzar.call_args[0][0], [r"C:\juegos\RocketLeague.exe"])

    def test_app_normal_usa_appsfolder(self):
        with patch.object(acciones_sistema.subprocess, "Popen") as lanzar:
            acciones_sistema._abrir_app_id("{ABC}\\Chrome.exe", "Chrome")
        argumentos = lanzar.call_args[0][0]
        self.assertEqual(argumentos[0], "explorer.exe")
        self.assertIn("shell:AppsFolder", argumentos[1])


class BusquedaFlexibleTests(unittest.TestCase):
    APPS = {
        "rocketleague": {"nombre_real": "rocketleague", "app_id": r"C:\rl.exe", "tipo": "ruta"},
        "fortnite": {"nombre_real": "Fortnite", "app_id": "com.epicgames.launcher://x",
                     "tipo": "uri"},
    }

    def test_encuentra_con_espacio(self):
        with patch.object(acciones_sistema, "_cargar_apps", return_value=self.APPS), \
             patch.object(acciones_sistema, "_abrir_app_id", return_value="ok") as abrir:
            self.assertEqual(acciones_sistema.abrir_app("rocket league"), "ok")
        self.assertEqual(abrir.call_args[0][2], "ruta")

    def test_encuentra_exacto(self):
        with patch.object(acciones_sistema, "_cargar_apps", return_value=self.APPS), \
             patch.object(acciones_sistema, "_abrir_app_id", return_value="ok") as abrir:
            self.assertEqual(acciones_sistema.abrir_app("fortnite"), "ok")
        self.assertEqual(abrir.call_args[0][2], "uri")

    def test_no_inventa(self):
        with patch.object(acciones_sistema, "_cargar_apps", return_value=self.APPS):
            self.assertIn("no encuentro", acciones_sistema.abrir_app("photoshop").lower())


if __name__ == "__main__":
    unittest.main()
