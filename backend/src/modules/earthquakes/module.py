"""El módulo de los sismos."""

from __future__ import annotations

from src.core.container import Module
from src.modules.earthquakes.controller import EarthquakesController
from src.modules.earthquakes.service import EarthquakesService
from src.modules.earthquakes.services import EarthquakeCatalog, UsgsSource
from src.modules.impact import ImpactModule


@Module(
    imports=[ImpactModule],
    controllers=[EarthquakesController],
    providers=[UsgsSource, EarthquakesService, EarthquakeCatalog],
    exports=[UsgsSource, EarthquakesService, EarthquakeCatalog],
)
class EarthquakesModule:
    """El catálogo del USGS y sus consultas."""
