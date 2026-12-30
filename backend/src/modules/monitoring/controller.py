"""La lista de sismos, la salud y la revisión del USGS."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import HTTPException, Query
from pydantic import BaseModel

from src.common import Clock, Controller, Get, Post, WithoutTransaction
from src.core.config import AppSettings, DatabaseSettings, RefreshSettings, SourceSettings
from src.core.database import Database
from src.migrations import migrate
from src.modules.earthquakes import EarthquakeCatalog
from src.modules.monitoring.service import MonitoringService
from src.modules.monitoring.services import Clockwork


@Controller("/api/events", tags=["events"])
class EventsController:
    """La lista vive aquí porque abrirla puede ser la señal para buscar sismos nuevos."""

    def __init__(self, database: Database, catalog: EarthquakeCatalog, monitoring: MonitoringService) -> None:
        self.database = database
        self.catalog = catalog
        self.monitoring = monitoring

    @Get("/", summary="Los sismos de un filtro, del más nuevo al más antiguo")
    @WithoutTransaction()
    def page(
        self,
        limit: Annotated[int, Query(ge=1, le=500)] = 50,
        offset: Annotated[int, Query(ge=0)] = 0,
        min_magnitude: Annotated[float | None, Query(ge=0, le=10)] = None,
        max_magnitude: Annotated[float | None, Query(ge=0, le=10)] = None,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict[str, Any]:
        start, end = _moment(start_date, "start_date"), _moment(end_date, "end_date")
        with self.database.one_connection():
            self.monitoring.on_visit()
            with self.database.unit_of_work():
                return self.catalog.page(
                    limit=limit, offset=offset, min_magnitude=min_magnitude, max_magnitude=max_magnitude, start=start, end=end
                )

    @Post("/process", summary="Buscar sismos nuevos ahora")
    @WithoutTransaction()
    def process(self) -> dict[str, Any]:
        done = self.monitoring.run()
        return {"message": "Processing completed", "processed_count": len(done), "event_ids": done}


@Controller(tags=["status"])
class StatusController:
    """Cómo está el servidor. No consulta la base: despertarla solo para esto no tiene sentido."""

    def __init__(self, app: AppSettings, source: SourceSettings, refresh: RefreshSettings, clockwork: Clockwork, clock: Clock) -> None:
        self.app = app
        self.source = source
        self.refresh = refresh
        self.clockwork = clockwork
        self.clock = clock

    @Get("/", summary="Qué es esto")
    @WithoutTransaction()
    def root(self) -> dict[str, Any]:
        endpoints = {"events": "/api/events", "websocket": "/ws", "docs": "/docs"}
        return {"message": "Seismic Monitoring System API", "version": "2.0.0", "endpoints": endpoints}

    @Get("/health", summary="El servidor contesta")
    @WithoutTransaction()
    def health(self) -> dict[str, Any]:
        return {
            "status": "healthy",
            "timestamp": self.clock.now().isoformat(),
            # Cómo recibe la pantalla lo nuevo: por WebSocket, o preguntando cada pocos segundos.
            "live": self.app.live,
            "polling": {
                "active": self._active,
                "interval_seconds": self.refresh.interval_s,
                "min_magnitude": self.source.min_magnitude,
            },
            "api": {"usgs": self.source.usgs_api_url},
        }

    @Get("/polling-status", summary="Cada cuánto se revisa el USGS")
    @WithoutTransaction()
    def polling_status(self) -> dict[str, Any]:
        when = f"every {self.refresh.interval_s} seconds" if self.refresh.mode == "loop" else "when someone opens the page"
        return {
            "polling_active": self._active,
            "message": "✅ Polling is ACTIVE and running" if self._active else "❌ Polling is NOT running",
            "polling_interval_seconds": self.refresh.interval_s,
            "description": f"USGS API is checked {when} for new earthquakes with magnitude >= {self.source.min_magnitude}",
        }

    @property
    def _active(self) -> bool:
        return self.refresh.mode == "visit" or self.clockwork.running


class TaskDto(BaseModel):
    """Una tarea programada."""

    task: Literal["refresh", "migrate"]


@Controller(tags=["tasks"])
class TasksController:
    """Las tareas que pide AWS cuando el servidor duerme. En los demás lugares son comandos, y esta dirección no existe."""

    def __init__(self, app: AppSettings, database: DatabaseSettings, monitoring: MonitoringService) -> None:
        self.app = app
        self.database = database
        self.monitoring = monitoring

    @Post("/tasks", public=False)
    @WithoutTransaction()
    def run(self, body: TaskDto) -> dict[str, Any]:
        if not self.app.tasks_endpoint:
            raise HTTPException(status_code=404)
        if body.task == "migrate":
            migrate(self.database)
            return {"done": True}
        return {"done": True, "estimated": len(self.monitoring.run())}


def _moment(text: str | None, name: str) -> datetime | None:
    if not text:
        return None
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid {name} format") from None
