"""Utilidades OpenGL mínimas: compilar shaders, uniforms y render targets HDR (RGBA16F)."""
from __future__ import annotations

import os

import numpy as np
import OpenGL

# Con ORB_GL_DEBUG=1 PyOpenGL comprueba glGetError tras cada llamada (útil para depurar).
# Debe fijarse ANTES de importar OpenGL.GL.
OpenGL.ERROR_CHECKING = bool(os.environ.get("ORB_GL_DEBUG"))
OpenGL.ERROR_LOGGING = False

from OpenGL import GL as gl  # noqa: E402


def _compile(kind, src: str, label: str) -> int:
    sh = gl.glCreateShader(kind)
    gl.glShaderSource(sh, src)
    gl.glCompileShader(sh)
    if not gl.glGetShaderiv(sh, gl.GL_COMPILE_STATUS):
        log = gl.glGetShaderInfoLog(sh)
        if isinstance(log, bytes):
            log = log.decode(errors="replace")
        raise RuntimeError(f"[{label}] error compilando shader:\n{log}")
    return sh


class Program:
    def __init__(self, vert_src: str, frag_src: str, label: str = "program"):
        vs = _compile(gl.GL_VERTEX_SHADER, vert_src, label + ".vert")
        fs = _compile(gl.GL_FRAGMENT_SHADER, frag_src, label + ".frag")
        self.id = gl.glCreateProgram()
        gl.glAttachShader(self.id, vs)
        gl.glAttachShader(self.id, fs)
        gl.glLinkProgram(self.id)
        if not gl.glGetProgramiv(self.id, gl.GL_LINK_STATUS):
            log = gl.glGetProgramInfoLog(self.id)
            if isinstance(log, bytes):
                log = log.decode(errors="replace")
            raise RuntimeError(f"[{label}] error enlazando programa:\n{log}")
        gl.glDeleteShader(vs)
        gl.glDeleteShader(fs)
        self._locs: dict[str, int] = {}

    def use(self) -> "Program":
        gl.glUseProgram(self.id)
        return self

    def set(self, name: str, value) -> None:
        """Fija un uniform (el programa debe estar en uso). Acepta int, float o secuencias de 2-4 floats."""
        loc = self._locs.get(name)
        if loc is None:
            loc = gl.glGetUniformLocation(self.id, name)
            self._locs[name] = loc
        if loc < 0:
            return
        if isinstance(value, (bool, int, np.integer)):
            gl.glUniform1i(loc, int(value))
            return
        if isinstance(value, (float, np.floating)):
            gl.glUniform1f(loc, float(value))
            return
        arr = [float(v) for v in np.asarray(value, dtype=np.float32).ravel()]
        {1: gl.glUniform1f, 2: gl.glUniform2f, 3: gl.glUniform3f, 4: gl.glUniform4f}[len(arr)](loc, *arr)

    def delete(self) -> None:
        gl.glDeleteProgram(self.id)


class RenderTarget:
    """Framebuffer con textura RGBA16F (HDR) o RGBA8 (hdr=False) filtrada linealmente."""

    def __init__(self, w: int, h: int, hdr: bool = True):
        self.w, self.h = int(w), int(h)
        self.tex = gl.glGenTextures(1)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.tex)
        if hdr:
            ifmt, typ = gl.GL_RGBA16F, gl.GL_FLOAT
        else:
            ifmt, typ = gl.GL_RGBA8, gl.GL_UNSIGNED_BYTE
        gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, ifmt, self.w, self.h, 0, gl.GL_RGBA, typ, None)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)

        self.fbo = gl.glGenFramebuffers(1)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.fbo)
        gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_TEXTURE_2D, self.tex, 0)
        status = gl.glCheckFramebufferStatus(gl.GL_FRAMEBUFFER)
        if status != gl.GL_FRAMEBUFFER_COMPLETE:
            raise RuntimeError(f"Framebuffer incompleto ({w}x{h}): 0x{int(status):X}")
        gl.glClearColor(0, 0, 0, 0)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT)

    def bind(self) -> None:
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.fbo)
        gl.glViewport(0, 0, self.w, self.h)

    def clear(self) -> None:
        self.bind()
        gl.glClearColor(0, 0, 0, 0)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT)

    def delete(self) -> None:
        gl.glDeleteFramebuffers(1, [self.fbo])
        gl.glDeleteTextures([self.tex])


def bind_texture(unit: int, tex: int) -> None:
    gl.glActiveTexture(gl.GL_TEXTURE0 + unit)
    gl.glBindTexture(gl.GL_TEXTURE_2D, tex)
