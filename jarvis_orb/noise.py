"""Ruido de Perlin 3D vectorizado con NumPy (para el movimiento orgánico de las partículas)."""
from __future__ import annotations

import numpy as np

_rng = np.random.default_rng(1337)
_P = _rng.permutation(256).astype(np.int32)
_P = np.concatenate([_P, _P])  # 512 entradas para evitar desbordes de índice

_G = np.array(
    [
        [1, 1, 0], [-1, 1, 0], [1, -1, 0], [-1, -1, 0],
        [1, 0, 1], [-1, 0, 1], [1, 0, -1], [-1, 0, -1],
        [0, 1, 1], [0, -1, 1], [0, 1, -1], [0, -1, -1],
    ],
    dtype=np.float32,
)


def _fade(t: np.ndarray) -> np.ndarray:
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def _lerp(a: np.ndarray, b: np.ndarray, t: np.ndarray) -> np.ndarray:
    return a + (b - a) * t


def perlin3(points: np.ndarray) -> np.ndarray:
    """Ruido de Perlin clásico. points: (N, 3) -> (N,) aprox. en [-0.7, 0.7]."""
    p = np.asarray(points, dtype=np.float32)
    fl = np.floor(p)
    f = p - fl
    i = fl.astype(np.int32) & 255
    x, y, z = f[:, 0], f[:, 1], f[:, 2]
    u, v, w = _fade(x), _fade(y), _fade(z)
    X, Y, Z = i[:, 0], i[:, 1], i[:, 2]

    def corner(dx: int, dy: int, dz: int) -> np.ndarray:
        h = _P[_P[_P[X + dx] + Y + dy] + Z + dz] % 12
        g = _G[h]
        return g[:, 0] * (x - dx) + g[:, 1] * (y - dy) + g[:, 2] * (z - dz)

    x1 = _lerp(_lerp(corner(0, 0, 0), corner(1, 0, 0), u),
               _lerp(corner(0, 1, 0), corner(1, 1, 0), u), v)
    x2 = _lerp(_lerp(corner(0, 0, 1), corner(1, 0, 1), u),
               _lerp(corner(0, 1, 1), corner(1, 1, 1), u), v)
    return _lerp(x1, x2, w)
