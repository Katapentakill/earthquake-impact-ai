"""Los sismos guardados: agregar los nuevos y repartir los que esperan su estimación."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from sqlalchemy import exists, or_, select, update

from src.common import Clock
from src.core.container import Injectable
from src.core.database import Database
from src.modules.earthquakes.entities import Earthquake
from src.modules.earthquakes.rules import impact_radius
from src.modules.earthquakes.services import UsgsSource
from src.modules.earthquakes.services.usgs import FoundQuake
from src.modules.impact import Impact, QuakeFacts

# Cuánto puede tardar una estimación. Pasado ese rato se da por cortada y otro la retoma.
TURN = timedelta(minutes=5)


@Injectable()
class EarthquakesService:
    """Lo que se guarda de los sismos."""

    def __init__(self, database: Database, source: UsgsSource, clock: Clock) -> None:
        self.database = database
        self.source = source
        self.clock = clock

    def add_new(self, quakes: list[FoundQuake]) -> list[str]:
        """Guarda los que todavía no están. Entrega cuáles eran nuevos."""
        session = self.database.session
        known = set(session.scalars(select(Earthquake.event_id).where(Earthquake.event_id.in_([q.event_id for q in quakes]))))
        new = {quake.event_id: quake for quake in quakes if quake.event_id not in known}
        for quake in new.values():
            session.add(
                Earthquake(
                    event_id=quake.event_id,
                    magnitude=Decimal(str(quake.magnitude)),
                    depth_km=Decimal(str(quake.depth_km)),
                    latitude=Decimal(str(quake.latitude)),
                    longitude=Decimal(str(quake.longitude)),
                    occurred_at=quake.occurred_at,
                    place=quake.place[:255],
                    radius_km=Decimal(str(impact_radius(quake.magnitude, quake.depth_km))),
                    source="USGS",
                    created_at=self.clock.now(),
                )
            )
        return list(new)

    def take_next_pending(self) -> tuple[str, QuakeFacts] | None:
        """El sismo más nuevo sin estimación, tomado para que nadie más lo estime a la vez. `None` si no queda ninguno."""
        session, now = self.database.session, self.clock.now()
        free = or_(Earthquake.taken_until.is_(None), Earthquake.taken_until < now)
        without_estimate = ~exists().where(Impact.event_id == Earthquake.event_id)
        query = select(Earthquake).where(free, without_estimate).order_by(Earthquake.occurred_at.desc()).limit(5)
        for quake in session.scalars(query):
            taken = session.execute(update(Earthquake).where(Earthquake.id == quake.id, free).values(taken_until=now + TURN))
            if taken.rowcount:  # type: ignore[attr-defined]
                return quake.event_id, facts_of(quake)
        return None


def facts_of(quake: Earthquake) -> QuakeFacts:
    """Lo que necesita saber quien estima el impacto."""
    return QuakeFacts(
        magnitude=float(quake.magnitude),
        depth_km=float(quake.depth_km),
        latitude=float(quake.latitude),
        longitude=float(quake.longitude),
        radius_km=float(quake.radius_km or 0),
        place=quake.place or "",
    )
