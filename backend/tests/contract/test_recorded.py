"""El servidor responde lo mismo que el anterior: así la web y la aplicación del celular siguen igual, con cualquiera de las dos bases."""

from __future__ import annotations

from typing import Any

from tests.conftest import RECORDED, Start

ANSWERS = [r for r in RECORDED["recorded"] if r["path"] not in ("/", "/health", "/polling-status")]
# Al estar guardados en el mismo segundo, el servidor anterior los entregaba en cualquier orden.
WITHOUT_ORDER = "/api/events/country/"


def test_every_answer_is_the_same(start: Start) -> None:
    client, *_ = start()
    assert client.get("/api/events/").status_code == 200
    for recorded in ANSWERS:
        response = client.request(recorded["method"], recorded["path"])
        assert response.status_code == recorded["status"], recorded["path"]
        if recorded["path"].startswith(WITHOUT_ORDER) and "limit" in recorded["path"]:
            assert _shape(response.json()) == _shape(recorded["body"])
        elif recorded["path"].startswith(WITHOUT_ORDER):
            assert _sorted(response.json()) == _sorted(recorded["body"])
        elif recorded["status"] == 422:
            # FastAPI ya no agrega el enlace a la documentación del error.
            before = [{key: value for key, value in e.items() if key != "url"} for e in recorded["body"]["detail"]]
            assert response.json() == {"detail": before}, recorded["path"]
        else:
            assert response.json() == recorded["body"], recorded["path"]


def test_health_keeps_what_is_used_and_no_longer_names_the_database(start: Start) -> None:
    client, *_ = start()
    health = client.get("/health").json()
    before = next(r["body"] for r in RECORDED["recorded"] if r["path"] == "/health")
    assert health["status"] == before["status"]
    assert health["polling"] == before["polling"]
    assert health["live"] == "ws"
    assert "database" not in health


def test_the_live_messages_are_the_same(start: Start) -> None:
    client, *_ = start()
    with client.websocket_connect("/ws") as socket:
        seen = [socket.receive_json()]
        for text in ("ping", "hola"):
            socket.send_text(text)
            seen.append(socket.receive_json())
        assert [_without_time(m) for m in seen] == [_without_time(m) for m in RECORDED["live"]]
        client.get("/api/events/")
        news = socket.receive_json()
    assert news["type"] == "new_earthquake"
    assert news["data"]["event"]["estimando"] is True
    assert news["data"]["impacts"] == []


def _without_time(message: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in message.items() if key != "timestamp"}


def _sorted(body: dict[str, Any]) -> dict[str, Any]:
    return {**body, "results": sorted(body["results"], key=lambda r: r["event"]["event_id"])}


def _shape(body: dict[str, Any]) -> Any:
    return body["country"], body["total"], [sorted(r["event"]) + sorted(r["impact"]) for r in body["results"]]
