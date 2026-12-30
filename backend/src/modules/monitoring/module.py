"""El módulo que hace trabajar al Monitor."""

from __future__ import annotations

from src.core.container import Module
from src.modules.earthquakes import EarthquakesModule
from src.modules.impact import ImpactModule
from src.modules.monitoring.controller import EventsController, StatusController, TasksController
from src.modules.monitoring.service import MonitoringService
from src.modules.monitoring.services import Clockwork


@Module(
    imports=[EarthquakesModule, ImpactModule],
    controllers=[EventsController, StatusController, TasksController],
    providers=[MonitoringService, Clockwork],
    exports=[MonitoringService],
)
class MonitoringModule:
    """Busca sismos nuevos, los hace estimar y avisa."""
