"""Cuándo se revisó el USGS por última vez. Una sola fila, que comparten todos los servidores."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Integer
from sqlalchemy.orm import Mapped, mapped_column

from src.core.database import Base


class SourceCheck(Base):
    """La crea la migración."""

    __tablename__ = "revision_usgs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    started_at: Mapped[datetime | None] = mapped_column("iniciada_en", DateTime)
    # Hasta qué momento están todos los sismos: desde ahí se pide la próxima vez.
    complete_until: Mapped[datetime | None] = mapped_column("completa_hasta", DateTime)
