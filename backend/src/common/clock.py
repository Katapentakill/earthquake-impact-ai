"""La hora, en un solo lugar: así las pruebas pueden fijarla."""

from __future__ import annotations

from datetime import UTC, datetime

from src.core.container import Injectable


@Injectable()
class Clock:
    """La hora universal, sin zona: así la guarda la base y así la entrega la API."""

    def now(self) -> datetime:
        """El momento actual."""
        return datetime.now(UTC).replace(tzinfo=None)
