"""Store unit price snapshots for new bookings.

Revision ID: 20261204_0003
Revises: 20261203_0002
Create Date: 2026-12-04
"""

from alembic import op
import sqlalchemy as sa


revision = "20261204_0003"
down_revision = "20261203_0002"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("bookings") as batch_op:
        batch_op.add_column(
            sa.Column("unit_price", sa.Numeric(10, 2), nullable=True)
        )
        batch_op.create_check_constraint(
            "ck_bookings_unit_price_nonnegative",
            "unit_price IS NULL OR unit_price >= 0",
        )


def downgrade():
    raise RuntimeError(
        "This migration is intentionally non-reversible to preserve booking "
        "price history."
    )
