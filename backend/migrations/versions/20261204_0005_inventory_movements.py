"""Add auditable inventory movements.

Revision ID: 20261204_0005
Revises: 20261204_0004
Create Date: 2026-12-04
"""

from alembic import op
import sqlalchemy as sa


revision = "20261204_0005"
down_revision = "20261204_0004"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "inventory_movements",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("listing_id", sa.Integer(), nullable=False),
        sa.Column("booking_id", sa.Integer(), nullable=True),
        sa.Column("movement_type", sa.String(length=30), nullable=False),
        sa.Column("quantity_change", sa.Integer(), nullable=False),
        sa.Column("previous_quantity", sa.Integer(), nullable=False),
        sa.Column("new_quantity", sa.Integer(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "movement_type IN ('initial_stock', 'booking_reserved', "
            "'booking_cancelled', 'manual_adjustment')",
            name="ck_inventory_movements_type",
        ),
        sa.CheckConstraint(
            "quantity_change = new_quantity - previous_quantity",
            name="ck_inventory_movements_quantity_change",
        ),
        sa.CheckConstraint(
            "previous_quantity >= 0 AND new_quantity >= 0",
            name="ck_inventory_movements_quantities_nonnegative",
        ),
        sa.CheckConstraint(
            "length(trim(reason)) > 0",
            name="ck_inventory_movements_reason_nonempty",
        ),
        sa.ForeignKeyConstraint(
            ["listing_id"], ["food_listings.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["booking_id"], ["bookings.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "booking_id",
            "movement_type",
            name="uq_inventory_movements_booking_type",
        ),
    )
    op.create_index(
        "ix_inventory_movements_listing_id",
        "inventory_movements",
        ["listing_id"],
    )
    op.create_index(
        "ix_inventory_movements_booking_id",
        "inventory_movements",
        ["booking_id"],
    )
    op.create_index(
        "ix_inventory_movements_listing_created",
        "inventory_movements",
        ["listing_id", "created_at"],
    )
    op.execute(
        sa.text(
            "INSERT INTO inventory_movements "
            "(listing_id, booking_id, movement_type, quantity_change, "
            "previous_quantity, new_quantity, reason) "
            "SELECT id, NULL, 'initial_stock', available_quantity, 0, "
            "available_quantity, 'Opening available balance at inventory "
            "tracking rollout' FROM food_listings"
        )
    )


def downgrade():
    raise RuntimeError(
        "This migration is intentionally non-reversible to preserve inventory "
        "audit history."
    )
