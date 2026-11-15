"""Pruebas de cine (sin clave de TMDB y con TMDB simulado)."""
import os
import unittest
from unittest.mock import patch

from modulos import cine


class SinClaveTests(unittest.TestCase):
    def test_sin_clave(self):
        with patch.dict(os.environ, {"TMDB_API_KEY": ""}):
            self.assertFalse(cine.hay_tmdb())

    def test_cartelera_pide_clave(self):
        with patch.dict(os.environ, {"TMDB_API_KEY": ""}):
            self.assertIn("tmdb", cine.cartelera().lower())

    def test_recomendar_pide_clave(self):
        with patch.dict(os.environ, {"TMDB_API_KEY": ""}):
            self.assertIn("tmdb", cine.recomendar("comedia").lower())

    def test_sin_titulo(self):
        self.assertIn("qué película", cine.ficha("").lower())

    def test_wikipedia(self):
        with patch.dict(os.environ, {"TMDB_API_KEY": ""}), \
             patch.object(cine, "_wikipedia", return_value={"titulo": "El padrino",
                                                           "sinopsis": "Una familia."}):
            texto = cine.ficha("El padrino")
        self.assertIn("El padrino", texto)
        self.assertIn("Una familia", texto)


class ConClaveTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {"TMDB_API_KEY": "fake"})
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_ficha_con_nota_y_plataforma(self):
        busqueda = {"results": [{"id": 7, "title": "Dune", "release_date": "2021-10-22",
                                 "vote_average": 7.8, "overview": "Paul Atreides viaja."}]}
        with patch.object(cine, "_tmdb", side_effect=[busqueda, {"results": {"ES": {
                "flatrate": [{"provider_name": "Netflix"}]}}}]), \
             patch.object(cine, "hay_tmdb", return_value=True):
            texto = cine.ficha("Dune")
        self.assertIn("Dune", texto)
        self.assertIn("7.8", texto)
        self.assertIn("Netflix", texto)

    def test_cartelera(self):
        datos = {"results": [{"title": "Uno", "release_date": "2026-01-01"},
                             {"title": "Dos", "release_date": "2026-02-02"}]}
        with patch.object(cine, "_tmdb", return_value=datos), \
             patch.object(cine, "hay_tmdb", return_value=True):
            texto = cine.cartelera()
        self.assertIn("Uno", texto)
        self.assertIn("Dos", texto)


class CarteleraCineTests(unittest.TestCase):
    @staticmethod
    def _html():
        """Cartelera de prueba con las fechas de hoy y mañana (no depende del día real)."""
        from datetime import datetime, timedelta

        hoy = datetime.now()
        manana = hoy + timedelta(days=1)
        etiquetas = {0: "Hoy", 1: "Mañana"}
        fecha_hoy = hoy.strftime("%d/%m")
        fecha_manana = manana.strftime("%d/%m")
        return f"""
        <div id="main-cartellera"><div id="esquerra">
        <div class='cartellera'><div class='poster'><a title="Clayface"
        href='/pelicula/16232/clayface'><img alt="Clayface"></a></div>
        <div class='sessions'><a title="Clayface" href='/pelicula/16232/clayface'><h2>CLAYFACE</h2></a>
        <span class='up'>DIRECTOR</span> James Watkins<br/>
        <div class='box' class='clearfix'>
        <div class='box_dia'><div class='dia'><span class='dia'>{etiquetas[0]}<br/>{fecha_hoy}</span></div></div>
        <div class='box_projeccions'><div class='box_horaris'>
        <a href=''><div class='horari_pelicula'>21.15<div class='versio_pelicula'>DIGITAL</div></div></a>
        <a href=''><div class='horari_pelicula'>23.30<div class='versio_pelicula'>VOSE</div></div></a>
        </div></div>
        <div class='box_dia'><div class='dia'><span class='dia'>{etiquetas[1]}<br/>{fecha_manana}</span></div></div>
        <div class='box_projeccions'><div class='box_horaris'>
        <a href=''><div class='horari_pelicula'>18.00<div class='versio_pelicula'>DIGITAL</div></div></a>
        </div></div>
        </div></div></div>
        <div class='cartellera'><div class='poster'></div><div class='sessions'>
        <a href='/pelicula/1/x'><h2>HOPE</h2></a>
        <div class='box_dia'><div class='dia'><span class='dia'>{etiquetas[0]}<br/>{fecha_hoy}</span></div></div>
        <div class='box_projeccions'><div class='box_horaris'>
        <a href=''><div class='horari_pelicula'>22.20<div class='versio_pelicula'>DIGITAL</div></div></a>
        </div></div></div></div>
        </div></div>
        """

    def test_parsea_peliculas_y_dias(self):
        from datetime import datetime, timedelta

        html = self._html()
        hoy = datetime.now().strftime("%d/%m")
        manana = (datetime.now() + timedelta(days=1)).strftime("%d/%m")
        peliculas = cine._parsear_cartelera(html)
        self.assertEqual(len(peliculas), 2)
        self.assertEqual(peliculas[0]["titulo"], "CLAYFACE")
        self.assertEqual(peliculas[0]["dias"][hoy]["horas"], ["21:15", "23:30"])
        self.assertEqual(peliculas[0]["dias"][manana]["horas"], ["18:00"])

    def test_detecta_cine(self):
        self.assertEqual(cine._detectar_cine("qué ponen en el yelmo"), "yelmo")
        self.assertEqual(cine._detectar_cine("cartelera del ocine"), "ocine")
        self.assertEqual(cine._detectar_cine("y el magic?"), "magic")
        self.assertEqual(cine._detectar_cine("qué ponen hoy"), "yelmo")

    def test_detecta_dia(self):
        self.assertEqual(cine._fecha_objetivo("qué ponen hoy")[1], "hoy")
        self.assertEqual(cine._fecha_objetivo("y mañana?")[1], "mañana")
        self.assertEqual(cine._fecha_objetivo("pasado mañana")[1], "pasado mañana")

    def test_responde_pelicula_concreta(self):
        with patch.object(cine, "_html_cine", return_value=self._html()):
            texto = cine.cartelera_cine("a qué hora dan Clayface en el yelmo")
        self.assertIn("CLAYFACE", texto)
        self.assertIn("21:15", texto)

    def test_lista_cuando_no_hay_pelicula(self):
        with patch.object(cine, "_html_cine", return_value=self._html()):
            texto = cine.cartelera_cine("qué ponen hoy en el ocine")
        self.assertIn("HOPE", texto)
        self.assertIn("CLAYFACE", texto)


if __name__ == "__main__":
    unittest.main()
