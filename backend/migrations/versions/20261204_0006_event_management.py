"""Extend campus events for organizer management.

Revision ID: 20261204_0006
Revises: 20261204_0005
Create Date: 2026-12-04
"""

from alembic import op
import sqlalchemy as sa


revision = "20261204_0006"
down_revision = "20261204_0005"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    invalid_existing_names = connection.execute(
        sa.text(
            "SELECT COUNT(*) FROM campus_events "
            "WHERE length(trim(event_name)) = 0 "
            "OR length(trim(venue)) = 0"
        )
    ).scalar_one()
    if invalid_existing_names:
        raise RuntimeError(
            "Existing campus events have a blank name or venue; correct those "
            "records before applying this migration."
        )

    op.add_column(
        "campus_events",
        sa.Column("start_time", sa.Time(), nullable=True),
    )
    op.add_column(
        "campus_events",
        sa.Column("end_time", sa.Time(), nullable=True),
    )
    op.add_column(
        "campus_events",
        sa.Column("campus_location", sa.String(length=150), nullable=True),
    )
    op.add_column(
        "campus_events",
        sa.Column("dietary_preferences", sa.Text(), nullable=True),
    )
    op.add_column(
        "campus_events",
        sa.Column("special_instructions", sa.Text(), nullable=True),
    )
    op.add_column(
        "campus_events",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    with op.batch_alter_table("campus_events") as batch_op:
        batch_op.drop_constraint("ck_campus_events_status", type_="check")

    op.execute(
        sa.text(
            "UPDATE campus_events SET "
            "start_time = '09:00:00', "
            "end_time = '10:00:00', "
            "campus_location = 'Unspecified', "
            "food_requirements = COALESCE("
            "NULLIF(trim(food_requirements), ''), 'Not specified'), "
            "updated_at = COALESCE(updated_at, created_at, CURRENT_TIMESTAMP), "
            "status = CASE WHEN status = 'planning' THEN 'draft' ELSE status END"
        )
    )

    with op.batch_alter_table("campus_events") as batch_op:
        batch_op.alter_column(
            "start_time",
            existing_type=sa.Time(),
            nullable=False,
        )
        batch_op.alter_column(
            "end_time",
            existing_type=sa.Time(),
            nullable=False,
        )
        batch_op.alter_column(
            "campus_location",
            existing_type=sa.String(length=150),
            nullable=False,
        )
        batch_op.alter_column(
            "food_requirements",
            existing_type=sa.Text(),
            nullable=False,
        )
        batch_op.alter_column(
            "updated_at",
            existing_type=sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        )
        batch_op.alter_column(
            "status",
            existing_type=sa.String(length=20),
            nullable=False,
            server_default=sa.text("'draft'"),
        )
        batch_op.create_check_constraint(
            "ck_campus_events_status",
            "status IN ('draft', 'open', 'confirmed', 'completed', 'cancelled')",
        )
        batch_op.create_check_constraint(
            "ck_campus_events_time_window",
            "start_time < end_time",
        )
        batch_op.create_check_constraint(
            "ck_campus_events_name_nonempty",
            "length(trim(event_name)) > 0",
        )
        batch_op.create_check_constraint(
            "ck_campus_events_venue_nonempty",
            "length(trim(venue)) > 0",
        )
        batch_op.create_check_constraint(
            "ck_campus_events_location_nonempty",
            "length(trim(campus_location)) > 0",
        )
        batch_op.create_check_constraint(
            "ck_campus_events_food_requirements_nonempty",
            "length(trim(food_requirements)) > 0",
        )


def downgrade():
    raise RuntimeError(
        "This migration is intentionally non-reversible to preserve event "
        "details and statuses."
    )
