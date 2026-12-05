"""Add nullable pickup dates to food listings without backfilling legacy rows.

Revision ID: 20261205_0009
Revises: 20261204_0008
Create Date: 2026-12-05
"""

from alembic import op
import sqlalchemy as sa


revision = "20261205_0009"
down_revision = "20261204_0008"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("food_listings", sa.Column("pickup_date", sa.Date(), nullable=True))
    op.create_index("ix_food_listings_pickup_date", "food_listings", ["pickup_date"])


def downgrade():
    op.drop_index("ix_food_listings_pickup_date", table_name="food_listings")
    op.drop_column("food_listings", "pickup_date")
