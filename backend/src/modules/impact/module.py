"""El módulo del impacto."""

from __future__ import annotations

from src.core.container import Module
from src.modules.impact.service import ImpactService


@Module(providers=[ImpactService], exports=[ImpactService])
class ImpactModule:
    """Cuánto daño pudo causar cada sismo."""
