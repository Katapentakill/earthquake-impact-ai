"""El impacto estimado en cada país, y cuántas veces se usó la IA cada día."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import JSON, BigInteger, Date, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.core.database import Base


class Impact(Base):
    """Una estimación: un sismo y un país."""

    __tablename__ = "impactos_pais"
    __table_args__ = (
        Index("idx_event_pais", "event_id", "pais"),
        Index("idx_pais", "pais"),
        Index("idx_nivel", "nivel_destruccion"),
        Index("idx_fecha_impacto", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(50), ForeignKey("eventos_sismicos.event_id", ondelete="CASCADE"))
    country: Mapped[str] = mapped_column("pais", String(100))
    cities: Mapped[list[str] | None] = mapped_column("ciudades_afectadas", JSON)
    deaths: Mapped[int] = mapped_column("muertes_estimadas", Integer, default=0)
    injuries: Mapped[int] = mapped_column("heridos_estimados", Integer, default=0)
    losses_usd: Mapped[int] = mapped_column("perdidas_monetarias_usd", BigInteger, default=0)
    level: Mapped[str] = mapped_column("nivel_destruccion", String(20), default="BAJO")
    sources: Mapped[list[str] | None] = mapped_column("fuentes_inferidas", JSON)
    reasoning: Mapped[str | None] = mapped_column("razonamiento_ia", Text)
    factors: Mapped[list[str] | None] = mapped_column("factores_considerados", JSON)
    building_code: Mapped[str | None] = mapped_column("codigo_construccion", String(255))
    preparedness: Mapped[str | None] = mapped_column("nivel_preparacion_sismica", String(50))
    population_density: Mapped[str | None] = mapped_column("densidad_poblacional", String(50))
    created_at: Mapped[datetime] = mapped_column(DateTime)


class AiUsage(Base):
    """Cuántas estimaciones se le pidieron a la IA en un día."""

    __tablename__ = "uso_ia"

    day: Mapped[date] = mapped_column("dia", Date, primary_key=True)
    uses: Mapped[int] = mapped_column("usos", Integer, default=0)
