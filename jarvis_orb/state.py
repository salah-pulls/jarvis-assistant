"""Estados del asistente, perfiles visuales y animador (suaviza transiciones)."""
from __future__ import annotations

import dataclasses
import math
from dataclasses import dataclass
from enum import Enum

import numpy as np

ORB_RADIUS = 0.30  # radio del orbe en unidades de "media altura de ventana"


class OrbState(str, Enum):
    IDLE = "idle"
    LISTENING = "listening"
    THINKING = "thinking"
    SPEAKING = "speaking"


@dataclass(frozen=True)
class Profile:
    """Apariencia objetivo para un estado. Todo se interpola suavemente entre perfiles."""
    color_a: tuple          # color principal (RGB lineal 0..1+)
    color_b: tuple          # color secundario / filamentos
    pulse_hz: float         # latidos por segundo
    pulse_amp: float        # amplitud del latido (0..1)
    distort: float          # cuánto se deforma el contorno (líquido/gas)
    swirl: float            # velocidad orbital de las partículas
    turbulence: float       # fuerza del campo de ruido sobre las partículas
    flow_speed: float       # velocidad de evolución del plasma
    glow: float             # halo exterior
    core: float             # intensidad del núcleo blanco
    bloom: float            # multiplicador del bloom
    audio_gain: float       # cuánto reacciona al nivel de audio


# Edita / añade perfiles a tu gusto. Los colores son HDR (pueden pasar de 1.0).
PROFILES: dict[OrbState, Profile] = {
    OrbState.IDLE: Profile(
        color_a=(0.05, 0.28, 1.00), color_b=(0.20, 0.75, 1.00),
        pulse_hz=0.22, pulse_amp=0.80, distort=0.55, swirl=0.35, turbulence=0.8,
        flow_speed=0.5, glow=1.0, core=0.9, bloom=0.9, audio_gain=0.4,
    ),
    OrbState.LISTENING: Profile(
        color_a=(1.00, 0.08, 0.12), color_b=(1.00, 0.45, 0.20),
        pulse_hz=0.90, pulse_amp=1.0, distort=0.90, swirl=0.70, turbulence=1.4,
        flow_speed=1.1, glow=1.25, core=1.1, bloom=1.0, audio_gain=1.6,
    ),
    OrbState.THINKING: Profile(
        color_a=(0.55, 0.15, 1.00), color_b=(0.95, 0.35, 1.00),
        pulse_hz=1.40, pulse_amp=0.6, distort=0.70, swirl=1.10, turbulence=1.0,
        flow_speed=1.8, glow=1.1, core=1.0, bloom=1.0, audio_gain=0.0,
    ),
    OrbState.SPEAKING: Profile(
        color_a=(0.00, 0.75, 0.95), color_b=(0.50, 1.00, 0.85),
        pulse_hz=0.60, pulse_amp=0.8, distort=1.0, swirl=0.55, turbulence=1.2,
        flow_speed=1.0, glow=1.2, core=1.2, bloom=1.05, audio_gain=2.0,
    ),
}


@dataclass
class FrameParams:
    """Valores ya suavizados que consumen el renderer y las partículas en cada frame."""
    time: float
    flow: float
    breath: float
    audio: float
    radius: float
    distort: float
    color_a: np.ndarray
    color_b: np.ndarray
    glow: float
    core: float
    bloom: float
    swirl: float
    turbulence: float


class OrbAnimator:
    """Interpola entre perfiles y genera el latido sin saltos cuando cambia la velocidad."""

    def __init__(self, initial: OrbState = OrbState.IDLE, smooth: float = 3.0, radius: float = ORB_RADIUS):
        self.smooth = smooth
        self.radius = radius  # mayor = transiciones más rápidas
        self._cur = {
            f.name: np.array(getattr(PROFILES[initial], f.name), dtype=np.float32)
            for f in dataclasses.fields(Profile)
        }
        self.t = 0.0
        self.flow = 0.0
        self.phase = 0.0     # la fase se integra: cambiar pulse_hz no provoca saltos
        self.audio = 0.0

    def update(self, dt: float, state: OrbState, audio_in: float) -> FrameParams:
        prof = PROFILES[state]
        k = 1.0 - math.exp(-dt * self.smooth)
        for f in dataclasses.fields(Profile):
            tgt = np.asarray(getattr(prof, f.name), dtype=np.float32)
            self._cur[f.name] += (tgt - self._cur[f.name]) * k
        c = self._cur

        # Envolvente de audio: ataque rápido, caída lenta
        rate = 20.0 if audio_in > self.audio else 5.0
        self.audio += (audio_in - self.audio) * (1.0 - math.exp(-dt * rate))
        audio = float(min(1.5, self.audio * float(c["audio_gain"])))

        self.t += dt
        self.phase += dt * 2.0 * math.pi * float(c["pulse_hz"]) * (1.0 + 0.6 * audio)
        breath = 0.6 * math.sin(self.phase) + 0.4 * math.sin(self.phase * 0.5 + 1.3)
        breath *= float(c["pulse_amp"])
        self.flow += dt * float(c["flow_speed"]) * (1.0 + 1.5 * audio)

        return FrameParams(
            time=self.t, flow=self.flow, breath=breath, audio=audio, radius=self.radius,
            distort=float(c["distort"]), color_a=c["color_a"].copy(), color_b=c["color_b"].copy(),
            glow=float(c["glow"]), core=float(c["core"]), bloom=float(c["bloom"]),
            swirl=float(c["swirl"]), turbulence=float(c["turbulence"]),
        )
