"""El trabajo del Monitor: buscar sismos nuevos, guardarlos y estimar su impacto."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from sqlalchemy import or_, update

from src.common import Clock
from src.core.config import RefreshSettings
from src.core.container import Injectable
from src.core.database import Database
from src.modules.earthquakes import EarthquakeCatalog, EarthquakesService, SourceUnavailable, UsgsSource
from src.modules.impact import ImpactService
from src.modules.live import LiveChannel
from src.modules.monitoring.entities import SourceCheck

log = logging.getLogger("monitor.check")

# El USGS corrige y agrega sismos con horas de atraso: siempre se mira al menos un día hacia atrás.
LOOK_BACK = timedelta(hours=24)
# Después de una pausa larga no se pide más que esto.
LONGEST_GAP = timedelta(days=30)
# Cada cuánto, como mínimo, alguien puede pedir una revisión a mano.
BY_HAND = timedelta(seconds=30)


@Injectable()
class MonitoringService:
    """Revisa y estima. Lo llaman el reloj del servidor, una visita, o una tarea programada."""

    def __init__(
        self,
        database: Database,
        source: UsgsSource,
        earthquakes: EarthquakesService,
        catalog: EarthquakeCatalog,
        impacts: ImpactService,
        live: LiveChannel,
        settings: RefreshSettings,
        clock: Clock,
    ) -> None:
        self.database = database
        self.source = source
        self.earthquakes = earthquakes
        self.catalog = catalog
        self.impacts = impacts
        self.live = live
        self.settings = settings
        self.clock = clock

    def run(self, at_most_every: timedelta = BY_HAND) -> list[str]:
        """Una vuelta completa. Entrega los sismos que quedaron estimados."""
        with self.database.one_connection():
            self.check(at_most_every)
            return self.estimate_pending()

    def on_visit(self) -> None:
        """Alguien abrió la lista. Con el servidor siempre encendido no hace nada: ya hay un reloj que revisa.

        Con uno que duerme, hace un poco en cada pedido para no dejar esperando a quien mira: primero busca los nuevos, y en los
        pedidos siguientes, que la pantalla repite sola, estima de a uno.
        """
        if self.settings.mode != "visit":
            return
        if self.check(timedelta(seconds=self.settings.interval_s)) and not self.impacts.is_instant:
            return
        self.estimate_pending(None if self.impacts.is_instant else 1)

    def check(self, at_most_every: timedelta) -> list[str]:
        """Busca sismos nuevos, si a nadie le tocó hace poco. Entrega los que se agregaron."""
        with self.database.unit_of_work():
            start = self._take_turn(at_most_every)
        if start is None:
            return []
        now = self.clock.now()
        try:
            found = self.source.between(start, now)
        except SourceUnavailable as error:
            log.warning("El USGS no contestó (%s): se intenta en la próxima vuelta", error)
            return []
        with self.database.unit_of_work() as session:
            added = self.earthquakes.add_new(found)
            session.execute(update(SourceCheck).values(complete_until=now))
        log.info("El USGS entregó %s sismos: %s nuevos", len(found), len(added))
        for event_id in added:
            self._announce(event_id)
        return added

    def estimate_pending(self, at_most: int | None = None) -> list[str]:
        """Estima los que esperan, del más nuevo al más antiguo."""
        done: list[str] = []
        while at_most is None or len(done) < at_most:
            with self.database.unit_of_work():
                pending = self.earthquakes.take_next_pending()
            if pending is None:
                break
            event_id, facts = pending
            estimates = self.impacts.estimate(facts)
            with self.database.unit_of_work():
                self.impacts.save(event_id, estimates)
            done.append(event_id)
            self._announce(event_id)
        return done

    def _take_turn(self, at_most_every: timedelta) -> datetime | None:
        """Desde cuándo pedir, o `None` si otro revisó hace poco. La base decide, así dos servidores no revisan a la vez."""
        session, now = self.database.session, self.clock.now()
        due = or_(SourceCheck.started_at.is_(None), SourceCheck.started_at <= now - at_most_every)
        if not session.execute(update(SourceCheck).where(due).values(started_at=now)).rowcount:  # type: ignore[attr-defined]
            return None
        check = session.get(SourceCheck, 1, populate_existing=True)
        last = check.complete_until if check else None
        return max(now - LONGEST_GAP, min(now - LOOK_BACK, last or now))

    def _announce(self, event_id: str) -> None:
        """Avisa a las pantallas dos veces por sismo: al guardarlo y al terminar su estimación."""
        with self.database.unit_of_work():
            found = self.catalog.detail(event_id)
        if found:
            self.live.publish({"type": "new_earthquake", "data": found})
