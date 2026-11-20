"""Pruebas de Wake-on-LAN y de copias de seguridad (sin tocar red ni USB)."""
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import herramientas.restaurar_copia as restaurar_copia
import herramientas.wol as wol


class PaqueteTests(unittest.TestCase):
    def test_paquete_magico(self):
        datos = wol.paquete("40-A8-F0-CA-03-83")
        self.assertEqual(len(datos), 6 + 6 * 16)
        self.assertEqual(datos[:6], b"\xff" * 6)
        self.assertEqual(datos[6:12], bytes.fromhex("40A8F0CA0383"))

    def test_acepta_dos_puntos_y_puntos(self):
        esperado = wol.paquete("40-A8-F0-CA-03-83")
        self.assertEqual(wol.paquete("40:A8:F0:CA:03:83"), esperado)
        self.assertEqual(wol.paquete("40.A8.F0.CA.03.83"), esperado)

    def test_mac_mala(self):
        with self.assertRaises(ValueError):
            wol.paquete("no-es-una-mac")


class EnviarTests(unittest.TestCase):
    @staticmethod
    def _socket_falso():
        sock = MagicMock()
        sock.__enter__.return_value = sock  # el with devuelve el mismo objeto
        return sock

    def test_envia_varias_veces(self):
        sock = self._socket_falso()
        with patch.object(wol.socket, "socket", return_value=sock), \
             patch.object(wol.time, "sleep"):
            enviados = wol.enviar("40-A8-F0-CA-03-83", ip="192.168.1.255", veces=2)
        self.assertEqual(enviados, 2)
        self.assertEqual(sock.sendto.call_count, 2)

    def test_si_falla_el_envio_no_peta(self):
        sock = self._socket_falso()
        sock.sendto.side_effect = OSError("sin red")
        with patch.object(wol.socket, "socket", return_value=sock), \
             patch.object(wol.time, "sleep"):
            self.assertEqual(wol.enviar(veces=1), 0)

    def test_datos_equipo_devuelve_mac(self):
        info = wol.datos_equipo()
        self.assertEqual(info["mac"], wol.MAC)
        self.assertIn("ip", info)


class CopiasTests(unittest.TestCase):
    def test_lista_ordenada_de_mas_nueva_a_mas_vieja(self):
        with tempfile.TemporaryDirectory() as carpeta:
            destino = Path(carpeta)
            for nombre in ("JarvisAssistant_2026-01-01_1200.zip",
                           "JarvisAssistant_2026-02-01_1200.zip", "otro.zip"):
                (destino / nombre).write_bytes(b"x")
            copias = restaurar_copia.copias_disponibles(destino)
        self.assertEqual(len(copias), 2)
        self.assertIn("2026-02-01", copias[0].name)

    def test_carpeta_inexistente(self):
        self.assertEqual(
            restaurar_copia.copias_disponibles(Path("Z:/no/existe")), [])

    def test_ruta_segura(self):
        with tempfile.TemporaryDirectory() as carpeta:
            destino = Path(carpeta)
            self.assertTrue(restaurar_copia._ruta_segura(destino, "datos/x.json"))
            self.assertFalse(restaurar_copia._ruta_segura(destino, "../fuera.txt"))
            self.assertFalse(restaurar_copia._ruta_segura(destino, "C:/Windows/x"))

    def test_restaurar_zip_bueno(self):
        with tempfile.TemporaryDirectory() as carpeta:
            origen = Path(carpeta) / "JarvisAssistant_x.zip"
            with zipfile.ZipFile(origen, "w") as paquete:
                paquete.writestr("main.py", "print('hola')")
                paquete.writestr("datos/README.md", "# datos")
            destino = Path(carpeta) / "restaurado"
            with patch("builtins.print"):
                self.assertTrue(restaurar_copia.restaurar(origen, destino))
            self.assertTrue((destino / "main.py").exists())
            self.assertTrue((destino / "datos" / "README.md").exists())

    def test_restaurar_ignora_rutas_peligrosas(self):
        with tempfile.TemporaryDirectory() as carpeta:
            origen = Path(carpeta) / "malo.zip"
            with zipfile.ZipFile(origen, "w") as paquete:
                paquete.writestr("../../malo.txt", "x")
                paquete.writestr("bueno.txt", "ok")
            destino = Path(carpeta) / "destino"
            with patch("builtins.print"):
                self.assertTrue(restaurar_copia.restaurar(origen, destino))
            self.assertTrue((destino / "bueno.txt").exists())
            self.assertFalse((Path(carpeta).parent / "malo.txt").exists())

    def test_archivo_que_no_es_zip(self):
        with tempfile.TemporaryDirectory() as carpeta:
            falso = Path(carpeta) / "JarvisAssistant_x.zip"
            falso.write_bytes(b"no soy un zip")
            with patch("builtins.print"):
                self.assertFalse(
                    restaurar_copia.restaurar(falso, Path(carpeta) / "destino"))

    def test_zip_que_no_existe(self):
        with patch("builtins.print"):
            self.assertFalse(
                restaurar_copia.restaurar(Path("Z:/nada.zip"), Path("Z:/destino")))


if __name__ == "__main__":
    unittest.main()
