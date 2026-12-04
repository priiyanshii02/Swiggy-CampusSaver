"""Add organizer quotation requests and event orders.

Revision ID: 20261204_0007
Revises: 20261204_0006
Create Date: 2026-12-04
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "20261204_0007"
down_revision = "20261204_0006"
branch_labels = None
depends_on = None


def _indexes(table_name):
    return {
        item["name"]
        for item in inspect(op.get_bind()).get_indexes(table_name)
    }


def upgrade():
    connection = op.get_bind()
    conflicting_accepts = connection.execute(
        sa.text(
            "SELECT COUNT(*) FROM ("
            "SELECT event_id FROM restaurant_quotations "
            "WHERE status = 'accepted' GROUP BY event_id HAVING COUNT(*) > 1"
            ") AS conflicting_events"
        )
    ).scalar_one()
    if conflicting_accepts:
        raise RuntimeError(
            "Multiple accepted quotations exist for at least one event; "
            "resolve them before applying the bulk quotation migration."
        )

    op.create_table(
        "quotation_requests",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("event_id", sa.Integer(), nullable=False),
        sa.Column("organizer_id", sa.Integer(), nullable=False),
        sa.Column("restaurant_id", sa.Integer(), nullable=False),
        sa.Column("food_requirements", sa.Text(), nullable=False),
        sa.Column("required_quantities", sa.JSON(), nullable=False),
        sa.Column("number_of_attendees", sa.Integer(), nullable=False),
        sa.Column("dietary_preferences", sa.Text(), nullable=True),
        sa.Column("fulfillment_type", sa.String(length=20), nullable=False),
        sa.Column("fulfillment_details", sa.Text(), nullable=False),
        sa.Column("event_date", sa.Date(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("venue", sa.String(length=255), nullable=False),
        sa.Column("campus_location", sa.String(length=150), nullable=False),
        sa.Column("budget", sa.Numeric(10, 2), nullable=False),
        sa.Column("additional_instructions", sa.Text(), nullable=True),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'requested'"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('requested', 'submitted', 'under_review', 'accepted', "
            "'rejected', 'withdrawn', 'expired')",
            name="ck_quotation_requests_status",
        ),
        sa.CheckConstraint(
            "number_of_attendees > 0",
            name="ck_quotation_requests_attendees_positive",
        ),
        sa.CheckConstraint(
            "budget >= 0",
            name="ck_quotation_requests_budget_nonnegative",
        ),
        sa.CheckConstraint(
            "fulfillment_type IN ('delivery', 'pickup')",
            name="ck_quotation_requests_fulfillment_type",
        ),
        sa.CheckConstraint(
            "length(trim(food_requirements)) > 0",
            name="ck_quotation_requests_requirements_nonempty",
        ),
        sa.CheckConstraint(
            "length(trim(fulfillment_details)) > 0",
            name="ck_quotation_requests_fulfillment_details_nonempty",
        ),
        sa.ForeignKeyConstraint(
            ["event_id"],
            ["campus_events.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["organizer_id"],
            ["users.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["restaurant_id"],
            ["restaurant_profiles.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_quotation_requests_event_id",
        "quotation_requests",
        ["event_id"],
    )
    op.create_index(
        "ix_quotation_requests_organizer_id",
        "quotation_requests",
        ["organizer_id"],
    )
    op.create_index(
        "ix_quotation_requests_restaurant_id",
        "quotation_requests",
        ["restaurant_id"],
    )
    op.create_index(
        "ix_quotation_requests_status",
        "quotation_requests",
        ["status"],
    )

    op.add_column(
        "restaurant_quotations",
        sa.Column("request_id", sa.Integer(), nullable=True),
    )
    op.add_column(
        "restaurant_quotations",
        sa.Column("menu_description", sa.Text(), nullable=True),
    )
    op.add_column(
        "restaurant_quotations",
        sa.Column("quantity_offered", sa.Integer(), nullable=True),
    )
    op.add_column(
        "restaurant_quotations",
        sa.Column("pricing_unit", sa.String(length=20), nullable=True),
    )
    op.add_column(
        "restaurant_quotations",
        sa.Column("price_per_unit", sa.Numeric(10, 2), nullable=True),
    )
    op.add_column(
        "restaurant_quotations",
        sa.Column(
            "additional_charges",
            sa.Numeric(10, 2),
            server_default=sa.text("0"),
            nullable=False,
        ),
    )
    op.add_column(
        "restaurant_quotations",
        sa.Column("preparation_delivery_details", sa.Text(), nullable=True),
    )
    op.add_column(
        "restaurant_quotations",
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=True),
    )
    with op.batch_alter_table("restaurant_quotations") as batch_op:
        batch_op.drop_constraint(
            "ck_restaurant_quotations_status",
            type_="check",
        )
        batch_op.create_check_constraint(
            "ck_restaurant_quotations_status",
            "status IN ('submitted', 'under_review', 'accepted', 'rejected', "
            "'withdrawn', 'expired')",
        )
        batch_op.create_check_constraint(
            "ck_restaurant_quotations_quantity_positive",
            "quantity_offered IS NULL OR quantity_offered > 0",
        )
        batch_op.create_check_constraint(
            "ck_restaurant_quotations_unit_price_nonnegative",
            "price_per_unit IS NULL OR price_per_unit >= 0",
        )
        batch_op.create_check_constraint(
            "ck_restaurant_quotations_charges_nonnegative",
            "additional_charges >= 0",
        )
        batch_op.create_check_constraint(
            "ck_restaurant_quotations_pricing_unit",
            "pricing_unit IS NULL OR pricing_unit IN ('per_person', 'per_item')",
        )
        batch_op.create_foreign_key(
            "fk_restaurant_quotations_request_id",
            "quotation_requests",
            ["request_id"],
            ["id"],
            ondelete="RESTRICT",
        )
    if "ix_restaurant_quotations_request_id" not in _indexes(
        "restaurant_quotations"
    ):
        op.create_index(
            "ix_restaurant_quotations_request_id",
            "restaurant_quotations",
            ["request_id"],
            unique=True,
        )

    op.create_table(
        "event_orders",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("event_id", sa.Integer(), nullable=False),
        sa.Column("request_id", sa.Integer(), nullable=True),
        sa.Column("accepted_quotation_id", sa.Integer(), nullable=False),
        sa.Column("restaurant_id", sa.Integer(), nullable=False),
        sa.Column("total_amount", sa.Numeric(10, 2), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'confirmed'"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "total_amount >= 0",
            name="ck_event_orders_amount_nonnegative",
        ),
        sa.CheckConstraint(
            "status IN ('confirmed', 'preparing', 'ready', 'completed', "
            "'cancelled')",
            name="ck_event_orders_status",
        ),
        sa.ForeignKeyConstraint(
            ["event_id"],
            ["campus_events.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["quotation_requests.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["accepted_quotation_id"],
            ["restaurant_quotations.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["restaurant_id"],
            ["restaurant_profiles.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_event_orders_event_id",
        "event_orders",
        ["event_id"],
        unique=True,
    )
    op.create_index(
        "ix_event_orders_request_id",
        "event_orders",
        ["request_id"],
        unique=True,
    )
    op.create_index(
        "ix_event_orders_accepted_quotation_id",
        "event_orders",
        ["accepted_quotation_id"],
        unique=True,
    )
    op.create_index(
        "ix_event_orders_restaurant_id",
        "event_orders",
        ["restaurant_id"],
    )
    op.create_index(
        "ix_event_orders_status",
        "event_orders",
        ["status"],
    )

    op.execute(
        sa.text(
            "INSERT INTO event_orders "
            "(event_id, accepted_quotation_id, restaurant_id, total_amount, "
            "status, created_at, updated_at) "
            "SELECT q.event_id, q.id, q.restaurant_id, q.quoted_amount, "
            "'confirmed', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP "
            "FROM restaurant_quotations AS q WHERE q.status = 'accepted'"
        )
    )


def downgrade():
    raise RuntimeError(
        "This migration is intentionally non-reversible to preserve quotation "
        "and event-order history."
    )
