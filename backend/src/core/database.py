"""La base de datos: el contrato que cumple cada conector, el motor y una transacción por pedido o por tarea."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from sqlalchemy import Connection, Engine, MetaData, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool

from src.core.config import DatabaseSettings
from src.core.container import Injectable

log = logging.getLogger("monitor.db")


class Base(DeclarativeBase):
    """Base declarativa de todas las tablas."""

    metadata = MetaData()


class DatabaseConnector(ABC):
    """Lo que cambia de una base a otra: a qué dirección se conecta y con qué opciones."""

    @abstractmethod
    def create(self, settings: DatabaseSettings, options: dict[str, object]) -> Engine:
        """El motor listo para usar. `options` son las del núcleo, iguales para todas."""


def build_engine(connector: DatabaseConnector, settings: DatabaseSettings, *, keep: bool | None = None) -> Engine:
    """El motor con sus conexiones: se guardan para el pedido siguiente, o se cierran al terminar cada uno."""
    keep = settings.pool == "keep" if keep is None else keep
    pool: dict[str, object] = {"pool_pre_ping": True, "pool_recycle": 1800} if keep else {"poolclass": NullPool}
    return connector.create(settings, {"echo": settings.echo, **pool})


_current: ContextVar[Session | None] = ContextVar("unit_of_work", default=None)
_held: ContextVar[Connection | None] = ContextVar("connection", default=None)


@Injectable()
class Database:
    """El motor y la unidad de trabajo: guarda al terminar bien y deshace si algo falla."""

    def __init__(self, settings: DatabaseSettings, connector: DatabaseConnector) -> None:
        self.settings = settings
        self.engine = build_engine(connector, settings)
        self._factory = sessionmaker(expire_on_commit=False)

    @contextmanager
    def unit_of_work(self) -> Iterator[Session]:
        """Una transacción para todo el bloque; si ya hay una activa, se une a ella."""
        existing = _current.get()
        if existing is not None:
            yield existing
            return
        session = self._factory(bind=_held.get() or self.engine)
        token = _current.set(session)
        try:
            yield session
            session.commit()
        except BaseException:
            session.rollback()
            raise
        finally:
            _current.reset(token)
            session.close()

    @contextmanager
    def one_connection(self) -> Iterator[None]:
        """Todas las transacciones del bloque usan la misma conexión. Cada una guarda por su cuenta.

        Abrir una cuesta hasta medio segundo si la base está lejos, y con `DATABASE_POOL=none` ninguna se reutiliza.
        """
        if _held.get() is not None:
            yield
            return
        with self.engine.connect() as connection:
            token = _held.set(connection)
            try:
                yield
            finally:
                _held.reset(token)

    @property
    def session(self) -> Session:
        """La sesión de la unidad de trabajo activa."""
        session = _current.get()
        if session is None:
            raise RuntimeError("No hay una unidad de trabajo: en una tarea se usa `with database.unit_of_work():`")
        return session

    def ping(self) -> bool:
        """¿La base responde ahora?"""
        try:
            with self.engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            return True
        except Exception:
            log.warning("La base de datos no responde")
            return False

    def on_application_shutdown(self) -> None:
        """Cierra las conexiones al apagar."""
        self.engine.dispose()
