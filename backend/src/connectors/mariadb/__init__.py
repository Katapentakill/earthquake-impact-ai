"""MariaDB, y también MySQL."""

from __future__ import annotations

from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import URL, make_url

from src.core.config import DatabaseSettings
from src.core.database import DatabaseConnector

DRIVER = "mysql+pymysql"


class MariaDbConnector(DatabaseConnector):
    """La base con la que nació el proyecto."""

    def create(self, settings: DatabaseSettings, options: dict[str, object]) -> Engine:
        """El motor, con el juego de caracteres completo."""
        arguments = {"charset": "utf8mb4", "connect_timeout": 10, **({} if settings.ssl == "off" else {"ssl": {}})}
        return create_engine(address(settings), connect_args=arguments, hide_parameters=True, **options)  # type: ignore[call-overload,no-any-return]


def address(settings: DatabaseSettings) -> URL:
    """La dirección, venga completa o por partes."""
    if settings.url is not None:
        return make_url(settings.url.get_secret_value()).set(drivername=DRIVER)
    return URL.create(
        DRIVER,
        username=settings.user,
        password=settings.secret(),
        host=settings.host,
        port=settings.port or 3306,
        database=settings.name,
    )
