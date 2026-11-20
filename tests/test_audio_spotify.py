"""Pruebas del nivel de audio, las palmadas y Spotify (sin micrófono ni cuentas)."""
import unittest
from unittest.mock import MagicMock, patch

import numpy as np

from modulos import detector_palmadas, nivel_audio, spotify_control


class NivelTests(unittest.TestCase):
    def test_silencio_da_cero(self):
        self.assertEqual(nivel_audio._nivel_de(b"\x00\x00" * 512), 0.0)

    def test_sin_datos_cero(self):
        self.assertEqual(nivel_audio._nivel_de(b""), 0.0)

    def test_voz_fuerte_da_nivel_alto(self):
        muestras = (np.ones(512) * 12000).astype(np.int16).tobytes()
        self.assertGreater(nivel_audio._nivel_de(muestras), 0.5)

    def test_nivel_entre_cero_y_uno(self):
        muestras = (np.ones(512) * 30000).astype(np.int16).tobytes()
        self.assertLessEqual(nivel_audio._nivel_de(muestras), 1.0)


class ElegirDispositivoTests(unittest.TestCase):
    def test_usa_el_por_defecto_si_tiene_entrada(self):
        pa = MagicMock()
        pa.get_default_input_device_info.return_value = {
            "index": 3, "maxInputChannels": 1, "defaultSampleRate": 48000}
        indice, info = nivel_audio._elegir_dispositivo(pa)
        self.assertEqual(indice, 3)

    def test_salta_las_salidas_sin_canales(self):
        pa = MagicMock()
        pa.get_default_input_device_info.return_value = {"index": 0, "maxInputChannels": 0}
        pa.get_device_count.return_value = 3
        pa.get_device_info_by_index.side_effect = [
            {"index": 0, "maxInputChannels": 0},
            {"index": 1, "maxInputChannels": 0},
            {"index": 2, "maxInputChannels": 2},
        ]
        indice, info = nivel_audio._elegir_dispositivo(pa)
        self.assertEqual(indice, 2)

    def test_sin_microfonos(self):
        pa = MagicMock()
        pa.get_default_input_device_info.side_effect = OSError("nada")
        pa.get_device_count.return_value = 0
        self.assertEqual(nivel_audio._elegir_dispositivo(pa), (None, None))


class MonitorTests(unittest.TestCase):
    def test_sin_pyaudio_no_esta_disponible(self):
        with patch.object(nivel_audio, "pyaudio", None):
            monitor = nivel_audio.MonitorNivel()
            self.assertFalse(monitor.disponible)
            self.assertFalse(monitor.iniciar())

    def test_publicar_llama_al_callback(self):
        # Sin iniciar(): no se abre ningún micrófono real durante las pruebas.
        monitor = nivel_audio.MonitorNivel()
        recibidos = []
        monitor._callback = recibidos.append
        monitor.publicar(0.42)
        self.assertEqual(recibidos, [0.42])

    def test_un_callback_roto_no_tumba_nada(self):
        monitor = nivel_audio.MonitorNivel()

        def roto(nivel):
            raise ZeroDivisionError("el orbe no debe tumbar la escucha")

        monitor._callback = roto
        monitor.publicar(0.5)  # no debe lanzar

    def test_detener_deja_el_nivel_a_cero(self):
        monitor = nivel_audio.MonitorNivel()
        niveles = []
        monitor._callback = niveles.append
        monitor._usuarios = 1
        monitor.publicar(0.8)
        monitor.detener()
        self.assertEqual(niveles[-1], 0.0)
        self.assertEqual(monitor._usuarios, 0)


