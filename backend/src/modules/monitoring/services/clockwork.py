"""El reloj del servidor siempre encendido: revisa el USGS cada cierto rato, en su propio hilo."""

from __future__ import annotations

import logging
import threading
from datetime import timedelta

from src.core.config import RefreshSettings
from src.core.container import Injectable
from src.modules.monitoring.service import MonitoringService

log = logging.getLogger("monitor.clock")


@Injectable()
class Clockwork:
    """Parte y se detiene con el servidor. Con `REFRESH=visit` no parte nunca."""

    def __init__(self, monitoring: MonitoringService, settings: RefreshSettings) -> None:
        self.monitoring = monitoring
        self.settings = settings
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def running(self) -> bool:
        """¿Está revisando?"""
        return self._thread is not None and self._thread.is_alive()

    def on_application_bootstrap(self) -> None:
        """Al encender."""
        if self.settings.mode == "loop":
            self._thread = threading.Thread(target=self._work, name="reloj", daemon=True)
            self._thread.start()

    def on_application_shutdown(self) -> None:
        """Al apagar."""
        self._stop.set()

    def _work(self) -> None:
        # Con varios servidores, la mitad del intervalo basta para que solo uno revise en cada vuelta.
        turn = timedelta(seconds=self.settings.interval_s / 2)
        while not self._stop.is_set():
            try:
                self.monitoring.run(turn)
            except Exception:
                log.exception("La revisión falló: se intenta en la próxima vuelta")
            self._stop.wait(self.settings.interval_s)
