"""El módulo raíz: aquí se conectan todos los demás, como `app.module.ts` en NestJS."""

from __future__ import annotations

from src.connectors import ConnectorsModule
from src.core.container import Module
from src.core.core_module import CoreModule
from src.modules.earthquakes import EarthquakesModule
from src.modules.impact import ImpactModule
from src.modules.monitoring import MonitoringModule


@Module(imports=[CoreModule, ConnectorsModule, ImpactModule, EarthquakesModule, MonitoringModule])
class AppModule:
    """La aplicación entera. La usan el servidor, los comandos y las pruebas."""
