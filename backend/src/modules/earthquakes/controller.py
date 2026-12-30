"""`/api/events`: un sismo, los de un país y las cifras. La lista está en `monitoring`, porque abrirla puede hacer que se busquen sismos nuevos."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import HTTPException, Query

from src.common import Controller, Get
from src.modules.earthquakes.services import EarthquakeCatalog


@Controller("/api/events", tags=["events"])
class EarthquakesController:
    """Solo lectura."""

    def __init__(self, catalog: EarthquakeCatalog) -> None:
        self.catalog = catalog

    @Get("/{event_id}", summary="Un sismo con todos sus impactos")
    def detail(self, event_id: str) -> dict[str, Any]:
        if (found := self.catalog.detail(event_id)) is None:
            raise HTTPException(status_code=404, detail="Event not found")
        return found

    @Get("/country/{country_name}", summary="Los sismos que afectaron a un país")
    def by_country(
        self, country_name: str, limit: Annotated[int, Query(ge=1, le=500)] = 50, offset: Annotated[int, Query(ge=0)] = 0
    ) -> dict[str, Any]:
        return self.catalog.by_country(country_name, limit=limit, offset=offset)

    @Get("/stats/summary", summary="Las cifras de los últimos días")
    def statistics(self, days: Annotated[int, Query(ge=1, le=365)] = 30) -> dict[str, Any]:
        return self.catalog.statistics(days)
