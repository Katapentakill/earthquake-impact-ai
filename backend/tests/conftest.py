"""Lo que comparten las pruebas: una base limpia de cada tipo y el servidor completo con el USGS imitado."""

from __future__ import annotations

import json
import os
from collections.abc import Callable, Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import MetaData, text

from src.app_module import AppModule
from src.common import Clock
from src.connectors import database_connector
from src.core.config import AiSettings, AppSettings, DatabaseSettings, RefreshSettings, Settings, SourceSettings
from src.core.database import build_engine
from src.core.http import NestFactory
from src.migrations import migrate
from src.modules.earthquakes import UsgsSource
from src.modules.earthquakes.services.usgs import FoundQuake, read_feature
from src.modules.impact import AiModel

FOLDER = Path(__file__).parent / "contract"
RECORDED = json.loads((FOLDER / "recorded.json").read_text(encoding="utf-8"))
QUAKES = [q for f in json.loads((FOLDER / "usgs.json").read_text(encoding="utf-8"))["features"] if (q := read_feature(f))]
RECORDED_AT = datetime(2026, 12, 30, 4, 13, 50)
PORTS = {"postgres": 55432, "mariadb": 53306}


class FixedClock(Clock):
    """La hora en que se grabó el servidor anterior. Se puede adelantar."""

    def __init__(self) -> None:
        self.moment = RECORDED_AT

    def now(self) -> datetime:
        return self.moment


class FakeUsgs(UsgsSource):
    """Entrega los sismos fijos y recuerda qué se le pidió."""

    def __init__(self) -> None:
        self.quakes: list[FoundQuake] = list(QUAKES)
        self.asked: list[tuple[datetime, datetime]] = []

    def between(self, start: datetime, end: datetime) -> list[FoundQuake]:
        self.asked.append((start, end))
        return self.quakes


@pytest.fixture(params=list(PORTS))
def database(request: pytest.FixtureRequest) -> DatabaseSettings:
    """Cada prueba corre en las dos bases, y parte con la base vacía."""
    settings = DatabaseSettings(engine=request.param, host="127.0.0.1", port=PORTS[request.param], password="prueba", pool="none")
    engine = build_engine(database_connector(settings), settings)
    try:
        with engine.begin() as connection:
            found = MetaData()
            found.reflect(connection)
            found.drop_all(connection)
            if request.param == "postgres":
                connection.execute(text("DROP TABLE IF EXISTS alembic_version"))
    except Exception:
        if os.environ.get("REQUIRE_DATABASES"):
            raise
        pytest.skip("Las bases de prueba no están encendidas: docker compose -f tests/databases.yml up -d --wait")
    finally:
        engine.dispose()
    return settings


type Start = Callable[..., tuple[TestClient, FakeUsgs, FixedClock]]


@pytest.fixture
def start(database: DatabaseSettings) -> Iterator[Start]:
    """Enciende el servidor con la configuración que pida la prueba."""
    opened: list[TestClient] = []

    def _start(*, mode: str = "visit", live: str = "ws", model: AiModel | None = None, daily_limit: int = 200, tasks: bool = False) -> Any:
        migrate(database)
        usgs, clock = FakeUsgs(), FixedClock()
        settings = Settings(
            app=AppSettings(live=live, tasks_endpoint=tasks),
            database=database,
            source=SourceSettings(),
            refresh=RefreshSettings(REFRESH=mode),
            ai=AiSettings(HUGGINGFACE_API_TOKEN="", AI_DAILY_LIMIT=daily_limit),
        )
        overrides: dict[Any, Any] = {UsgsSource: usgs, Clock: clock, **({AiModel: model} if model else {})}
        client = TestClient(NestFactory.create(AppModule, settings=settings, overrides=overrides))
        client.__enter__()
        opened.append(client)
        return client, usgs, clock

    yield _start
    for client in opened:
        client.__exit__(None, None, None)
