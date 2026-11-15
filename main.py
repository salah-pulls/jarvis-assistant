"""
Punto de entrada del asistente.

    python main.py             -> escucha la palabra "Jarvis" + una orden
    python main.py --palmadas  -> dos palmadas = briefing
"""
import os
import sys
import traceback

from modulos import diagnostico, instancia


def main():
    diagnostico.activar()

    # Que la consola muestre el avance aunque la salida vaya a un archivo o a una tubería,
    # y que un carácter raro (CO₂, un emoji) no tumbe una orden al imprimirla.
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(line_buffering=True, errors="replace")
        except Exception:  # noqa: BLE001
            pass

    # Dos instancias se pelearían por el micrófono y ejecutarían cada orden dos veces.
    if not instancia.tomar():
        print("Ya hay otro Jarvis funcionando: no abro una segunda copia.")
        print("Si no ves el orbe, pulsa Ctrl+Shift+J para mostrarlo.")
        diagnostico.anotar(f"segunda instancia bloqueada (pid {os.getpid()})")
        return

    diagnostico.anotar(f"===== arranque (pid {os.getpid()}) =====")

    # Latido inicial: el portero mira este archivo para saber si Jarvis está vivo. Si el
    # primero se escribiera solo al llegar al bucle, durante el arranque vería el latido
    # viejo y creería que está colgado (y lo reiniciaría en bucle).
    try:
        import time

        from config import settings

        (settings.CARPETA_DATOS / "latido.txt").write_text(str(int(time.time())),
                                                           encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass

    if "--sin-orbe" in sys.argv:
        from config import settings

        settings.ORBE_ACTIVADO = False

    try:
        if "--palmadas" in sys.argv:
            from modulos.briefing import dar_briefing
            from modulos.detector_palmadas import escuchar_palmadas
            escuchar_palmadas(dar_briefing)
        else:
            from modulos.stt import escuchar_continuamente
            escuchar_continuamente()
    except KeyboardInterrupt:
        print("\nAsistente detenido.")
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        print(f"\nSe ha producido un error. Detalles en {diagnostico.ruta()}")


if __name__ == "__main__":
    main()
