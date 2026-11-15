"""OrbUI: ventana del orbe en su propio hilo, con API thread-safe."""
from __future__ import annotations

import os
import threading
import time
import traceback
from typing import Callable, Optional

import numpy as np
import pygame

from . import winutils
from .particles import ParticleSystem
from .renderer import OrbRenderer, RenderConfig
from .state import ORB_RADIUS, OrbAnimator, OrbState


class OrbUI:
    """
    orb = OrbUI(size=(420, 420), transparent=True, corner="bottom-right"); orb.start()
    orb.set_state("listening"); orb.set_audio_level(0.4); orb.stop()

    transparent_mode:
      "layered" (por defecto en Windows): render a FBO + UpdateLayeredWindow. Robusto; los píxeles
                 transparentes dejan pasar los clics.
      "dwm":     alfa del framebuffer OpenGL vía DwmEnableBlurBehindWindow (depende del driver).
    Todo pygame/OpenGL ocurre dentro del hilo de la ventana.
    """

    def __init__(
        self,
        size: tuple[int, int] = (900, 900),
        title: str = "JARVIS",
        fps: int = 60,
        particles: int = 1400,
        frameless: bool = False,
        always_on_top: bool = False,
        resizable: bool = False,
        vsync: bool = True,
        dpi_aware: bool = True,
        position: Optional[tuple[int, int]] = None,
        corner: Optional[str] = None,
        margin: int = 12,
        transparent: bool = False,
        transparent_mode: str = "layered",
        orb_radius: float = ORB_RADIUS,
        close_on_escape: bool = False,
        config: Optional[RenderConfig] = None,
        on_close: Optional[Callable[[], None]] = None,
    ):
        self.size = size
        self.title = title
        self.fps = fps
        self.n_particles = particles
        self.frameless = frameless
        self.always_on_top = always_on_top
        self.resizable = resizable
        self.vsync = vsync
        self.dpi_aware = dpi_aware
        self.position = position
        self.corner = corner
        self.margin = margin
        self.transparent = transparent
        self.transparent_mode = transparent_mode
        self.orb_radius = orb_radius
        self.close_on_escape = close_on_escape
        self.config = config or RenderConfig()
        self.on_close = on_close
        if transparent:
            self.config.transparent = True
            self.frameless = True        # el alfa solo funciona sin marco
            self.resizable = False

        self._lock = threading.Lock()
        self._state = OrbState.IDLE
        self._audio = 0.0
        self._stop = threading.Event()
        self._ready = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._running = False
        self._hwnd = 0
        self._visible = True
        self.error: Optional[BaseException] = None

    # ---------------- API pública ----------------
    def set_state(self, state: "OrbState | str") -> None:
        with self._lock:
            self._state = OrbState(state)

    def set_audio_level(self, level: float) -> None:
        with self._lock:
            self._audio = float(min(1.0, max(0.0, level)))

    @property
    def state(self) -> OrbState:
        with self._lock:
            return self._state

    @property
    def running(self) -> bool:
        return self._running

    @property
    def visible(self) -> bool:
        return self._visible

    def set_visible(self, visible: bool) -> None:
        """Oculta o muestra el orbe sin cerrarlo (sigue escuchando por detrás)."""
        self._visible = bool(visible)
        for intento in range(50):  # la ventana puede tardar en crearse
            hwnd = self._hwnd
            if hwnd:
                try:
                    if visible:
                        winutils.show_window(hwnd)
                    else:
                        winutils.hide_window(hwnd)
                except Exception:  # noqa: BLE001
                    pass
                return
            time.sleep(0.1)

    def start(self, wait: bool = True, timeout: float = 15.0) -> "OrbUI":
        if self._thread and self._thread.is_alive():
            return self
        self._stop.clear()
        self._ready.clear()
        self.error = None
        self._running = True
        self._thread = threading.Thread(target=self.run, name="OrbUI", daemon=True)
        self._thread.start()
        if wait:
            self._ready.wait(timeout)
            if self.error is not None:
                raise RuntimeError(f"No se pudo iniciar el orbe: {self.error}") from self.error
        return self

    def stop(self, join: bool = True, timeout: float = 5.0) -> None:
        self._stop.set()
        if join and self._thread and self._thread.is_alive() and self._thread is not threading.current_thread():
            self._thread.join(timeout)

    def join(self) -> None:
        if self._thread:
            self._thread.join()

    def __enter__(self) -> "OrbUI":
        return self.start()

    def __exit__(self, *exc) -> None:
        self.stop()

    @staticmethod
    def level_from_pcm(pcm, gain: float = 6.0) -> float:
        a = np.frombuffer(pcm, dtype=np.int16) if isinstance(pcm, (bytes, bytearray)) else np.asarray(pcm)
        if a.size == 0:
            return 0.0
        rms = float(np.sqrt(np.mean((a.astype(np.float32) / 32768.0) ** 2)))
        return float(min(1.0, rms * gain) ** 0.7)

    # ---------------- bucle (hilo de la ventana) ----------------
    def run(self) -> None:
        self._running = True
        try:
            self._main_loop()
        except Exception as exc:  # noqa: BLE001
            self.error = exc
            traceback.print_exc()
        finally:
            self._running = False
            self._ready.set()
            if self.on_close:
                try:
                    self.on_close()
                except Exception:  # noqa: BLE001
                    traceback.print_exc()

    @property
    def _want_layered(self) -> bool:
        return self.transparent and self.transparent_mode == "layered" and winutils.IS_WIN

    def _create_window(self) -> None:
        if self.dpi_aware:
            winutils.enable_dpi_awareness()
        pygame.display.init()
        pos = self.position
        if self.corner:
            screen = pygame.display.get_desktop_sizes()[0]
            pos = winutils.corner_position(self.corner, self.size, self.margin, screen)
        if pos:
            os.environ["SDL_VIDEO_WINDOW_POS"] = f"{pos[0]},{pos[1]}"
        gla = pygame.display.gl_set_attribute
        if self.transparent:
            gla(pygame.GL_ALPHA_SIZE, 8)
        gla(pygame.GL_CONTEXT_MAJOR_VERSION, 3)
        gla(pygame.GL_CONTEXT_MINOR_VERSION, 3)
        gla(pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE)
        flags = pygame.OPENGL | pygame.DOUBLEBUF
        if self.frameless:
            flags |= pygame.NOFRAME
        if self.resizable:
            flags |= pygame.RESIZABLE
        if self._want_layered:
            flags |= pygame.HIDDEN     # se muestra tras el primer frame para evitar un destello negro
        try:
            pygame.display.set_mode(self.size, flags, vsync=1 if self.vsync else 0)
        except (TypeError, pygame.error):
            pygame.display.set_mode(self.size, flags)
        pygame.display.set_caption(self.title)

    def _main_loop(self) -> None:
        self._create_window()
        hwnd = pygame.display.get_wm_info().get("window", 0)
        self._hwnd = hwnd
        w, h = pygame.display.get_window_size()

        layered = None
        if self._want_layered:
            try:
                from .layered import LayeredPresenter
                layered = LayeredPresenter(hwnd, w, h)
            except Exception as exc:  # noqa: BLE001
                print(f"[OrbUI] UpdateLayeredWindow no disponible ({exc}); usando modo DWM.")
                winutils.show_window(hwnd)
        self.config.readback = layered is not None

        if self.always_on_top:
            winutils.set_always_on_top(hwnd, True)
        if self.transparent and layered is None:
            ok = winutils.enable_transparency(hwnd)
            alpha_bits = pygame.display.gl_get_attribute(pygame.GL_ALPHA_SIZE)
            if winutils.IS_WIN and (not ok or alpha_bits == 0):
                print(f"[OrbUI] Aviso: transparencia DWM no disponible (DWM={ok}, alpha_bits={alpha_bits}). "
                      f"Prueba transparent_mode='layered'.")

        renderer = OrbRenderer(w, h, self.config)
        particles = ParticleSystem(self.n_particles, orb_radius=self.orb_radius)
        animator = OrbAnimator(radius=self.orb_radius)
        clock = pygame.time.Clock()
        minimized = False
        shown = layered is None
        self._ready.set()

        try:
            while not self._stop.is_set():
                for ev in pygame.event.get():
                    if ev.type == pygame.QUIT:
                        self._stop.set()
                    elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE and self.close_on_escape:
                        self._stop.set()
                    elif ev.type == pygame.VIDEORESIZE:
                        renderer.resize(*pygame.display.get_window_size())
                    elif ev.type == pygame.WINDOWMINIMIZED:
                        minimized = True
                    elif ev.type == pygame.WINDOWRESTORED:
                        minimized = False
                    elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and self.frameless:
                        winutils.start_window_drag(hwnd)

                if minimized:
                    time.sleep(0.05)
                    continue

                dt = max(clock.tick(self.fps) / 1000.0, 1e-3)
                with self._lock:
                    state, audio = self._state, self._audio

                fp = animator.update(min(dt, 0.05), state, audio)
                particles.update(dt, fp)
                frame = renderer.render(fp, particles, dt)
                if layered is not None:
                    layered.present(frame)
                    if not shown:
                        winutils.show_window(hwnd)
                        shown = True
                else:
                    pygame.display.flip()
        finally:
            if layered is not None:
                layered.close()
            try:
                renderer.release()
            except Exception:  # noqa: BLE001
                pass
            pygame.display.quit()
