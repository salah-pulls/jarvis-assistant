"""Demo.  python example_main.py            ventana normal
       python example_main.py --widget   widget en esquina, transparente (UpdateLayeredWindow)
       python example_main.py --widget --dwm   igual, pero con transparencia DWM"""
import math
import random
import sys
import time

from jarvis_orb import OrbState, OrbUI


def main() -> None:
    if "--widget" in sys.argv:
        orb = OrbUI(size=(420, 420), always_on_top=True, transparent=True,
                    transparent_mode="dwm" if "--dwm" in sys.argv else "layered",
                    corner="bottom-right", margin=16, close_on_escape=True)
    else:
        orb = OrbUI(size=(900, 900), title="JARVIS", close_on_escape=True)
    orb.start()

    script = [(OrbState.IDLE, 5.0), (OrbState.LISTENING, 6.0), (OrbState.THINKING, 3.5), (OrbState.SPEAKING, 7.0)]
    try:
        while orb.running:
            for state, duration in script:
                orb.set_state(state)
                end = time.perf_counter() + duration
                while orb.running and time.perf_counter() < end:
                    t = time.perf_counter()
                    if state in (OrbState.LISTENING, OrbState.SPEAKING):
                        level = 0.45 * abs(math.sin(t * 6.5)) + 0.35 * abs(math.sin(t * 13.1)) + 0.2 * random.random()
                        orb.set_audio_level(level)
                    else:
                        orb.set_audio_level(0.0)
                    time.sleep(0.02)
                if not orb.running:
                    break
    except KeyboardInterrupt:
        pass
    finally:
        orb.stop()


if __name__ == "__main__":
    main()
