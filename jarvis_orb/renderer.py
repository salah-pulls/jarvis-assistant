"""Pipeline de render HDR: orbe (shader) + partículas con estelas + bloom + tone mapping.

Pasadas por frame:
  1. trail   : buffer persistente. Se multiplica por un factor <1 (desvanecer) y se suman partículas.
  2. scene   : se dibuja el orbe (shader de plasma), las partículas "cabeza" y se suma el buffer de estelas.
  3. bloom   : prefiltro de umbral + cadena de downsample + upsample aditivo (bloom real, multi-radio).
  4. final   : scene + bloom -> exposición -> ACES -> sRGB -> dithering, a la ventana.
"""
from __future__ import annotations

import ctypes
import math
from dataclasses import dataclass

import numpy as np

from . import shaders as S
from .gl_utils import Program, RenderTarget, bind_texture, gl
from .particles import ParticleSystem
from .state import FrameParams


@dataclass
class RenderConfig:
    render_scale: float = 1.0      # <1.0 renderiza la escena a menor resolución (más FPS en iGPU)
    bloom_levels: int = 6
    bloom_threshold: float = 0.8
    bloom_knee: float = 0.5
    bloom_radius: float = 1.0
    bloom_strength: float = 0.55
    exposure: float = 1.0
    trail_seconds: float = 0.12    # constante de tiempo de las estelas
    trail_gain: float = 0.30       # brillo de la estela respecto a la cabeza de la partícula
    particle_gain: float = 1.6
    transparent: bool = False      # fondo transparente (alfa premultiplicado en el framebuffer)
    readback: bool = False         # render() devuelve los píxeles BGRA (para UpdateLayeredWindow)


