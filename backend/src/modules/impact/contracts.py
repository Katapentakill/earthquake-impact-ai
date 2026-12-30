"""Lo que se le pide a un modelo de IA. Cada proveedor lo cumple en `src/connectors`."""

from __future__ import annotations

from abc import ABC, abstractmethod


class AiUnavailable(Exception):
    """El modelo no contestó. El impacto se estima por reglas."""


class AiModel(ABC):
    """Contesta un texto a una pregunta."""

    available: bool

    @abstractmethod
    def complete(self, system: str, user: str) -> str:
        """La respuesta. Lanza `AiUnavailable` si no la hay."""
