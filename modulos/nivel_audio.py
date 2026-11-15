"""Nivel de audio del micrófono en tiempo real, para que el orbe reaccione a la voz.

Abre un segundo flujo de entrada (independiente del que usa SpeechRecognition) y publica
un nivel 0..1 cada ~20 ms. Todo falla en silencio: si el micro no admite dos flujos, el
asistente sigue funcionando igual y el orbe simplemente no reacciona al volumen.
"""
from __future__ import annotations

import threading

import numpy as np

try:  # pyaudio ya es dependencia del proyecto, pero el módulo debe poder importarse sin él
    import pyaudio
except Exception:  # noqa: BLE001
    pyaudio = None

# Ataque instantáneo y caída suave: el orbe sube con la voz y baja sin tirones.
_CAIDA = 0.82
_GANANCIA = 6.0


class MonitorNivel:
    """Mide el nivel del micrófono en un hilo y avisa por callback (thread-safe)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hilo: threading.Thread | None = None
        self._parar = threading.Event()
        self._usuarios = 0
        self._callback = None
        self._nivel = 0.0
        self._avisado = False

    @property
    def disponible(self) -> bool:
        return pyaudio is not None

    @property
    def activo(self) -> bool:
        return self._hilo is not None and self._hilo.is_alive()

    # ------------------------------------------------------------------ API pública
    def iniciar(self, callback=None) -> bool:
        """Empieza a medir (o suma un usuario más). Devuelve False si no hay pyaudio."""
        if pyaudio is None:
            return False
        with self._lock:
            self._usuarios += 1
            if callback is not None:
                self._callback = callback
            if self._hilo is not None and self._hilo.is_alive():
                return True
            self._parar.clear()
            self._hilo = threading.Thread(target=self._bucle, name="NivelAudio", daemon=True)
            self._hilo.start()
            return True

    def detener(self) -> None:
        """Suelta un usuario. Cuando no queda ninguno, para el hilo y deja el nivel a cero."""
        with self._lock:
            self._usuarios = max(0, self._usuarios - 1)
            if self._usuarios > 0:
                return
            self._parar.set()
            hilo = self._hilo
        if hilo is not None and hilo.is_alive() and hilo is not threading.current_thread():
            hilo.join(timeout=1.0)
        self.publicar(0.0)

    def publicar(self, nivel: float) -> None:
        self._nivel = float(nivel)
        callback = self._callback
        if callback is None:
            return
        try:
            callback(self._nivel)
        except Exception:  # noqa: BLE001
            pass  # el orbe nunca debe tumbar el bucle de escucha

    # ------------------------------------------------------------------ hilo
    def _bucle(self) -> None:
        pa = None
        flujo = None
        try:
            pa = pyaudio.PyAudio()
            indice, info = _elegir_dispositivo(pa)
            if info is None:
                if not self._avisado:
                    print("[nivel] No hay ningún micrófono disponible; el orbe no reaccionará al audio.")
                    self._avisado = True
                return
            tasa = int(info.get("defaultSampleRate", 16000) or 16000)
            trozo = max(256, int(tasa / 50))  # ~20 ms
            flujo = pa.open(
                format=pyaudio.paInt16,
                channels=1,
                rate=tasa,
                input=True,
                input_device_index=indice,
                frames_per_buffer=trozo,
            )
            suave = 0.0
            while not self._parar.is_set():
                datos = flujo.read(trozo, exception_on_overflow=False)
                nivel = _nivel_de(datos)
                suave = nivel if nivel > suave else suave * _CAIDA + nivel * (1.0 - _CAIDA)
                self.publicar(suave)
        except Exception as e:  # noqa: BLE001
            if not self._avisado:
                print(f"[nivel] No puedo medir el micrófono ({e}); el orbe no reaccionará al audio.")
                self._avisado = True
                try:
                    from modulos import diagnostico
                    diagnostico.anotar(f"nivel de audio: {e}")
                except Exception:  # noqa: BLE001
                    pass
        finally:
            self.publicar(0.0)
            try:
                if flujo is not None:
                    flujo.stop_stream()
                    flujo.close()
            except Exception:  # noqa: BLE001
                pass
            try:
                if pa is not None:
                    pa.terminate()
            except Exception:  # noqa: BLE001
                pass


def _elegir_dispositivo(pa):
    """Devuelve (indice, info) de un dispositivo que de verdad tenga entrada de micrófono.

    El dispositivo "por defecto" de Windows puede ser una salida HDMI (0 canales): abrirla
    como entrada falla y deja PortAudio en mal estado, así que se comprueba antes.
    """
    try:
        info = pa.get_default_input_device_info()
        if int(info.get("maxInputChannels") or 0) > 0:
            return info.get("index"), info
    except Exception:  # noqa: BLE001
        pass

    for i in range(pa.get_device_count()):
        try:
            info = pa.get_device_info_by_index(i)
            if int(info.get("maxInputChannels") or 0) > 0:
                return i, info
        except Exception:  # noqa: BLE001
            continue
    return None, None


def _nivel_de(datos: bytes) -> float:
    """RMS de un bloque PCM int16, normalizado a 0..1 con la misma curva que usa el orbe."""
    if not datos:
        return 0.0
    muestras = np.frombuffer(datos, dtype=np.int16).astype(np.float32) / 32768.0
    if muestras.size == 0:
        return 0.0
    rms = float(np.sqrt(np.mean(muestras * muestras)))
    return float(min(1.0, rms * _GANANCIA) ** 0.7)


monitor = MonitorNivel()
