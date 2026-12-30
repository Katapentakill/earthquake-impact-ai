"""Los turnos viven en la base, y no en la memoria del servidor: quién estima cada sismo, cuándo se revisó el USGS y cuánto se usó la IA."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("eventos_sismicos", sa.Column("estimando_hasta", sa.DateTime))
    check = op.create_table(
        "revision_usgs",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=False),
        sa.Column("iniciada_en", sa.DateTime),
        sa.Column("completa_hasta", sa.DateTime),
    )
    op.bulk_insert(check, [{"id": 1, "iniciada_en": None, "completa_hasta": None}])
    op.create_table("uso_ia", sa.Column("dia", sa.Date, primary_key=True), sa.Column("usos", sa.Integer, nullable=False))


def downgrade() -> None:
    op.drop_table("uso_ia")
    op.drop_table("revision_usgs")
    op.drop_column("eventos_sismicos", "estimando_hasta")
