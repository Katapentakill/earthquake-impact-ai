"""Lo que se consulta de los sismos. Las claves de cada respuesta son las que ya usan la web y la aplicación del celular."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import desc, func, select

from src.common import Clock
from src.core.container import Injectable
from src.core.database import Database
from src.modules.earthquakes.entities import Earthquake
from src.modules.impact import Impact, ImpactService, summarize


@Injectable()
class EarthquakeCatalog:
    """Las consultas."""

    def __init__(self, database: Database, impacts: ImpactService, clock: Clock) -> None:
        self.database = database
        self.impacts = impacts
        self.clock = clock

    def page(
        self,
        *,
        limit: int,
        offset: int,
        min_magnitude: float | None = None,
        max_magnitude: float | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> dict[str, Any]:
        """Los sismos de un filtro, del más nuevo al más antiguo, con el resumen de su impacto."""
        query = select(Earthquake)
        for condition in (
            min_magnitude is not None and Earthquake.magnitude >= min_magnitude,
            max_magnitude is not None and Earthquake.magnitude <= max_magnitude,
            start is not None and Earthquake.occurred_at >= start,
            end is not None and Earthquake.occurred_at <= end,
        ):
            if condition is not False:
                query = query.where(condition)
        query = query.order_by(desc(Earthquake.occurred_at), desc(Earthquake.id)).limit(limit).offset(offset)
        quakes = list(self.database.session.scalars(query))
        impacts = self.impacts.of(quake.event_id for quake in quakes) if quakes else {}
        events = [{**_event(quake, found := impacts.get(quake.event_id, [])), **summarize(found)} for quake in quakes]
        return {"total": len(events), "limit": limit, "offset": offset, "events": events}

    def detail(self, event_id: str) -> dict[str, Any] | None:
        """Un sismo con todos sus impactos."""
        quake = self.database.session.scalar(select(Earthquake).where(Earthquake.event_id == event_id))
        if quake is None:
            return None
        impacts = self.impacts.of([event_id]).get(event_id, [])
        return {"event": _event(quake, impacts), "impacts": [_impact(impact) for impact in impacts]}

    def by_country(self, country: str, *, limit: int, offset: int) -> dict[str, Any]:
        """Los sismos que afectaron a un país."""
        rows = self.database.session.execute(
            select(Impact, Earthquake)
            .join(Earthquake, Earthquake.event_id == Impact.event_id)
            .where(Impact.country.ilike(f"%{country}%"))
            .order_by(desc(Impact.created_at), desc(Impact.id))
            .limit(limit)
            .offset(offset)
        ).all()
        return {
            "country": country,
            "total": len(rows),
            "results": [{"event": _short(quake), "impact": _damage(impact)} for impact, quake in rows],
        }

    def statistics(self, days: int) -> dict[str, Any]:
        """Las cifras de los últimos días."""
        session, since = self.database.session, Earthquake.occurred_at >= self.clock.now() - timedelta(days=days)
        total, average = session.execute(select(func.count(Earthquake.id), func.avg(Earthquake.magnitude)).where(since)).one()
        highest = session.scalar(
            select(Earthquake).where(since).order_by(desc(Earthquake.magnitude), desc(Earthquake.occurred_at)).limit(1)
        )
        related = Impact.event_id == Earthquake.event_id
        deaths, injuries, losses = session.execute(
            select(func.sum(Impact.deaths), func.sum(Impact.injuries), func.sum(Impact.losses_usd)).join(Earthquake, related).where(since)
        ).one()
        country_deaths = func.sum(Impact.deaths).label("country_deaths")
        countries = session.execute(
            select(Impact.country, func.count(Impact.id), country_deaths)
            .join(Earthquake, related)
            .where(since)
            .group_by(Impact.country)
            .order_by(desc(country_deaths), Impact.country)
            .limit(10)
        ).all()
        return {
            "period_days": days,
            "total_events": total,
            "average_magnitude": float(average) if average else 0,
            "highest_magnitude_event": _short(highest) if highest else None,
            "estimated_casualties": {"deaths": int(deaths or 0), "injuries": int(injuries or 0), "economic_losses_usd": int(losses or 0)},
            "most_affected_countries": [
                {"country": country, "event_count": count, "total_deaths": int(killed or 0)} for country, count, killed in countries
            ],
        }


def _event(quake: Earthquake, impacts: list[Impact]) -> dict[str, Any]:
    return {
        "event_id": quake.event_id,
        "magnitud": float(quake.magnitude),
        "profundidad": float(quake.depth_km),
        "latitud": float(quake.latitude),
        "longitud": float(quake.longitude),
        "fecha_utc": quake.occurred_at.isoformat(),
        "lugar": quake.place,
        "radio_afectacion_km": float(quake.radius_km) if quake.radius_km else None,
        "fuente_api": quake.source,
        # Verdadero mientras espera su estimación: las pantallas muestran una rueda de carga.
        "estimando": not impacts,
    }


def _short(quake: Earthquake) -> dict[str, Any]:
    return {
        "event_id": quake.event_id,
        "magnitud": float(quake.magnitude),
        "fecha_utc": quake.occurred_at.isoformat(),
        "lugar": quake.place,
    }


def _damage(impact: Impact) -> dict[str, Any]:
    return {
        "ciudades_afectadas": impact.cities,
        "muertes_estimadas": impact.deaths,
        "heridos_estimados": impact.injuries,
        "perdidas_monetarias_usd": impact.losses_usd,
        "nivel_destruccion": impact.level,
    }


def _impact(impact: Impact) -> dict[str, Any]:
    return {
        "pais": impact.country,
        **_damage(impact),
        "fuentes_inferidas": impact.sources,
        "razonamiento_ia": impact.reasoning,
        "factores_considerados": impact.factors,
        "codigo_construccion": impact.building_code,
        "nivel_preparacion_sismica": impact.preparedness,
        "densidad_poblacional": impact.population_density,
    }
