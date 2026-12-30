"""Sin conexión abierta: la pantalla pregunta cada pocos segundos, así que no hay a quién avisar."""

from __future__ import annotations

from typing import Any

from src.modules.live.contracts import LiveChannel


class Poll(LiveChannel):
    """Para un servidor que duerme."""

    def publish(self, message: dict[str, Any]) -> None:
        """No hace nada."""
