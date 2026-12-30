"""Alembic: aplica las migraciones a la base configurada, con el mismo conector que usa el servidor."""

from __future__ import annotations

from alembic import context

import src.app_module  # noqa: F401  (importa los módulos y, con ellos, sus tablas)
from src.connectors import database_connector
from src.core.config import DatabaseSettings
from src.core.database import Base, build_engine


def run_migrations() -> None:
    """Todas en una transacción, donde la base lo permite."""
    settings = context.config.attributes.get("settings") or DatabaseSettings()
    engine = build_engine(database_connector(settings), settings, keep=False)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


run_migrations()
