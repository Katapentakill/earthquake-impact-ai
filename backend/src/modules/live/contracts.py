"""Lo que el Monitor necesita para avisar lo nuevo. Cada herramienta lo cumple en `src/connectors`."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from fastapi import FastAPI


class LiveChannel(ABC):
    """Avisa a las pantallas abiertas."""

    @abstractmethod
    def publish(self, message: dict[str, Any]) -> None:
        """Envía un aviso a todas."""

    def mount(self, app: FastAPI) -> None:  # noqa: B027  (es opcional a propósito)
        """Publica una dirección en el servidor web, si la necesita."""
