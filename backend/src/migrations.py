"""Deja la base al día. Repetirlo no cambia nada."""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config

from src.core.config import DatabaseSettings

INI = Path(__file__).resolve().parent.parent / "alembic.ini"


def migrate(settings: DatabaseSettings | None = None) -> None:
    """Aplica las migraciones que falten."""
    config = Config(str(INI))
    config.attributes["settings"] = settings or DatabaseSettings()
    command.upgrade(config, "head")