class OrbRenderer:
    def __init__(self, width: int, height: int, cfg: RenderConfig | None = None):
        self.cfg = cfg or RenderConfig()
        self.win_w, self.win_h = int(width), int(height)

        self.p_orb = Program(S.VERT_FULLSCREEN, S.FRAG_ORB, "orb")
        self.p_part = Program(S.VERT_PARTICLE, S.FRAG_PARTICLE, "particles")
        self.p_fade = Program(S.VERT_FULLSCREEN, S.FRAG_FADE, "fade")
        self.p_blit = Program(S.VERT_FULLSCREEN, S.FRAG_BLIT, "blit")
        self.p_down = Program(S.VERT_FULLSCREEN, S.FRAG_DOWN, "bloom_down")
        self.p_up = Program(S.VERT_FULLSCREEN, S.FRAG_UP, "bloom_up")
        self.p_comp = Program(S.VERT_FULLSCREEN, S.FRAG_COMPOSITE, "composite")

        self.vao_empty = gl.glGenVertexArrays(1)
        self._init_particle_buffers()
        gl.glEnable(gl.GL_PROGRAM_POINT_SIZE)
        gl.glDisable(gl.GL_DEPTH_TEST)

        self.scene: RenderTarget | None = None
        self.trail: RenderTarget | None = None
        self.out: RenderTarget | None = None
        self.mips: list[RenderTarget] = []
        self._build_targets()

    # ------------------------------------------------------------------ recursos
    def _init_particle_buffers(self) -> None:
        self.pvao = gl.glGenVertexArrays(1)
        self.pvbo = gl.glGenBuffers(1)
        gl.glBindVertexArray(self.pvao)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.pvbo)
        stride = 5 * 4
        for loc, (size, off) in enumerate([(2, 0), (1, 8), (1, 12), (1, 16)]):
            gl.glEnableVertexAttribArray(loc)
            gl.glVertexAttribPointer(loc, size, gl.GL_FLOAT, gl.GL_FALSE, stride, ctypes.c_void_p(off))
        gl.glBindVertexArray(0)

    def _release_targets(self) -> None:
        for t in [self.scene, self.trail, self.out, *self.mips]:
            if t is not None:
                t.delete()
        self.scene = self.trail = self.out = None
        self.mips = []

    def _build_targets(self) -> None:
        self._release_targets()
        sw = max(16, int(self.win_w * self.cfg.render_scale))
        sh = max(16, int(self.win_h * self.cfg.render_scale))
        self.scene = RenderTarget(sw, sh)
        self.trail = RenderTarget(sw, sh)
        if self.cfg.readback:
            self.out = RenderTarget(self.win_w, self.win_h, hdr=False)
        w, h = sw // 2, sh // 2
        for _ in range(self.cfg.bloom_levels):
            if w < 4 or h < 4:
                break
            self.mips.append(RenderTarget(w, h))
            w //= 2
            h //= 2

    def resize(self, width: int, height: int) -> None:
        if (width, height) == (self.win_w, self.win_h) or width < 16 or height < 16:
            return
        self.win_w, self.win_h = int(width), int(height)
        self._build_targets()

    def release(self) -> None:
        self._release_targets()
        for p in (self.p_orb, self.p_part, self.p_fade, self.p_blit, self.p_down, self.p_up, self.p_comp):
            p.delete()
        gl.glDeleteVertexArrays(1, [self.vao_empty])
        gl.glDeleteVertexArrays(1, [self.pvao])
        gl.glDeleteBuffers(1, [self.pvbo])

    # ------------------------------------------------------------------ helpers de dibujo
    def _fullscreen(self) -> None:
        gl.glBindVertexArray(self.vao_empty)
        gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)

    def _draw_particles(self, count: int, fp: FrameParams, gain: float) -> None:
        p = self.p_part.use()
        p.set("u_aspect", self.win_w / self.win_h)
        p.set("u_colA", fp.color_a)
        p.set("u_colB", fp.color_b)
        p.set("u_gain", gain)
        gl.glBindVertexArray(self.pvao)
        gl.glDrawArrays(gl.GL_POINTS, 0, count)

    # ------------------------------------------------------------------ frame
    def render(self, fp: FrameParams, particles: ParticleSystem, dt: float) -> "bytes | None":
        cfg = self.cfg
        scene, trail = self.scene, self.trail

        # Subir vértices de partículas (una sola vez por frame)
        data = np.ascontiguousarray(particles.vertex_data(fp, scene.h / 900.0, self.win_w / self.win_h), dtype=np.float32)
        gl.glBindVertexArray(self.pvao)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.pvbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, data.nbytes, data, gl.GL_STREAM_DRAW)
        n_vert = data.shape[0]

        # 1) Estelas: desvanecer + añadir partículas
        trail.bind()
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_ZERO, gl.GL_SRC_COLOR)
        self.p_fade.use().set("u_decay", math.exp(-max(dt, 1e-4) / cfg.trail_seconds))
        self._fullscreen()
        gl.glBlendFunc(gl.GL_ONE, gl.GL_ONE)
        self._draw_particles(n_vert, fp, cfg.particle_gain * cfg.trail_gain)

        # 2) Escena: orbe + cabezas de partículas + estelas
        scene.bind()
        gl.glDisable(gl.GL_BLEND)
        o = self.p_orb.use()
        o.set("u_res", (scene.w, scene.h))
        o.set("u_flow", fp.flow)
        o.set("u_radius", fp.radius)
        o.set("u_breath", fp.breath)
        o.set("u_distort", fp.distort)
        o.set("u_audio", fp.audio)
        o.set("u_glow", fp.glow)
        o.set("u_core", fp.core)
        o.set("u_colA", fp.color_a)
        o.set("u_colB", fp.color_b)
        self._fullscreen()

        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_ONE, gl.GL_ONE)
        self._draw_particles(n_vert, fp, cfg.particle_gain)
        b = self.p_blit.use()
        b.set("u_tex", 0)
        b.set("u_gain", 1.0)
        bind_texture(0, trail.tex)
        self._fullscreen()

        # 3) Bloom
        gl.glDisable(gl.GL_BLEND)
        mips = self.mips
        d = self.p_down.use()
        d.set("u_tex", 0)
        d.set("u_threshold", cfg.bloom_threshold)
        d.set("u_knee", cfg.bloom_knee)
        src_w, src_h, src_tex = scene.w, scene.h, scene.tex
        for i, m in enumerate(mips):
            m.bind()
            bind_texture(0, src_tex)
            d.set("u_texel", (1.0 / src_w, 1.0 / src_h))
            d.set("u_prefilter", 1 if i == 0 else 0)
            self._fullscreen()
            src_w, src_h, src_tex = m.w, m.h, m.tex

        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_ONE, gl.GL_ONE)
        u = self.p_up.use()
        u.set("u_tex", 0)
        u.set("u_radius", cfg.bloom_radius)
        for i in range(len(mips) - 1, 0, -1):
            mips[i - 1].bind()
            bind_texture(0, mips[i].tex)
            u.set("u_texel", (1.0 / mips[i].w, 1.0 / mips[i].h))
            self._fullscreen()
        gl.glDisable(gl.GL_BLEND)

        # 4) Composición final a la ventana
        if self.out is not None:
            self.out.bind()
        else:
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
            gl.glViewport(0, 0, self.win_w, self.win_h)
        c = self.p_comp.use()
        c.set("u_scene", 0)
        c.set("u_bloom", 1)
        c.set("u_bloom_strength", cfg.bloom_strength * fp.bloom)
        c.set("u_exposure", cfg.exposure)
        c.set("u_time", fp.time)
        c.set("u_res", (self.win_w, self.win_h))
        c.set("u_transparent", 1.0 if cfg.transparent else 0.0)
        bind_texture(0, scene.tex)
        bind_texture(1, mips[0].tex if mips else scene.tex)
        self._fullscreen()
        bind_texture(1, 0)
        bind_texture(0, 0)

        if self.out is not None:
            # Lectura BGRA, filas de abajo a arriba: coincide con un DIB de Windows con altura positiva
            gl.glPixelStorei(gl.GL_PACK_ALIGNMENT, 1)
            return gl.glReadPixels(0, 0, self.out.w, self.out.h, gl.GL_BGRA, gl.GL_UNSIGNED_BYTE)
        return None
