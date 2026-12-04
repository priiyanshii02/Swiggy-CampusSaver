"""Support restaurant order lifecycle statuses.

Revision ID: 20261204_0004
Revises: 20261204_0003
Create Date: 2026-12-04
"""

from alembic import op


revision = "20261204_0004"
down_revision = "20261204_0003"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("bookings") as batch_op:
        batch_op.drop_constraint("ck_bookings_status", type_="check")
        batch_op.create_check_constraint(
            "ck_bookings_status",
            "status IN ('pending', 'confirmed', 'ready_for_pickup', "
            "'completed', 'cancelled', 'no_show')",
        )


def downgrade():
    raise RuntimeError(
        "This migration is intentionally non-reversible to preserve order "
        "history."
    )
