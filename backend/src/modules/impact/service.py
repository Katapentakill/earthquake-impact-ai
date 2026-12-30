"""El impacto de cada sismo: se le pide a la IA y, si no puede, se estima por reglas."""

from __future__ import annotations

import logging
from collections.abc import Iterable

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from src.common import Clock
from src.core.config import AiSettings
from src.core.container import Injectable
from src.core.database import Database
from src.modules.impact.contracts import AiModel, AiUnavailable
from src.modules.impact.entities import AiUsage, Impact
from src.modules.impact.rules import Estimate, QuakeFacts, estimate_by_rules, fill_zeros, read_answer, system_message, user_message

log = logging.getLogger("monitor.impact")
# A veces el modelo devuelve algo que no se puede leer: se le pide de nuevo antes de pasar a las reglas.
READABLE_ATTEMPTS = 3


@Injectable()
class ImpactService:
    """Estima, guarda y entrega los impactos."""

    def __init__(self, database: Database, model: AiModel, settings: AiSettings, clock: Clock) -> None:
        self.database = database
        self.model = model
        self.settings = settings
        self.clock = clock

    @property
    def is_instant(self) -> bool:
        """¿Estimar no toma tiempo? Así es cuando se hace por reglas."""
        return not self.model.available

    def estimate(self, facts: QuakeFacts) -> list[Estimate]:
        """Siempre entrega algo. Se llama sin una transacción abierta: el modelo puede tardar un minuto."""
        if self.model.available and self._take_one_use():
            try:
                for _ in range(READABLE_ATTEMPTS):
                    if estimates := read_answer(self.model.complete(system_message(), user_message(facts))):
                        return fill_zeros(estimates, facts.magnitude, facts.depth_km)
                log.warning("La IA no dio una respuesta que se pueda leer: se estima por reglas")
            except AiUnavailable as error:
                log.warning("La IA no contestó (%s): se estima por reglas", error)
        return estimate_by_rules(facts.magnitude, facts.depth_km)

    def save(self, event_id: str, estimates: Iterable[Estimate]) -> None:
        """Guarda las estimaciones de un sismo."""
        now = self.clock.now()
        for e in estimates:
            self.database.session.add(
                Impact(
                    event_id=event_id,
                    country=e.country[:100],
                    cities=e.cities,
                    deaths=e.deaths,
                    injuries=e.injuries,
                    losses_usd=e.losses_usd,
                    level=e.level,
                    sources=e.sources,
                    reasoning=e.reasoning,
                    factors=e.factors,
                    building_code=e.building_code[:255] if e.building_code else None,
                    preparedness=e.preparedness[:50],
                    population_density=e.population_density[:50],
                    created_at=now,
                )
            )

    def of(self, event_ids: Iterable[str]) -> dict[str, list[Impact]]:
        """Los impactos de varios sismos, en una sola consulta."""
        found: dict[str, list[Impact]] = {}
        query = select(Impact).where(Impact.event_id.in_(list(event_ids))).order_by(Impact.id)
        for impact in self.database.session.scalars(query):
            found.setdefault(impact.event_id, []).append(impact)
        return found

    def _take_one_use(self) -> bool:
        """Cuenta un uso de la IA contra el tope del día. Falso si ya se llegó."""
        today = self.clock.now().date()
        count = update(AiUsage).where(AiUsage.day == today, AiUsage.uses < self.settings.daily_limit).values(uses=AiUsage.uses + 1)
        with self.database.unit_of_work() as session:
            if session.execute(count).rowcount:  # type: ignore[attr-defined]
                return True
            if session.get(AiUsage, today) is not None or self.settings.daily_limit == 0:
                log.info("Se llegó al tope de estimaciones con IA de hoy")
                return False
        try:
            with self.database.unit_of_work() as session:
                session.add(AiUsage(day=today, uses=1))
            return True
        except IntegrityError:  # otro servidor abrió el día en el mismo momento
            with self.database.unit_of_work() as session:
                return bool(session.execute(count).rowcount)  # type: ignore[attr-defined]
