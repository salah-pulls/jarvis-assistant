"""Pruebas del briefing: datos del día, texto de respaldo y redacción."""
import unittest
from datetime import datetime
from unittest.mock import patch

from modulos import briefing


DATOS = {
    "hora": "18:30",
    "dia": "viernes 13 de noviembre",
    "clima": {"temperatura": 19, "sensacion": 18, "descripcion": "nubes dispersas",
              "lluvia": 0, "calidad_aire": "aceptable"},
    "agenda": ["10:00 dentista", "17:30 gimnasio"],
    "recordatorios": [{"que": "sacar la basura", "cuando": "21:00"}],
    "bateria": {"porcentaje": 80, "cargando": True},
}

AHORA = datetime(2026, 11, 13, 18, 30)


class TextoRespaldoTests(unittest.TestCase):
    def test_incluye_hora_clima_y_agenda(self):
        texto = briefing.construir_texto(DATOS, ahora=AHORA)
        self.assertIn("Buenas tardes", texto)
        self.assertIn("19 grados", texto)
        self.assertIn("dentista", texto)
        self.assertIn("gimnasio", texto)
        self.assertIn("basura", texto)

    def test_sin_clima_avisa(self):
        datos = dict(DATOS, clima=None)
        texto = briefing.construir_texto(datos, ahora=AHORA)
        self.assertIn("No he podido mirar el tiempo", texto)

    def test_sin_agenda_lo_dice(self):
        datos = dict(DATOS, agenda=[])
        texto = briefing.construir_texto(datos, ahora=AHORA)
        self.assertIn("No tienes nada apuntado", texto)

    def test_no_habla_de_luna_ni_amanecer(self):
        texto = briefing.construir_texto(DATOS, ahora=AHORA).lower()
        for palabra in ("luna", "amane", "atardecer", "sol "):
            self.assertNotIn(palabra, texto)

    def test_saludo_segun_la_hora(self):
        self.assertIn("Buenos días",
                      briefing.construir_texto(DATOS, ahora=datetime(2026, 11, 13, 9, 0)))
        self.assertIn("Buenas noches",
                      briefing.construir_texto(DATOS, ahora=datetime(2026, 11, 13, 22, 0)))


class DatosDelDiaTests(unittest.TestCase):
    def test_mezcla_clima_agenda_y_recordatorios(self):
        with patch.object(briefing, "obtener_clima", return_value={
                "temperatura": 20, "sensacion_termica": 19, "descripcion": "sol",
                "humedad": 40, "calidad_aire": "buena", "fase_lunar": "llena",
                "ya_amanecio": True, "ya_atardecio": False, "amanecer": "07:00",
                "atardecer": "17:00"}), \
             patch.object(briefing.agenda, "planes_del_dia", return_value=["10:00 dentista"]), \
             patch.object(briefing.recordatorios, "pendientes",
                          return_value=[{"que": "basura", "cuando": "21:00"}]), \
             patch.object(briefing, "obtener_bateria", return_value={"porcentaje": 90,
                                                                     "cargando": False}):
            datos = briefing.datos_del_dia(ahora=AHORA)

        self.assertEqual(datos["agenda"], ["10:00 dentista"])
        self.assertEqual(datos["clima"]["temperatura"], 20)
        # La calidad del aire "buena" no debe molestar
        self.assertNotIn("calidad_aire", datos["clima"])
        self.assertEqual(datos["recordatorios"][0]["que"], "basura")

    def test_calidad_mala_si_aparece(self):
        with patch.object(briefing, "obtener_clima", return_value={
                "temperatura": 20, "sensacion_termica": 19, "descripcion": "sol",
                "calidad_aire": "mala"}), \
             patch.object(briefing.agenda, "planes_del_dia", return_value=[]), \
             patch.object(briefing.recordatorios, "pendientes", return_value=[]), \
             patch.object(briefing, "obtener_bateria", return_value=None):
            datos = briefing.datos_del_dia(ahora=AHORA)
        self.assertEqual(datos["clima"]["calidad_aire"], "mala")


class DarBriefingTests(unittest.TestCase):
    def test_usa_el_modelo_cuando_responde(self):
        dicho = []
        with patch.object(briefing, "datos_del_dia", return_value=DATOS), \
             patch("modulos.conversacion.redactar_briefing",
                   return_value="Buenas tardes, hace 19 grados y tienes dentista."), \
             patch.object(briefing, "decir", side_effect=dicho.append):
            briefing.dar_briefing()
        self.assertEqual(dicho, ["Buenas tardes, hace 19 grados y tienes dentista."])

    def test_cae_al_texto_de_respaldo(self):
        dicho = []
        with patch.object(briefing, "datos_del_dia", return_value=DATOS), \
             patch("modulos.conversacion.redactar_briefing", return_value=""), \
             patch.object(briefing, "decir", side_effect=dicho.append):
            briefing.dar_briefing()
        self.assertIn("19 grados", dicho[0])


if __name__ == "__main__":
    unittest.main()
