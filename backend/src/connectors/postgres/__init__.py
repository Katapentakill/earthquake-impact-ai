"""PostgreSQL: el de Docker, Supabase, RDS y Aurora."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

import psycopg
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import URL, make_url

from src.core.config import DatabaseSettings
from src.core.database import DatabaseConnector

DRIVER = "postgresql+psycopg"
SSL = {"off": "prefer", "require": "require", "verify": "verify-full"}
# Una base dormida demora unos 15 segundos en despertar, y más de 30 después de un día. Mientras despierta puede cortar la conexión.
WAKE_TIMEOUT_S = 45
ATTEMPTS = 4
PAUSE_S = 2.0

type Credential = Callable[[str, int, str], str]


class PostgresConnector(DatabaseConnector):
    """`credential` entrega la clave en cada conexión, para las que duran poco. Sin ella se usa la de la configuración."""

    def __init__(self, credential: Credential | None = None) -> None:
        self.credential = credential

    def create(self, settings: DatabaseSettings, options: dict[str, object]) -> Engine:
        """El motor, que en cada conexión nueva pide la clave si es de las que duran poco, e insiste si la base está despertando."""
        arguments: dict[str, Any] = {
            "connect_timeout": WAKE_TIMEOUT_S,
            "sslmode": SSL[settings.ssl],
            # Los repartidores de conexiones, como el de Supabase, no conservan las consultas preparadas.
            "prepare_threshold": None,
        }
        if settings.ssl == "verify":
            arguments["sslrootcert"] = "system"
        engine = create_engine(address(settings), connect_args=arguments, hide_parameters=True, **options)  # type: ignore[call-overload]
        attempts = ATTEMPTS if settings.pool == "none" else 1

        @event.listens_for(engine, "do_connect")
        def connect(dialect: Any, _: Any, positional: list[Any], named: dict[str, Any]) -> Any:
            for attempt in range(1, attempts + 1):
                if self.credential is not None:
                    named["password"] = self.credential(named["host"], int(named["port"]), named["user"])
                try:
                    return dialect.connect(*positional, **named)
                except psycopg.OperationalError as error:
                    if attempt == attempts or rejected(error):
                        raise
                    time.sleep(PAUSE_S)
            raise AssertionError("inalcanzable")

        return engine


def rejected(error: psycopg.OperationalError) -> bool:
    """La base contestó que no: insistir no sirve."""
    return any(reason in str(error) for reason in ("authentication failed", "does not exist", "permission denied"))


def address(settings: DatabaseSettings) -> URL:
    """La dirección, venga completa o por partes."""
    if settings.url is not None:
        return make_url(settings.url.get_secret_value()).set(drivername=DRIVER)
    return URL.create(
        DRIVER,
        username=settings.user,
        password=settings.secret(),
        host=settings.host,
        port=settings.port or 5432,
        database=settings.name,
    )
