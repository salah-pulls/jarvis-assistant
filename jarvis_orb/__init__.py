"""jarvis_orb - orbe de plasma con partículas, estelas y bloom (OpenGL) para asistentes de voz."""
from .renderer import RenderConfig
from .state import PROFILES, OrbState, Profile
from .ui import OrbUI

__all__ = ["OrbUI", "OrbState", "Profile", "PROFILES", "RenderConfig"]
