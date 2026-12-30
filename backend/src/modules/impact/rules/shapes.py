"""Las formas con que trabajan las reglas."""

from __future__ import annotations

from dataclasses import dataclass, field

LEVELS = ("BAJO", "MODERADO", "ALTO", "CATASTROFICO")


@dataclass(frozen=True)
class QuakeFacts:
    """Lo que se sabe de un sismo al estimar su impacto."""

    magnitude: float
    depth_km: float
    latitude: float
    longitude: float
    radius_km: float
    place: str


@dataclass
class Estimate:
    """El impacto estimado en un país."""

    country: str
    cities: list[str]
    deaths: int
    injuries: int
    losses_usd: int
    level: str
    sources: list[str] = field(default_factory=list)
    reasoning: str | None = None
    factors: list[str] = field(default_factory=list)
    building_code: str | None = None
    preparedness: str = "Media"
    population_density: str = "Media"
