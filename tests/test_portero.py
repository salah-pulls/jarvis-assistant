"""Pruebas del portero (arrancar Jarvis desde Telegram) y del Wake-on-LAN."""
import os
import unittest
from pathlib import Path
from unittest.mock import patch

from herramientas import portero, wol


class PorteroTests(unittest.TestCase):
    def test_solo_mensajes_del_dueno(self):
        actualizaciones = [
            {"update_id": 1, "message": {"chat": {"id": 7746139748}, "text": "hola"}},
            {"update_id": 2, "message": {"chat": {"id": 999}, "text": "intruso"}},
            {"update_id": 3, "message": {"chat": {"id": 7746139748}, "text": "  "}},
            {"update_id": 4, "message": {"chat": {"id": 7746139748}, "text": "jarvis"}},
        ]
        textos = portero.mensajes_para_arrancar(actualizaciones, "7746139748")
        self.assertEqual([t for _, t in textos], ["hola", "jarvis"])

    def test_lista_vacia(self):
        self.assertEqual(portero.mensajes_para_arrancar([], "1"), [])
        self.assertEqual(portero.mensajes_para_arrancar(None, "1"), [])

    def test_arranca_con_python(self):
        with patch.object(portero.subprocess, "Popen") as lanzar:
            self.assertTrue(portero.arrancar_jarvis())
            argumentos = lanzar.call_args[0][0]
        self.assertTrue(any("main.py" in str(a) for a in argumentos))

    def test_enviar_sin_configuracion(self):
        with patch.dict(os.environ, {"TELEGRAM_TOKEN": "", "TELEGRAM_CHAT_ID": ""}):
            self.assertFalse(portero.enviar("hola"))

    def test_segundo_portero_no_arranca(self):
        portero.ya_hay_portero()                      # el primero se queda con el mutex
        self.assertTrue(portero.ya_hay_portero())     # el segundo se da cuenta

    def test_jarvis_colgado_por_latido_viejo(self):
        import time as _time
        with patch.object(portero, "_latido", return_value=_time.time() - 3600):
            self.assertTrue(portero.jarvis_colgado())

    def test_jarvis_no_colgado_si_latido_reciente(self):
        import time as _time
        with patch.object(portero, "_latido", return_value=_time.time() - 10):
            self.assertFalse(portero.jarvis_colgado())

    def test_sin_latido_no_se_considera_colgado(self):
        with patch.object(portero, "_latido", return_value=0.0):
            self.assertFalse(portero.jarvis_colgado())

    def test_cierre_limpio_reciente(self):
        import time as _time
        ruta = Path("_cerrado_prueba.txt")
        ruta.write_text(str(int(_time.time())), encoding="utf-8")
        try:
            self.assertTrue(portero.cerrado_limpiamente(ruta=ruta))
        finally:
            ruta.unlink(missing_ok=True)

    def test_cierre_limpio_viejo(self):
        import time as _time
        ruta = Path("_cerrado_prueba.txt")
        ruta.write_text(str(int(_time.time()) - 3600), encoding="utf-8")
        try:
            self.assertFalse(portero.cerrado_limpiamente(ruta=ruta))
        finally:
            ruta.unlink(missing_ok=True)

    def test_sin_marca_de_cierre(self):
        self.assertFalse(portero.cerrado_limpiamente(ruta=Path("_no_existe.txt")))

    def test_no_reinicia_recien_arrancado(self):
        ahora = 1000.0
        self.assertFalse(portero.puede_reiniciar_por_colgado(
            ahora, ultimo_arranque=ahora - 10, ultimo_reinicio=0, latido=ahora - 9999))

    def test_no_reinicia_dentro_del_enfriamiento(self):
        ahora = 10000.0
        self.assertFalse(portero.puede_reiniciar_por_colgado(
            ahora, ultimo_arranque=ahora - 1000, ultimo_reinicio=ahora - 60,
            latido=ahora - 5000))

    def test_no_reinicia_sin_latido(self):
        ahora = 10000.0
        self.assertFalse(portero.puede_reiniciar_por_colgado(
            ahora, ultimo_arranque=0, ultimo_reinicio=0, latido=0))

    def test_reinicia_si_de_verdad_esta_colgado(self):
        ahora = 10000.0
        self.assertTrue(portero.puede_reiniciar_por_colgado(
            ahora, ultimo_arranque=ahora - 1000, ultimo_reinicio=ahora - 2000,
            latido=ahora - 900))

    def test_no_reinicia_si_el_latido_es_reciente(self):
        ahora = 10000.0
        self.assertFalse(portero.puede_reiniciar_por_colgado(
            ahora, ultimo_arranque=ahora - 1000, ultimo_reinicio=ahora - 2000,
            latido=ahora - 30))


class WakeOnLanTests(unittest.TestCase):
    def test_paquete_magico(self):
        datos = wol.paquete("40-A8-F0-CA-03-83")
        self.assertEqual(len(datos), 6 + 6 * 16)
        self.assertEqual(datos[:6], b"\xff" * 6)
        self.assertEqual(datos[6:12], bytes.fromhex("40A8F0CA0383"))
        self.assertEqual(datos[6:12], datos[-6:])

    def test_mac_invalida(self):
        with self.assertRaises(ValueError):
            wol.paquete("no-es-una-mac")

    def test_datos_equipo(self):
        info = wol.datos_equipo()
        self.assertEqual(info["mac"], wol.MAC)


if __name__ == "__main__":
    unittest.main()
