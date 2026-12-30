"""Avisos por WebSocket, en `/ws`. Las conexiones viven en la memoria de este proceso."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from src.modules.live.contracts import LiveChannel

log = logging.getLogger("monitor.live")


class WebSockets(LiveChannel):
    """Guarda quién está mirando y les envía cada aviso."""

    def __init__(self) -> None:
        self._viewers: dict[WebSocket, asyncio.AbstractEventLoop] = {}

    def mount(self, app: FastAPI) -> None:
        """Publica la dirección en el servidor."""
        app.add_api_websocket_route("/ws", self._serve)

    def publish(self, message: dict[str, Any]) -> None:
        """Envía el aviso a todos. Se llama desde el hilo que revisa el USGS, no desde el del servidor web."""
        for viewer, loop in list(self._viewers.items()):
            asyncio.run_coroutine_threadsafe(self._send(viewer, {**message, "timestamp": loop.time()}), loop)

    async def _serve(self, viewer: WebSocket) -> None:
        await viewer.accept()
        loop = asyncio.get_running_loop()
        self._viewers[viewer] = loop
        try:
            welcome = {"type": "connection", "message": "Connected to seismic monitoring system"}
            await viewer.send_json({**welcome, "timestamp": loop.time()})
            while True:
                text = await viewer.receive_text()
                await viewer.send_json({"type": "pong"} if text == "ping" else {"type": "echo", "data": text})
        except WebSocketDisconnect:
            log.debug("Una pantalla se desconectó")
        finally:
            self._viewers.pop(viewer, None)

    async def _send(self, viewer: WebSocket, message: dict[str, Any]) -> None:
        try:
            await viewer.send_json(message)
        except Exception:
            self._viewers.pop(viewer, None)
