"""Sistema de partículas orgánico: órbita + campo de ruido de Perlin + resorte radial.

Las posiciones están en "unidades de orbe": y in [-1, 1], x in [-aspect, aspect].
El renderer dibuja cada partícula como varios sprites interpolados entre su posición
anterior y la actual (para que no se vean puntos sueltos a alta velocidad) y además
las escribe en un buffer con "desvanecimiento" para generar las estelas.
"""
from __future__ import annotations

import numpy as np

from .noise import perlin3
from .state import FrameParams, ORB_RADIUS


class ParticleSystem:
    SUBSTEPS = 4

    def __init__(self, count: int = 1400, orb_radius: float = ORB_RADIUS, seed: int | None = None):
        self.n = int(count)
        self.R = float(orb_radius)
        self.rng = np.random.default_rng(seed)
        n, rng = self.n, self.rng

        self.pos = np.zeros((n, 2), np.float32)
        self.prev = np.zeros((n, 2), np.float32)
        self.vel = np.zeros((n, 2), np.float32)
        self.r_pref = np.zeros(n, np.float32)
        self.life = np.zeros(n, np.float32)
        self.max_life = np.zeros(n, np.float32)

        # Rasgos fijos por partícula
        self.dir = rng.choice([-1.0, 1.0], n, p=[0.2, 0.8]).astype(np.float32)  # mayoría gira igual
        self.speed_i = rng.uniform(0.6, 1.4, n).astype(np.float32)
        self.base_size = (1.6 + 6.0 * rng.random(n) ** 3).astype(np.float32)   # muchas pequeñas, pocas grandes
        self.cmix = rng.random(n).astype(np.float32)
        self.depth_ph = rng.uniform(0, 2 * np.pi, n).astype(np.float32)
        self.flick_f = rng.uniform(2.0, 8.0, n).astype(np.float32)
        self.flick_ph = rng.uniform(0, 2 * np.pi, n).astype(np.float32)

        self._spawn(np.arange(n), initial=True)

    # ------------------------------------------------------------------ simulación
    def _spawn(self, idx: np.ndarray, initial: bool = False) -> None:
        rng, m = self.rng, len(idx)
        ang = rng.uniform(0, 2 * np.pi, m)
        u = rng.random(m)
        self.r_pref[idx] = self.R * (1.25 + 2.6 * u ** 1.6)        # más densidad cerca del orbe
        r = self.r_pref[idx] * (1.0 + rng.normal(0, 0.05, m))
        c, s = np.cos(ang), np.sin(ang)
        p = np.stack((c * r, s * r), 1).astype(np.float32)
        self.pos[idx] = p
        self.prev[idx] = p
        self.vel[idx] = (np.stack((-s, c), 1) * self.dir[idx, None] * 0.25).astype(np.float32)
        self.max_life[idx] = rng.uniform(3.0, 9.0, m)
        self.life[idx] = self.max_life[idx] * (rng.random(m) if initial else 1.0)

    def update(self, dt: float, fp: FrameParams) -> None:
        dt = float(min(max(dt, 1e-4), 0.05))
        pos = self.pos
        self.prev[:] = pos

        r = np.maximum(np.sqrt((pos * pos).sum(1)), 1e-3)
        rad = pos / r[:, None]
        tang = np.stack((-rad[:, 1], rad[:, 0]), 1)

        # El radio "respira" con el orbe y con el audio
        r_target = self.r_pref * (1.0 + 0.05 * fp.breath
                                  + 0.12 * fp.audio * np.sin(self.depth_ph * 3.0 + fp.time * 6.0))

        # Velocidad tangencial deseada (más rápido cerca del orbe, estilo kepleriano)
        v_t = self.dir * self.speed_i * fp.swirl * np.sqrt(self.R / self.r_pref)
        desired = tang * v_t[:, None]

        steer, spring = 2.2, 6.0
        acc = (desired - self.vel) * steer + rad * ((r_target - r) * spring)[:, None]

        # Turbulencia: campo de Perlin 3D (x, y, tiempo) -> aceleración 2D
        pts = np.empty((self.n, 3), np.float32)
        pts[:, :2] = pos * 2.2
        pts[:, 2] = fp.time * 0.35
        nx = perlin3(pts)
        pts[:, 2] += 17.31
        ny = perlin3(pts)
        acc += np.stack((nx, ny), 1) * (0.7 * fp.turbulence * (1.0 + 2.5 * fp.audio))

        self.vel += acc * dt
        self.pos += self.vel * dt

        self.life -= dt
        dead = np.nonzero(self.life <= 0.0)[0]
        if dead.size:
            self._spawn(dead)

    # ------------------------------------------------------------------ datos de GPU
    def vertex_data(self, fp: FrameParams, px_scale: float, aspect: float = 1.0) -> np.ndarray:
        """Devuelve (SUBSTEPS*N, 5) float32: x, y, tamaño_px, alpha, mezcla_color."""
        S = self.SUBSTEPS
        f = np.clip(1.0 - self.life / self.max_life, 0.0, 1.0)
        # sin(pi) en float32 puede salir un pelín negativo y dar NaN al elevar a 0.8
        env = np.clip(np.sin(np.pi * f), 0.0, 1.0) ** 0.8                 # nace y muere suave
        depth = 0.5 + 0.5 * np.sin(self.depth_ph + fp.time * 0.8 * self.dir)  # "delante/detrás"
        flick = 0.75 + 0.25 * np.sin(fp.time * self.flick_f + self.flick_ph)

        size = self.base_size * (0.55 + 0.9 * depth) * (0.6 + 0.4 * env) * px_scale * (1.0 + 0.5 * fp.audio)
        alpha = env * (0.35 + 0.65 * depth) * flick * (1.0 + 0.4 * fp.audio)

        # Fundido hacia los bordes de la ventana: sin cortes duros (clave con fondo transparente)
        edge = np.maximum(np.abs(self.pos[:, 0]) / aspect, np.abs(self.pos[:, 1]))
        alpha = alpha * np.clip((0.90 - edge) / 0.30, 0.0, 1.0)
        size = np.maximum(size, 2.0)

        fr = (np.arange(1, S + 1, dtype=np.float32) / S)[:, None, None]
        P = self.prev[None] + (self.pos - self.prev)[None] * fr          # (S, N, 2)

        out = np.empty((S, self.n, 5), np.float32)
        out[..., 0:2] = P
        out[..., 2] = size
        out[..., 3] = alpha * (1.6 / S)
        out[..., 4] = self.cmix
        return out.reshape(-1, 5)
