"""Un sismo del catálogo del USGS."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Index, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from src.core.database import Base


class Earthquake(Base):
    """Los nombres de la tabla son los de siempre: así una base que ya existe se sigue usando."""

    __tablename__ = "eventos_sismicos"
    __table_args__ = (Index("idx_fecha", "fecha_utc"), Index("idx_magnitud", "magnitud"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(50), unique=True)
    magnitude: Mapped[Decimal] = mapped_column("magnitud", Numeric(3, 1))
    depth_km: Mapped[Decimal] = mapped_column("profundidad", Numeric(6, 2))
    latitude: Mapped[Decimal] = mapped_column("latitud", Numeric(9, 6))
    longitude: Mapped[Decimal] = mapped_column("longitud", Numeric(9, 6))
    occurred_at: Mapped[datetime] = mapped_column("fecha_utc", DateTime)
    place: Mapped[str | None] = mapped_column("lugar", String(255))
    radius_km: Mapped[Decimal | None] = mapped_column("radio_afectacion_km", Numeric(8, 2))
    source: Mapped[str | None] = mapped_column("fuente_api", String(50), default="USGS")
    created_at: Mapped[datetime] = mapped_column(DateTime)
    # Hasta cuándo lo tiene tomado quien lo está estimando. Si se corta a la mitad, pasado ese momento otro lo retoma.
    taken_until: Mapped[datetime | None] = mapped_column("estimando_hasta", DateTime)
