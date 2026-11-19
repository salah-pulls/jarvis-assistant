"""Pruebas del bot de Telegram (sin red ni token real)."""
import os
import unittest
from unittest.mock import patch

from modulos import cerebro, telegram


class TelegramTests(unittest.TestCase):
    def test_sin_configuracion(self):
        with patch.dict(os.environ, {"TELEGRAM_TOKEN": "", "TELEGRAM_CHAT_ID": ""}):
            self.assertFalse(telegram.configurado())
            self.assertFalse(telegram.enviar("hola"))

    def test_iniciar_sin_configuracion(self):
        with patch.dict(os.environ, {"TELEGRAM_TOKEN": "", "TELEGRAM_CHAT_ID": ""}):
            self.assertFalse(telegram.iniciar())

    def test_procesar_captura_la_respuesta(self):
        with patch.object(cerebro, "interpretar_orden",
                          return_value={"accion": "abrir_app", "parametro": "chrome"}), \
             patch.object(cerebro, "ejecutar_accion",
                          side_effect=lambda accion, **kw: cerebro.responder("Abriendo Chrome.")):
            self.assertEqual(telegram._procesar("abre chrome"), "Abriendo Chrome.")
        self.assertIsNone(cerebro._responder)

    def test_procesar_ignorar_conversa(self):        # Por Telegram todo va dirigido a Jarvis: si el cerebro dice "ignorar", se charla.
        with patch.object(cerebro, "interpretar_orden",
                          return_value={"accion": "ignorar", "parametro": ""}), \
             patch.object(cerebro, "ejecutar_accion", return_value="ignorar"), \
             patch("modulos.conversacion.responder_pregunta",
                   return_value="Claro, cuéntame más."):
            self.assertEqual(telegram._procesar("me aburro"), "Claro, cuéntame más.")

    def test_procesar_sin_respuesta_avisa(self):
        # Si además la conversación falla, al menos dice algo útil.
        with patch.object(cerebro, "interpretar_orden",
                          return_value={"accion": "ignorar", "parametro": ""}), \
             patch.object(cerebro, "ejecutar_accion", return_value="ignorar"), \
             patch("modulos.conversacion.responder_pregunta", return_value=""):
            self.assertIn("no te he entendido", telegram._procesar("bla").lower())

    def test_procesar_accion_muda(self):
        # Una acción que se ejecuta pero no dice nada: "Hecho."
        with patch.object(cerebro, "interpretar_orden",
                          return_value={"accion": "abrir_app", "parametro": "x"}), \
             patch.object(cerebro, "ejecutar_accion", return_value=None):
            self.assertEqual(telegram._procesar("abre x"), "Hecho.")

    def test_saludos(self):
        self.assertTrue(telegram._es_saludo("hola"))
        self.assertTrue(telegram._es_saludo("Buenas tardes!"))
        self.assertFalse(telegram._es_saludo("abre chrome"))

    def test_capturas(self):
        self.assertTrue(telegram._es_captura("haz una captura"))
        self.assertTrue(telegram._es_captura("Captura de pantalla"))
        self.assertFalse(telegram._es_captura("abre chrome"))

    def test_enviar_foto_sin_configuracion(self):
        with patch.dict(os.environ, {"TELEGRAM_TOKEN": "", "TELEGRAM_CHAT_ID": ""}):
            self.assertFalse(telegram.enviar_foto("no_existe.png"))

    def test_mensaje_viejo_se_ignora(self):
        import time as _time
        ahora = int(_time.time())
        self.assertFalse(telegram._es_viejo({"date": ahora}))
        self.assertTrue(telegram._es_viejo({"date": ahora - 3600}))
        self.assertFalse(telegram._es_viejo({}))

    def test_no_deja_el_hook_puesto(self):
        with patch.object(cerebro, "interpretar_orden", return_value={"accion": "ignorar"}), \
             patch.object(cerebro, "ejecutar_accion", side_effect=RuntimeError("boom")):
            self.assertIn("fallado", telegram._procesar("x"))
        self.assertIsNone(cerebro._responder)

    def test_apagar_desde_telegram_pide_salida(self):
        telegram.cancelar_salida()
        with patch.object(cerebro, "interpretar_orden",
                          return_value={"accion": "apagar_asistente", "parametro": ""}), \
             patch.object(cerebro, "ejecutar_accion", return_value="salir"):
            respuesta = telegram._procesar("apágate")
        self.assertTrue(telegram.salida_pedida())
        self.assertIn("apagando", respuesta.lower())
        telegram.cancelar_salida()
        self.assertFalse(telegram.salida_pedida())


class _RespuestaFalsa:
    def __init__(self, status=200, datos=None, contenido=b""):
        self.status_code = status
        self._datos = datos or {}
        self.content = contenido
        self.text = ""

    def json(self):
        return self._datos


class NotasDeVozTests(unittest.TestCase):
    def test_transcribe_con_groq(self):
        with patch.dict(os.environ, {"GROQ_API_KEY": "fake"}), \
             patch.object(telegram.requests, "post",
                          return_value=_RespuestaFalsa(datos={"text": " hola qué tal "})):
            self.assertEqual(telegram._transcribir_audio(b"ogg"), "hola qué tal")

    def test_sin_clave_no_transcribe(self):
        with patch.dict(os.environ, {"GROQ_API_KEY": ""}):
            self.assertEqual(telegram._transcribir_audio(b"ogg"), "")

    def test_descarga_archivo(self):
        def falso_get(url, **kw):
            if "getFile" in url:
                return _RespuestaFalsa(datos={"result": {"file_path": "voice/a.ogg"}})
            return _RespuestaFalsa(contenido=b"datos-audio")

        with patch.dict(os.environ, {"TELEGRAM_TOKEN": "t", "TELEGRAM_CHAT_ID": "1"}), \
             patch.object(telegram.requests, "get", side_effect=falso_get):
            self.assertEqual(telegram._descargar_archivo("abc"), b"datos-audio")

    def test_pregunta_por_ventanas(self):
        self.assertTrue(telegram._es_ventanas("¿qué tengo abierto?"))
        self.assertTrue(telegram._es_ventanas("qué aplicaciones tengo abiertas"))
        self.assertFalse(telegram._es_ventanas("abre chrome"))

    def test_procesar_ventanas_sin_cerebro(self):
        """"¿qué tengo abierto?" se contesta al momento, sin llamar a Groq."""
        with patch.object(telegram, "_es_ventanas", return_value=True), \
             patch("modulos.control.listar_ventanas", return_value="Tienes 2 ventanas."), \
             patch.object(cerebro, "interpretar_orden",
                          side_effect=AssertionError("no debería llamar al cerebro")):
            self.assertEqual(telegram._procesar("qué tengo abierto"), "Tienes 2 ventanas.")


if __name__ == "__main__":
    unittest.main()
