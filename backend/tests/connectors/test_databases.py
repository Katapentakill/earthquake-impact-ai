"""Los turnos y la migración, con las mismas pruebas en las dos bases."""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path

from sqlalchemy import event, inspect, text

from src.connectors import database_connector
from src.core.config import DatabaseSettings
from src.core.database import Database, build_engine
from src.migrations import migrate
from src.modules.earthquakes import EarthquakesService
from src.modules.impact import AiModel, AiUnavailable
from src.modules.monitoring import MonitoringService
from tests.conftest import RECORDED_AT, Start

BEFORE = Path(__file__).parent / "before.sql"
ANSWER = {
    "pais": "Chile",
    "ciudades_afectadas": ["Ovalle"],
    "muertes_estimadas": 1,
    "heridos_estimados": 2,
    "perdidas_monetarias_usd": 3_000_000_000,
    "nivel_destruccion": "BAJO",
}


class FakeAi(AiModel):
    available = True

    def __init__(self, *answers: str | None) -> None:
        self.answers, self.asked = list(answers), 0

    def complete(self, system: str, user: str) -> str:
        self.asked += 1
        answer = self.answers.pop(0) if self.answers else json.dumps([ANSWER])
        if answer is None:
            raise AiUnavailable("caída")
        return answer


def get(client, token):
    return client.app.state.container.get(token)


def test_migrating_twice_changes_nothing(database: DatabaseSettings) -> None:
    migrate(database)
    migrate(database)
    engine = build_engine(database_connector(database), database)
    assert {"eventos_sismicos", "impactos_pais", "revision_usgs", "uso_ia"} <= set(inspect(engine).get_table_names())
    engine.dispose()


def test_a_base_of_the_previous_version_keeps_its_quakes(database: DatabaseSettings, start: Start) -> None:
    if database.engine != "mariadb":
        return
    engine = build_engine(database_connector(database), database)
    with engine.begin() as connection:
        for order in BEFORE.read_text(encoding="utf-8").split(";"):
            if order.strip():
                connection.execute(text(order))
        connection.execute(
            text(
                "INSERT INTO eventos_sismicos (event_id, magnitud, profundidad, latitud, longitud, fecha_utc, lugar, radio_afectacion_km) VALUES ('viejo', 6.1, 30, -30, -71, '2026-12-29 10:00:00', 'Ovalle', 200)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO impactos_pais (event_id, pais, ciudades_afectadas, muertes_estimadas, nivel_destruccion, fuentes_inferidas) VALUES ('viejo', 'Chile', '[\"Ovalle\"]', 7, 'ALTO', '[\"USGS PAGER\"]')"
            )
        )
    engine.dispose()
    client, usgs, _ = start()
    usgs.quakes = []
    [event] = client.get("/api/events/").json()["events"]
    assert (event["event_id"], event["nivel_destruccion"], event["muertes_estimadas"], event["estimacion"]) == ("viejo", "ALTO", 7, "ia")


def test_a_quake_is_estimated_by_only_one_at_a_time(start: Start) -> None:
    client, usgs, clock = start(model=FakeAi())
    get(client, MonitoringService).check(timedelta(0))
    service, database = get(client, EarthquakesService), get(client, Database)
    taken = []
    for _ in usgs.quakes:
        with database.unit_of_work():
            taken.append(service.take_next_pending()[0])
    assert len(set(taken)) == len(usgs.quakes)
    with database.unit_of_work():
        assert service.take_next_pending() is None
    # Quien lo tomó se cortó a la mitad: pasado un rato, otro lo retoma. Primero, el más nuevo.
    clock.moment += timedelta(minutes=6)
    with database.unit_of_work():
        assert service.take_next_pending()[0] == "us7000aaa1"


def test_sleeping_a_visit_looks_for_quakes_and_the_next_ones_estimate_one_by_one(start: Start) -> None:
    model = FakeAi()
    client, usgs, _ = start(model=model)

    def waiting():
        return sum(e["estimando"] for e in client.get("/api/events/").json()["events"])

    assert (waiting(), model.asked) == (8, 0)
    assert (waiting(), model.asked) == (7, 1)
    assert (waiting(), model.asked) == (6, 2)
    assert len(usgs.asked) == 1


def test_a_visit_opens_only_one_connection(start: Start) -> None:
    client, *_ = start()
    opened: list[object] = []
    event.listen(get(client, Database).engine, "connect", lambda connection, _: opened.append(connection))
    first = client.get("/api/events/").json()["events"]
    assert (len(first), sum(e["estimando"] for e in first), len(opened)) == (8, 0, 1)
    client.get("/api/events/")
    assert len(opened) == 2


def test_always_on_a_visit_does_nothing_by_itself(start: Start) -> None:
    client, usgs, _ = start(mode="loop")
    while len(client.get("/api/events/").json()["events"]) < 8:
        pass
    asked = len(usgs.asked)
    client.get("/api/events/")
    assert len(usgs.asked) == asked == 1


def test_after_a_long_sleep_nothing_is_lost(start: Start) -> None:
    client, usgs, clock = start()
    client.get("/api/events/")
    clock.moment += timedelta(days=9)
    client.get("/api/events/")
    clock.moment += timedelta(days=90)
    client.get("/api/events/")
    starts = [clock_start for clock_start, _ in usgs.asked]
    assert starts == [RECORDED_AT - timedelta(hours=24), RECORDED_AT, RECORDED_AT + timedelta(days=99 - 30)]


def test_the_daily_limit_of_the_ai_is_respected(start: Start) -> None:
    model = FakeAi()
    client, *_ = start(model=model, daily_limit=3)
    assert client.post("/api/events/process").json()["processed_count"] == 8
    kinds = [e["estimacion"] for e in client.get("/api/events/").json()["events"]]
    assert (model.asked, kinds.count("ia"), kinds.count("reglas")) == (3, 3, 5)


def test_an_unreadable_answer_is_asked_again_and_a_fallen_ai_uses_the_rules(start: Start) -> None:
    model = FakeAi("no es una lista", json.dumps([ANSWER]), None)
    client, usgs, _ = start(model=model)
    usgs.quakes = usgs.quakes[:2]
    client.post("/api/events/process")
    first, second = client.get("/api/events/").json()["events"]
    assert (first["estimacion"], first["perdidas_monetarias_usd"], second["estimacion"]) == ("ia", 3_000_000_000, "reglas")


def test_asking_by_hand_many_times_does_not_flood_the_usgs(start: Start) -> None:
    client, usgs, _ = start()
    for _ in range(5):
        client.post("/api/events/process")
    assert len(usgs.asked) == 1


def test_the_tasks_address_only_exists_where_it_is_turned_on(start: Start) -> None:
    client, *_ = start()
    assert client.post("/tasks", json={"task": "refresh"}).status_code == 404
    client, *_ = start(tasks=True)
    assert client.post("/tasks", json={"task": "refresh"}).json() == {"done": True, "estimated": 8}
    assert client.post("/tasks", json={"task": "migrate"}).json() == {"done": True}
    assert client.post("/tasks", json={"task": "borrar"}).status_code == 422
