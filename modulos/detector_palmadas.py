import time

import numpy as np
import pyaudio

from config import settings

FORMATO = pyaudio.paInt16
CANALES = 1
FRECUENCIA = 44100
TAMANO_BLOQUE = 1024


def escuchar_palmadas(al_detectar):
    """Escucha el micrófono y llama a al_detectar() cada vez que hay dos palmadas seguidas."""
    audio = pyaudio.PyAudio()
    stream = audio.open(format=FORMATO, channels=CANALES, rate=FRECUENCIA,
                        input=True, frames_per_buffer=TAMANO_BLOQUE)

    ultima_palmada = 0
    contador = 0
    chunks_fuertes = 0

    print("Escuchando palmadas... (Ctrl+C para detener)")
    try:
        while True:
            datos = stream.read(TAMANO_BLOQUE, exception_on_overflow=False)
            valores = np.frombuffer(datos, dtype=np.int16)
            volumen = np.sqrt(np.mean(valores.astype(np.float64) ** 2))

            if volumen > settings.UMBRAL_PALMADAS:
                chunks_fuertes += 1
                continue

            if 0 < chunks_fuertes <= settings.MAX_CHUNKS_SONIDO_CORTO:
                ahora = time.time()
                if ahora - ultima_palmada < settings.TIEMPO_MAXIMO_ENTRE_PALMADAS:
                    contador += 1
                else:
                    contador = 1
                ultima_palmada = ahora

                if contador == 2:
                    print("¡Dos palmadas detectadas!")
                    contador = 0
                    al_detectar()
            chunks_fuertes = 0
    finally:
        stream.stop_stream()
        stream.close()
        audio.terminate()


if __name__ == "__main__":
    from modulos.briefing import dar_briefing
    try:
        escuchar_palmadas(dar_briefing)
    except KeyboardInterrupt:
        print("\nDetenido.")
