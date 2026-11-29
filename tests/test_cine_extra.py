"""Pruebas de series y "dónde ver" (TMDB simulado)."""
import unittest
from unittest.mock import patch

from modulos import cine

BUSQUEDA_SERIE = {"results": [{
    "id": 111, "name": "Severance", "first_air_date": "2022-02-18",
    "vote_average": 8.4, "number_of_seasons": 2,
    "overview": "Unos empleados separan sus recuerdos del trabajo y de su vida personal.",
}]}

BUSQUEDA_PELI = {"results": [{
    "id": 222, "title": "Dune", "release_date": "2021-09-15",
    "vote_average": 7.9, "overview": "Paul Atreides viaja a Arrakis.",
}]}

PROVEEDORES = {"results": {"ES": {"flatrate": [{"provider_name": "Max"},
                                              {"provider_name": "Movistar Plus+"}],
                                  "rent": [{"provider_name": "Apple TV"}]}}}


class FichaSerieTests(unittest.TestCase):
    def _tmdb(self, ruta, **kw):
        if ruta.startswith("/search/tv"):
            return BUSQUEDA_SERIE
        if ruta.endswith("/watch/providers"):
            return PROVEEDORES
        return None

    def test_ficha_con_plataformas(self):
        with patch.object(cine, "hay_tmdb", return_value=True), \
             patch.object(cine, "_tmdb", side_effect=self._tmdb):
            texto = cine.ficha_serie("Severance")
        self.assertIn("Severance", texto)
        self.assertIn("2022", texto)
        self.assertIn("2 temporadas", texto)
        self.assertIn("Max", texto)

    def test_ficha_sin_plataformas(self):
        with patch.object(cine, "hay_tmdb", return_value=True), \
             patch.object(cine, "_tmdb", side_effect=self._tmdb):
            texto = cine.ficha_serie("Severance", con_plataformas=False)
        self.assertNotIn("Se puede ver", texto)

    def test_sin_clave_usa_wikipedia(self):
        with patch.object(cine, "hay_tmdb", return_value=False), \
             patch.object(cine, "_wikipedia",
                          return_value={"titulo": "Severance", "sinopsis": "Una serie."}):
            texto = cine.ficha_serie("Severance")
        self.assertIn("Una serie", texto)

    def test_serie_que_no_existe(self):
        with patch.object(cine, "hay_tmdb", return_value=True), \
             patch.object(cine, "_tmdb", return_value={"results": []}), \
             patch.object(cine, "_wikipedia", return_value=None):
            self.assertIn("No encuentro", cine.ficha_serie("Inventada"))

    def test_sin_titulo(self):
        self.assertIn("¿De qué serie", cine.ficha_serie(""))


class DondeVerTests(unittest.TestCase):
    def test_pelicula(self):
        def falso(ruta, **kw):
            if ruta.startswith("/search/movie"):
                return BUSQUEDA_PELI
            if ruta.startswith("/movie/") and ruta.endswith("/watch/providers"):
                return PROVEEDORES
            return {"results": []}

        with patch.object(cine, "hay_tmdb", return_value=True), \
             patch.object(cine, "_tmdb", side_effect=falso):
            texto = cine.donde_puedo_ver("Dune")
        self.assertIn("película", texto)
        self.assertIn("Max", texto)

    def test_serie(self):
        def falso(ruta, **kw):
            if ruta.startswith("/search/tv"):
                return BUSQUEDA_SERIE
            if ruta.startswith("/tv/") and ruta.endswith("/watch/providers"):
                return PROVEEDORES
            return {"results": []}

        with patch.object(cine, "hay_tmdb", return_value=True), \
             patch.object(cine, "_tmdb", side_effect=falso):
            texto = cine.donde_puedo_ver("Severance")
        self.assertIn("serie", texto)
        self.assertIn("Max", texto)

    def test_no_esta_en_ninguna(self):
        def falso(ruta, **kw):
            if ruta.startswith("/search/movie"):
                return BUSQUEDA_PELI
            return {"results": {}}

        with patch.object(cine, "hay_tmdb", return_value=True), \
             patch.object(cine, "_tmdb", side_effect=falso):
            texto = cine.donde_puedo_ver("Dune")
        self.assertIn("no está en ninguna plataforma", texto)

    def test_sin_clave_lo_explica(self):
        with patch.object(cine, "hay_tmdb", return_value=False):
            self.assertIn("TMDB", cine.donde_puedo_ver("Dune"))

    def test_sin_titulo(self):
        self.assertIn("¿De qué", cine.donde_puedo_ver(""))

    def test_no_encuentra_nada(self):
        with patch.object(cine, "hay_tmdb", return_value=True), \
             patch.object(cine, "_tmdb", return_value={"results": []}):
            self.assertIn("No encuentro", cine.donde_puedo_ver("Inventada"))


class PlataformasTests(unittest.TestCase):
    def test_donde_ver_devuelve_nombres(self):
        with patch.object(cine, "hay_tmdb", return_value=True), \
             patch.object(cine, "_tmdb", return_value=PROVEEDORES):
            self.assertEqual(cine.donde_ver(222), ["Max", "Movistar Plus+", "Apple TV"])

    def test_sin_clave_lista_vacia(self):
        with patch.object(cine, "hay_tmdb", return_value=False):
            self.assertEqual(cine.donde_ver(222), [])


if __name__ == "__main__":
    unittest.main()
