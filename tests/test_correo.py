"""Pruebas del correo (IMAP simulado, sin conectar a ningún servidor)."""
import unittest
from unittest.mock import MagicMock, patch

from modulos import correo

CABECERAS = [
    (b"From: Ana Perez <ana@ejemplo.com>\r\nSubject: Factura de marzo\r\n"
     b"Date: Mon, 01 Mar 2027 10:30:00 +0100\r\n\r\n"),
    (b"From: Banco <avisos@banco.com>\r\nSubject: Movimiento en tu cuenta\r\n"
     b"Date: Mon, 01 Mar 2027 11:00:00 +0100\r\n\r\n"),
    (b"From: Newsletter <news@tienda.com>\r\nSubject: Ofertas de la semana\r\n"
     b"Date: Mon, 01 Mar 2027 12:00:00 +0100\r\n\r\n"),
]


class _IMAPFalso:
    def __init__(self, ids=(b"1", b"2", b"3"), cabeceras=None):
        self.ids = ids
        self.cabeceras = cabeceras or CABECERAS
        self.leidas = False
        self.buscado = None

    def login(self, usuario, clave):
        return "OK", [b"ok"]

    def select(self, carpeta, readonly=True):
        self.leidas = readonly
        return "OK", [b"1"]

    def search(self, *args):
        if len(args) >= 3:  # búsqueda por campo
            self.buscado = args
            return "OK", [b"1"] if b"1" in self.ids else [b""]
        if self.ids == (b"1", b"2", b"3"):
            return "OK", [b" ".join(self.ids)]
        return "OK", [b""]

    def fetch(self, identificador, consulta):
        indice = int(identificador) - 1
        if indice >= len(self.cabeceras):
            return "OK", [None]
        return "OK", [(b"1 (BODY[HEADER]", self.cabeceras[indice])]

    def logout(self):
        return "BYE", [b""]


def _configurado():
    return patch.dict("os.environ", {"EMAIL_DIRECCION": "yo@ejemplo.com",
                                     "EMAIL_APP_PASSWORD": "abcd efgh ijkl mnop"})


class ConfiguracionTests(unittest.TestCase):
    def test_sin_claves_no_esta_configurado(self):
        with patch.dict("os.environ", {"EMAIL_DIRECCION": "", "EMAIL_APP_PASSWORD": ""}):
            self.assertFalse(correo.configurado())

    def test_con_claves(self):
        with _configurado():
            self.assertTrue(correo.configurado())

    def test_la_clave_quita_espacios(self):
        with _configurado():
            self.assertEqual(correo.clave(), "abcdefghijklmnop")

    def test_sin_configurar_avisa(self):
        with patch.dict("os.environ", {"EMAIL_DIRECCION": "", "EMAIL_APP_PASSWORD": ""}):
            self.assertIn("no está configurado", correo.resumen())
            self.assertEqual(correo.no_leidos(), [])


class LeerTests(unittest.TestCase):
    def test_resumen_con_importantes(self):
        falso = _IMAPFalso()
        with _configurado(), \
             patch.object(correo, "imaplib") as imap:
            imap.IMAP4_SSL.return_value = falso
            texto = correo.resumen()
        self.assertIn("3 correos sin leer", texto)
        self.assertIn("Ana Perez", texto)
        self.assertIn("Factura de marzo", texto)
        self.assertIn("Importantes", texto)
        # La bandeja se abre en solo lectura: no se marca nada como leído
        self.assertTrue(falso.leidas)

    def test_no_leidos_estructura(self):
        falso = _IMAPFalso()
        with _configurado(), patch.object(correo, "imaplib") as imap:
            imap.IMAP4_SSL.return_value = falso
            correos = correo.no_leidos()
        self.assertEqual(len(correos), 3)
        # Los devuelve del más reciente al más antiguo.
        self.assertEqual(correos[0]["de"], "Newsletter")
        ana = next(c for c in correos if "Ana" in c["de"])
        self.assertEqual(ana["asunto"], "Factura de marzo")
        self.assertTrue(ana["importante"])  # "factura"

    def test_newsletter_no_es_importante(self):
        with _configurado(), patch.object(correo, "imaplib") as imap:
            imap.IMAP4_SSL.return_value = _IMAPFalso()
            correos = correo.no_leidos()
        boletin = next(c for c in correos if "Ofertas" in c["asunto"])
        self.assertFalse(boletin["importante"])

    def test_bandeja_vacia(self):
        with _configurado(), patch.object(correo, "imaplib") as imap:
            imap.IMAP4_SSL.return_value = _IMAPFalso(ids=())
            self.assertIn("ningún correo", correo.resumen())

    def test_si_falla_la_conexion(self):
        with _configurado(), patch.object(correo, "imaplib") as imap:
            imap.IMAP4_SSL.side_effect = OSError("sin red")
            self.assertEqual(correo.no_leidos(), [])

    def test_siempre_cierra_sesion(self):
        falso = _IMAPFalso()
        with _configurado(), patch.object(correo, "imaplib") as imap:
            imap.IMAP4_SSL.return_value = falso
            correo.no_leidos()
        self.assertTrue(falso.leidas)


