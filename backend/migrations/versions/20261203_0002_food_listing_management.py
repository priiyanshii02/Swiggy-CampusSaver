"""Add image metadata and restaurant listing lifecycle states.

Revision ID: 20261203_0002
Revises: 20261203_0001
Create Date: 2026-12-03
"""

from alembic import op
import sqlalchemy as sa


revision = "20261203_0002"
down_revision = "20261203_0001"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("food_listings") as batch_op:
        batch_op.add_column(sa.Column("image_url", sa.String(length=2048)))
        batch_op.alter_column(
            "status",
            existing_type=sa.String(length=20),
            server_default=sa.text("'draft'"),
        )
        batch_op.drop_constraint("ck_food_listings_status", type_="check")
        batch_op.create_check_constraint(
            "ck_food_listings_status",
            "status IN ('draft', 'published', 'paused', 'removed', "
            "'available', 'sold_out', 'expired', 'cancelled')",
        )
        batch_op.create_check_constraint(
            "ck_food_listings_food_name_nonempty",
            "length(trim(food_name)) > 0",
        )
        batch_op.create_check_constraint(
            "ck_food_listings_category_nonempty",
            "length(trim(category)) > 0",
        )
        batch_op.create_check_constraint(
            "ck_food_listings_location_nonempty",
            "length(trim(location)) > 0",
        )


def downgrade():
    raise RuntimeError(
        "This migration is intentionally non-reversible to prevent data loss."
    )
