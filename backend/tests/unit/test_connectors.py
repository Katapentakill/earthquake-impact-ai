"""Qué herramienta se elige, y qué dice cuando falta algo. Sin red."""

import json
from pathlib import Path

import httpx
import psycopg
import pytest
from pydantic import ValidationError

from src.connectors import ai_model, database_connector, live_channel
from src.connectors.huggingface import HuggingFace
from src.connectors.postgres import PostgresConnector, address, rejected
from src.core.config import AiSettings, AppSettings, ConfigError, DatabaseSettings
from src.core.database import build_engine
from src.modules.earthquakes.services.usgs import read_feature
from src.modules.impact import AiUnavailable

FAKE = "hf_" + "x" * 34


def ai(**values):
    return AiSettings(_env_file=None, **values)


def test_the_configuration_says_what_is_missing(monkeypatch):
    for name in ("DATABASE_HOST", "DATABASE_URL"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(ValidationError, match="DATABASE_HOST o DATABASE_URL"):
        DatabaseSettings()


def test_a_whole_address_and_its_parts_give_the_same():
    parts = DatabaseSettings(host="db", name="monitor", user="yo", password="cla/ve")
    whole = DatabaseSettings(url="postgresql://yo:cla%2Fve@db:5432/monitor")
    assert address(parts) == address(whole)


def test_the_password_can_come_from_a_file(tmp_path: Path):
    (tmp_path / "clave").write_text("secreta\n", encoding="utf-8")
    assert address(DatabaseSettings(host="db", password_file=tmp_path / "clave")).password == "secreta"


def test_each_engine_has_its_connector():
    assert type(database_connector(DatabaseSettings(host="db", engine="mariadb"))).__name__ == "MariaDbConnector"
    assert isinstance(database_connector(DatabaseSettings(host="db")), PostgresConnector)


def test_a_short_lived_permission_is_asked_for_on_each_connection(monkeypatch):
    asked, used = [], []
    monkeypatch.setattr("src.connectors.postgres.PAUSE_S", 0)

    def refuse(self, *positional, **named):
        used.append(named["password"])
        raise psycopg.OperationalError("server closed the connection unexpectedly")

    monkeypatch.setattr("sqlalchemy.dialects.postgresql.psycopg.PGDialect_psycopg.connect", refuse)
    settings = DatabaseSettings(host="dormida", auth="iam", pool="none", ssl="verify")
    engine = build_engine(PostgresConnector(lambda host, port, user: asked.append((host, port, user)) or f"permiso-{len(asked)}"), settings)
    with pytest.raises(Exception, match="closed the connection"):
        engine.connect()
    assert used == ["permiso-1", "permiso-2", "permiso-3", "permiso-4"]
    assert asked[0] == ("dormida", 5432, "monitor")


def test_a_rejected_login_is_not_retried():
    assert rejected(psycopg.OperationalError('FATAL: password authentication failed for user "x"'))
    assert not rejected(psycopg.OperationalError("connection reset by peer"))


def test_without_a_key_there_is_no_ai_and_a_wrong_one_is_named():
    assert not ai_model(ai(HUGGINGFACE_API_TOKEN="  ")).available
    assert ai_model(ai(HUGGINGFACE_API_TOKEN=FAKE)).available
    with pytest.raises(ConfigError, match="HUGGINGFACE_API_TOKEN"):
        ai_model(ai(HUGGINGFACE_API_TOKEN="hf_your_token_here"))


def test_how_news_are_announced_is_chosen():
    assert type(live_channel(AppSettings(live="poll"))).__name__ == "Poll"
    assert type(live_channel(AppSettings())).__name__ == "WebSockets"


def test_hugging_face_answers_waits_and_gives_up(monkeypatch):
    monkeypatch.setattr("src.connectors.huggingface.LOADING_PAUSE_S", 0)
    answers = [httpx.Response(503), httpx.Response(200, json={"choices": [{"message": {"content": "hola"}}]})]
    seen = []

    def reply(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return answers.pop(0)

    assert HuggingFace(FAKE, ai(), httpx.MockTransport(reply)).complete("sistema", "pregunta") == "hola"
    assert [m["content"] for m in seen[0]["messages"]] == ["sistema", "pregunta"]
    with pytest.raises(AiUnavailable, match="401"):
        HuggingFace(FAKE, ai(), httpx.MockTransport(lambda _: httpx.Response(401))).complete("", "")


def test_an_incomplete_quake_is_ignored():
    good = {"id": "us1", "properties": {"mag": 5, "place": None, "time": 0}, "geometry": {"coordinates": [-70, -20, 0]}}
    assert read_feature(good).depth_km == 0
    assert read_feature({**good, "properties": {"mag": 5, "time": 1_798_602_490_847}}).occurred_at.isoformat() == "2026-12-30T03:48:10"
    for wrong in (
        {**good, "id": ""},
        {**good, "geometry": None},
        {**good, "properties": {"mag": None, "time": 0}},
        {**good, "geometry": {"coordinates": [1, 2]}},
    ):
        assert read_feature(wrong) is None
