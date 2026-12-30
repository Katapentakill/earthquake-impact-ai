"""Sin modelo de IA: el impacto se estima por reglas."""

from __future__ import annotations

from src.modules.impact.contracts import AiModel, AiUnavailable


class WithoutAi(AiModel):
    """Se usa cuando no hay una clave."""

    available = False

    def complete(self, system: str, user: str) -> str:
        """Nunca contesta."""
        raise AiUnavailable("no hay un modelo configurado")
