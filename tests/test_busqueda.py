"""Pruebas de la búsqueda web (parseo de Bing y Google News, sin red)."""
import unittest
from unittest.mock import patch

from modulos import busqueda


class _Respuesta:
    def __init__(self, texto=""):
        self.text = texto
        self.status_code = 200

    def json(self):
        return {}


XML_BING = """<rss><channel>
<item><title>Precio del Bitcoin hoy</title><link>https://ejemplo.com/1</link>
<description>El bitcoin sube un 3% &amp; marca m&aacute;ximo.</description></item>
<item><title>Otra noticia</title><link>https://ejemplo.com/2</link>
<description>Resumen dos</description></item>
</channel></rss>"""

XML_NEWS = """<rss><channel>
<item><title>Titular de hoy - El País</title><link>https://ejemplo.com/n</link>
<source>El País</source></item>
</channel></rss>"""


class BusquedaTests(unittest.TestCase):
    def test_parsea_bing(self):
        with patch.object(busqueda.requests, "get", return_value=_Respuesta(XML_BING)):
            resultados = busqueda.buscar_bing("bitcoin", limite=2)
        self.assertEqual(len(resultados), 2)
        self.assertEqual(resultados[0]["titulo"], "Precio del Bitcoin hoy")
        self.assertIn("máximo", resultados[0]["resumen"])
        self.assertEqual(resultados[0]["fuente"], "Bing")

    def test_parsea_google_news(self):
        with patch.object(busqueda.requests, "get", return_value=_Respuesta(XML_NEWS)):
            resultados = busqueda.buscar_noticias("hoy", limite=1)
        self.assertEqual(resultados[0]["fuente"], "El País")

    def test_sin_resultados_devuelve_lista_vacia(self):
        with patch.object(busqueda.requests, "get", return_value=_Respuesta("<rss></rss>")):
            self.assertEqual(busqueda.buscar_bing("nada"), [])

    def test_contexto_para_el_prompt(self):
        texto = busqueda.contexto([{"titulo": "Uno", "resumen": "Resumen", "fuente": "Bing"}])
        self.assertIn("1. Uno", texto)
        self.assertIn("Bing", texto)

    def test_que_es_actualidad(self):
        self.assertTrue(busqueda.es_pregunta_de_actualidad("precio del bitcoin hoy"))
        self.assertTrue(busqueda.es_pregunta_de_actualidad("quién es Pedro Sánchez"))
        self.assertFalse(busqueda.es_pregunta_de_actualidad("cuéntame un chiste"))


if __name__ == "__main__":
    unittest.main()
