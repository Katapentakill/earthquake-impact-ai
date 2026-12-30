"""CoreModule: lo que todos los módulos pueden inyectar. Es global."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from src.common import Clock
from src.core.config import AiSettings, AppSettings, DatabaseSettings, RefreshSettings, Settings, SourceSettings
from src.core.container import Module, Provide
from src.core.database import Database

_AREAS: dict[type, str] = {
    AppSettings: "app",
    DatabaseSettings: "database",
    SourceSettings: "source",
    RefreshSettings: "refresh",
    AiSettings: "ai",
}


def _area(name: str) -> Callable[[Settings], Any]:
    return lambda settings: getattr(settings, name)


@Module(
    providers=[
        Provide(Settings, use_factory=Settings),
        *[Provide(cls, use_factory=_area(name), inject=(Settings,)) for cls, name in _AREAS.items()],
        Clock,
        Database,
    ],
    exports=[Settings, *_AREAS, Clock, Database],
    is_global=True,
)
class CoreModule:
    """Global: no hace falta importarlo."""
