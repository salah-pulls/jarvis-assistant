"""Pruebas de la accesibilidad (botones por nombre) con controles falsos."""
import unittest
from unittest.mock import patch

from modulos import accesibilidad


class _Control:
    def __init__(self, nombre, tipo="ButtonControl", hijos=(), falla_invoke=False):
        self.Name = nombre
        self.ControlTypeName = tipo
        self._hijos = list(hijos)
        self._falla_invoke = falla_invoke
        self.invocado = False
        self.pulsado = False

    def GetChildren(self):
        return list(self._hijos)

    def GetInvokePattern(self):
        if self._falla_invoke:
            raise RuntimeError("este botón no admite Invoke")
        control = self

        class _Patron:
            def Invoke(self):
                control.invocado = True
        return _Patron()

    def Click(self, simulateMove=True):
        self.pulsado = True


def _ventana():
    return _Control("Ventana", "WindowControl", hijos=[
        _Control("Guardar"),
        _Control("Cancelar"),
        _Control("Cerrar ventana"),
        _Control("Texto", "TextControl"),
        _Control("", "ButtonControl"),  # sin nombre: se ignora
    ])


class BotonesTests(unittest.TestCase):
    def test_lista_solo_pulsables_con_nombre(self):
        botones = accesibilidad.botones(_ventana())
        nombres = [nombre for nombre, _ in botones]
        self.assertIn("Guardar", nombres)
        self.assertNotIn("Texto", nombres)
        self.assertNotIn("", nombres)

    def test_listar_en_frase(self):
        with patch.object(accesibilidad, "botones",
                          return_value=[("Guardar", "ButtonControl")]):
            texto = accesibilidad.listar()
        self.assertIn("Guardar", texto)
        self.assertIn("1 botones", texto)

    def test_sin_botones(self):
        with patch.object(accesibilidad, "botones", return_value=[]):
            self.assertIn("No veo botones", accesibilidad.listar())


class PulsarTests(unittest.TestCase):
    def test_pulsa_el_boton_exacto(self):
        ventana = _ventana()
        with patch.object(accesibilidad, "disponible", return_value=True), \
             patch.object(accesibilidad, "ventana_activa", return_value=ventana):
            respuesta = accesibilidad.pulsar("guardar")
        guardar = next(h for h in ventana.GetChildren() if h.Name == "Guardar")
        self.assertTrue(guardar.invocado)
        self.assertIn("Guardar", respuesta)

    def test_encuentra_por_parte_del_nombre(self):
        ventana = _ventana()
        with patch.object(accesibilidad, "disponible", return_value=True), \
             patch.object(accesibilidad, "ventana_activa", return_value=ventana):
            accesibilidad.pulsar("cerrar")
        cerrar = next(h for h in ventana.GetChildren() if h.Name == "Cerrar ventana")
        self.assertTrue(cerrar.invocado)

    def test_si_no_admite_invoke_hace_clic(self):
        ventana = _Control("V", "WindowControl", hijos=[
            _Control("Aceptar", falla_invoke=True)])
        with patch.object(accesibilidad, "disponible", return_value=True), \
             patch.object(accesibilidad, "ventana_activa", return_value=ventana):
            accesibilidad.pulsar("aceptar")
        aceptar = ventana.GetChildren()[0]
        self.assertTrue(aceptar.pulsado)

    def test_si_no_esta_devuelve_vacio(self):
        with patch.object(accesibilidad, "disponible", return_value=True), \
             patch.object(accesibilidad, "ventana_activa", return_value=_ventana()):
            self.assertEqual(accesibilidad.pulsar("imprimir"), "")

    def test_sin_libreria_devuelve_vacio(self):
        with patch.object(accesibilidad, "disponible", return_value=False):
            self.assertEqual(accesibilidad.pulsar("guardar"), "")


if __name__ == "__main__":
    unittest.main()
