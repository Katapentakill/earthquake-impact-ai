"""Las tablas de los sismos y de su impacto. Una base antigua ya las tiene, creadas por `init.sql`: ahí no se tocan."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    if sa.inspect(op.get_bind()).has_table("eventos_sismicos"):
        return
    op.create_table(
        "eventos_sismicos",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("event_id", sa.String(50), nullable=False, unique=True),
        sa.Column("magnitud", sa.Numeric(3, 1), nullable=False),
        sa.Column("profundidad", sa.Numeric(6, 2), nullable=False),
        sa.Column("latitud", sa.Numeric(9, 6), nullable=False),
        sa.Column("longitud", sa.Numeric(9, 6), nullable=False),
        sa.Column("fecha_utc", sa.DateTime, nullable=False),
        sa.Column("lugar", sa.String(255)),
        sa.Column("radio_afectacion_km", sa.Numeric(8, 2)),
        sa.Column("fuente_api", sa.String(50), server_default="USGS"),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.current_timestamp()),
    )
    op.create_index("idx_fecha", "eventos_sismicos", ["fecha_utc"])
    op.create_index("idx_magnitud", "eventos_sismicos", ["magnitud"])
    op.create_table(
        "impactos_pais",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("event_id", sa.String(50), sa.ForeignKey("eventos_sismicos.event_id", ondelete="CASCADE"), nullable=False),
        sa.Column("pais", sa.String(100), nullable=False),
        sa.Column("ciudades_afectadas", sa.JSON),
        sa.Column("muertes_estimadas", sa.Integer, server_default="0"),
        sa.Column("heridos_estimados", sa.Integer, server_default="0"),
        sa.Column("perdidas_monetarias_usd", sa.BigInteger, server_default="0"),
        sa.Column("nivel_destruccion", sa.String(20), server_default="BAJO"),
        sa.Column("fuentes_inferidas", sa.JSON),
        sa.Column("razonamiento_ia", sa.Text),
        sa.Column("factores_considerados", sa.JSON),
        sa.Column("codigo_construccion", sa.String(255)),
        sa.Column("nivel_preparacion_sismica", sa.String(50)),
        sa.Column("densidad_poblacional", sa.String(50)),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.current_timestamp()),
    )
    op.create_index("idx_event_pais", "impactos_pais", ["event_id", "pais"])
    op.create_index("idx_pais", "impactos_pais", ["pais"])
    op.create_index("idx_nivel", "impactos_pais", ["nivel_destruccion"])
    op.create_index("idx_fecha_impacto", "impactos_pais", ["created_at"])


def downgrade() -> None:
    op.drop_table("impactos_pais")
    op.drop_table("eventos_sismicos")