class UtilidadesTests(unittest.TestCase):
    def test_decodifica_tildes(self):
        # "Factura de marzo" en base64 con cabecera MIME
        self.assertEqual(correo._decodificar("=?UTF-8?B?RmFjdHVyYSBkZSBtYXJ6bw==?="),
                         "Factura de marzo")

    def test_normaliza_acentos_descompuestos(self):
        # 'Facturá' con la tilde suelta se compone en un solo carácter
        self.assertEqual(correo._decodificar("=?UTF-8?B?RmFjdHVyYcyB?="), "Facturá")

    def test_remitente_sin_nombre(self):
        self.assertEqual(correo._remitente("ana@ejemplo.com"), "ana@ejemplo.com")

    def test_remitente_con_nombre(self):
        self.assertEqual(correo._remitente('"Ana Pérez" <ana@x.com>'), "Ana Pérez")

    def test_importante_por_vip(self):
        with patch.object(correo.settings, "CORREO_VIP", ("jefe@empresa.com",)):
            self.assertTrue(correo._importante("Jefe <jefe@empresa.com>", "hola"))
            self.assertFalse(correo._importante("Tienda", "hola"))

    def test_importante_por_asunto(self):
        self.assertTrue(correo._importante("X <x@x.com>", "Tu factura de luz"))
        self.assertFalse(correo._importante("X <x@x.com>", "Feliz cumpleaños"))

    def test_linea_para_briefing(self):
        with _configurado(), patch.object(correo, "_cuantos_sin_leer", return_value=3):
            self.assertEqual(correo.linea_para_briefing(), "3 correos sin leer")

    def test_linea_para_briefing_sin_correos(self):
        with _configurado(), patch.object(correo, "_cuantos_sin_leer", return_value=0):
            self.assertEqual(correo.linea_para_briefing(), "")


class BuscarTests(unittest.TestCase):
    def test_busqueda(self):
        falso = _IMAPFalso()
        with _configurado(), patch.object(correo, "imaplib") as imap:
            imap.IMAP4_SSL.return_value = falso
            texto = correo.buscar("factura")
        self.assertIn("Encontrados", texto)
        self.assertIn("Factura de marzo", texto)

    def test_sin_texto(self):
        with _configurado():
            self.assertIn("¿Qué correo", correo.buscar(""))

    def test_sin_configurar(self):
        with patch.dict("os.environ", {"EMAIL_DIRECCION": "", "EMAIL_APP_PASSWORD": ""}):
            self.assertIn("no está configurado", correo.buscar("factura"))

    def test_reparte_acciones(self):
        with patch.object(correo, "resumen", return_value="a"):
            self.assertEqual(correo.ejecutar("correos"), "a")
        with patch.object(correo, "buscar", return_value="b"):
            self.assertEqual(correo.ejecutar("buscar_correo", "x"), "b")
        self.assertEqual(correo.ejecutar("volar"), "")


if __name__ == "__main__":
    unittest.main()