class PalmadasTests(unittest.TestCase):
    def _bloques(self, fuertes=(), total=8):
        silencio = (np.zeros(1024)).astype(np.int16).tobytes()
        ruido = (np.ones(1024) * 20000).astype(np.int16).tobytes()
        bloques = [silencio] * total
        for indice in fuertes:
            bloques[indice] = ruido
        return bloques

    def test_dos_palmadas_disparan(self):
        bloques = self._bloques(fuertes=(1, 4))
        llamadas = []

        class _Fin(Exception):
            pass

        def al_detectar():
            llamadas.append(1)
            raise _Fin

        audio = MagicMock()
        stream = audio.open.return_value
        stream.read.side_effect = bloques
        with patch.object(detector_palmadas.pyaudio, "PyAudio", return_value=audio), \
             patch.object(detector_palmadas.settings, "UMBRAL_PALMADAS", 1000), \
             patch.object(detector_palmadas.settings, "MAX_CHUNKS_SONIDO_CORTO", 5), \
             patch.object(detector_palmadas.settings, "TIEMPO_MAXIMO_ENTRE_PALMADAS", 5.0):
            with self.assertRaises(_Fin):
                detector_palmadas.escuchar_palmadas(al_detectar)

        self.assertEqual(len(llamadas), 1)
        stream.stop_stream.assert_called_once()
        audio.terminate.assert_called_once()

    def test_una_sola_palmada_no_dispara(self):
        bloques = self._bloques(fuertes=(1,))
        llamadas = []

        class _Fin(Exception):
            pass

        def al_detectar():
            llamadas.append(1)

        audio = MagicMock()
        stream = audio.open.return_value
        stream.read.side_effect = bloques + [_Fin]

        with patch.object(detector_palmadas.pyaudio, "PyAudio", return_value=audio), \
             patch.object(detector_palmadas.settings, "UMBRAL_PALMADAS", 1000), \
             patch.object(detector_palmadas.settings, "MAX_CHUNKS_SONIDO_CORTO", 5), \
             patch.object(detector_palmadas.settings, "TIEMPO_MAXIMO_ENTRE_PALMADAS", 5.0):
            with self.assertRaises(_Fin):
                detector_palmadas.escuchar_palmadas(al_detectar)

        self.assertEqual(llamadas, [])


class SpotifyTests(unittest.TestCase):
    def test_sin_claves_avisa(self):
        with patch.dict("os.environ", {"SPOTIFY_CLIENT_ID": "", "SPOTIFY_CLIENT_SECRET": "",
                                       "SPOTIFY_REDIRECT_URI": ""}, clear=False):
            spotify_control._sp = None
            with self.assertRaises(RuntimeError):
                spotify_control._cliente()

    def _cliente_falso(self):
        cliente = MagicMock()
        cliente.devices.return_value = {"devices": [{"id": "dispositivo1", "is_active": True}]}
        cliente.search.return_value = {"tracks": {"items": [{"name": "Canción",
                                                             "artists": [{"name": "Grupo"}],
                                                             "uri": "spotify:track:1"}]}}
        return cliente

    def test_reproducir_cancion(self):
        cliente = self._cliente_falso()
        with patch.object(spotify_control, "_cliente", return_value=cliente):
            ok, mensaje = spotify_control.reproducir_cancion("canción")
        self.assertTrue(ok)
        self.assertIn("Canción", mensaje)
        cliente.start_playback.assert_called_once()

    def test_cancion_que_no_existe(self):
        cliente = self._cliente_falso()
        cliente.search.return_value = {"tracks": {"items": []}}
        with patch.object(spotify_control, "_cliente", return_value=cliente):
            ok, mensaje = spotify_control.reproducir_cancion("xyz")
        self.assertFalse(ok)
        self.assertIn("No encontré", mensaje)

    def test_sin_dispositivo(self):
        cliente = self._cliente_falso()
        cliente.devices.return_value = {"devices": []}
        with patch.object(spotify_control, "_cliente", return_value=cliente), \
             patch.object(spotify_control, "_dispositivo_activo", return_value=None):
            ok, mensaje = spotify_control.reproducir_cancion("canción")
        self.assertFalse(ok)
        self.assertIn("Spotify", mensaje)

    def test_pausar_y_reanudar(self):
        cliente = self._cliente_falso()
        with patch.object(spotify_control, "_cliente", return_value=cliente):
            spotify_control.pausar()
            spotify_control.reanudar()
        self.assertEqual(cliente.pause_playback.call_count, 1)
        self.assertEqual(cliente.start_playback.call_count, 1)


if __name__ == "__main__":
    unittest.main()
