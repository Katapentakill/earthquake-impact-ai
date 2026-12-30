"""El catálogo público del USGS: https://earthquake.usgs.gov/fdsnws/event/1/"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import httpx

from src.core.config import SourceSettings
from src.core.container import Injectable

log = logging.getLogger("monitor.usgs")


class SourceUnavailable(Exception):
    """El USGS no contestó."""


@dataclass(frozen=True)
class FoundQuake:
    """Un sismo tal como lo entrega el USGS."""

    event_id: str
    magnitude: float
    depth_km: float
    latitude: float
    longitude: float
    occurred_at: datetime
    place: str


@Injectable()
class UsgsSource:
    """Pide los sismos de un período."""

    def __init__(self, settings: SourceSettings) -> None:
        self.settings = settings

    def between(self, start: datetime, end: datetime) -> list[FoundQuake]:
        """Los sismos de la magnitud mínima o más, del más nuevo al más antiguo."""
        written = "%Y-%m-%dT%H:%M:%S"
        params: dict[str, str | float] = {
            "format": "geojson",
            "starttime": start.strftime(written),
            "endtime": end.strftime(written),
            "minmagnitude": self.settings.min_magnitude,
            "orderby": "time",
        }
        try:
            response = httpx.get(self.settings.usgs_api_url, params=params, timeout=self.settings.timeout_s)
            response.raise_for_status()
            features = response.json().get("features", [])
        except (httpx.HTTPError, ValueError) as error:
            raise SourceUnavailable(type(error).__name__) from error
        return [quake for feature in features if (quake := read_feature(feature))]


def read_feature(feature: dict[str, Any]) -> FoundQuake | None:
    """Un sismo del GeoJSON, o `None` si viene incompleto."""
    properties = feature.get("properties") or {}
    coordinates = (feature.get("geometry") or {}).get("coordinates") or []
    values = (*coordinates[:3], properties.get("mag"), properties.get("time"))
    if len(values) < 5 or None in values or not feature.get("id"):
        log.warning("Un sismo del USGS vino incompleto: %s", feature.get("id"))
        return None
    longitude, latitude, depth, magnitude, milliseconds = (float(value) for value in values if value is not None)
    return FoundQuake(
        event_id=feature["id"],
        magnitude=magnitude,
        depth_km=depth,
        latitude=latitude,
        longitude=longitude,
        # Sin fracciones de segundo: no todas las bases las guardan, y la fecha debe salir igual de cualquiera.
        occurred_at=datetime.fromtimestamp(milliseconds // 1000, UTC).replace(tzinfo=None),
        place=properties.get("place") or "",
    )
