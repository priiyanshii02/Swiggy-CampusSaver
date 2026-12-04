"""Create CampusSaver domain tables without replacing existing user data.

Revision ID: 20261203_0001
Revises:
Create Date: 2026-12-03
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "20261203_0001"
down_revision = None
branch_labels = None
depends_on = None


def _tables():
    return set(inspect(op.get_bind()).get_table_names())


def _indexes(table_name):
    return {
        item["name"]
        for item in inspect(op.get_bind()).get_indexes(table_name)
    }


def _checks(table_name):
    return {
        item["name"]
        for item in inspect(op.get_bind()).get_check_constraints(table_name)
    }


def _create_index(table_name, name, columns, unique=False):
    if name not in _indexes(table_name):
        op.create_index(name, table_name, columns, unique=unique)


def upgrade():
    tables = _tables()
    if "users" not in tables:
        op.create_table(
            "users",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("full_name", sa.String(length=100), nullable=False),
            sa.Column("email", sa.String(length=150), nullable=False),
            sa.Column("phone", sa.String(length=15), nullable=True),
            sa.Column("hashed_password", sa.String(length=255), nullable=False),
            sa.Column("role", sa.String(length=30), nullable=False),
            sa.Column(
                "is_active",
                sa.Boolean(),
                server_default=sa.true(),
                nullable=False,
            ),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.CheckConstraint(
                "role IN ('student', 'restaurant_partner', "
                "'event_organizer', 'admin')",
                name="ck_users_role",
            ),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("phone"),
        )
    else:
        required_columns = {
            "id",
            "full_name",
            "email",
            "phone",
            "hashed_password",
            "role",
            "is_active",
            "created_at",
        }
        existing_columns = {
            column["name"]
            for column in inspect(op.get_bind()).get_columns("users")
        }
        if required_columns - existing_columns:
            raise RuntimeError(
                "Existing users table is missing required columns; "
                "no tables were modified."
            )

        null_statuses = op.get_bind().execute(
            sa.text(
                "SELECT COUNT(*) FROM users "
                "WHERE is_active IS NULL OR created_at IS NULL"
            )
        ).scalar_one()
        if null_statuses:
            raise RuntimeError(
                "Existing users contain null account status or created date; "
                "no tables were modified."
            )

        invalid_roles = op.get_bind().execute(
            sa.text(
                "SELECT COUNT(*) FROM users WHERE role NOT IN "
                "('student', 'restaurant_partner', 'event_organizer', 'admin')"
            )
        ).scalar_one()
        if invalid_roles:
            raise RuntimeError(
                "Existing users contain unsupported roles; "
                "no tables were modified."
            )

        needs_role_check = "ck_users_role" not in _checks("users")
        with op.batch_alter_table("users") as batch_op:
            batch_op.alter_column(
                "is_active",
                existing_type=sa.Boolean(),
                nullable=False,
                server_default=sa.true(),
            )
            batch_op.alter_column(
                "created_at",
                existing_type=sa.DateTime(timezone=True),
                nullable=False,
            )
            if needs_role_check:
                batch_op.create_check_constraint(
                    "ck_users_role",
                    "role IN ('student', 'restaurant_partner', "
                    "'event_organizer', 'admin')",
                )

    _create_index("users", "ix_users_id", ["id"])
    _create_index("users", "ix_users_email", ["email"], unique=True)

    if "restaurant_profiles" not in _tables():
        op.create_table(
            "restaurant_profiles",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("owner_user_id", sa.Integer(), nullable=False),
            sa.Column("restaurant_name", sa.String(length=150), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("address", sa.String(length=255), nullable=False),
            sa.Column("campus_location", sa.String(length=150), nullable=False),
            sa.Column(
                "contact_information",
                sa.String(length=255),
                nullable=False,
            ),
            sa.Column(
                "approval_status",
                sa.String(length=20),
                server_default=sa.text("'pending'"),
                nullable=False,
            ),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.CheckConstraint(
                "approval_status IN ('pending', 'approved', 'rejected', 'suspended')",
                name="ck_restaurant_profiles_approval_status",
            ),
            sa.ForeignKeyConstraint(
                ["owner_user_id"], ["users.id"], ondelete="RESTRICT"
            ),
            sa.PrimaryKeyConstraint("id"),
        )
    _create_index(
        "restaurant_profiles",
        "ix_restaurant_profiles_owner_user_id",
        ["owner_user_id"],
        unique=True,
    )
    _create_index(
        "restaurant_profiles",
        "ix_restaurant_profiles_campus_location",
        ["campus_location"],
    )

    if "food_listings" not in _tables():
        op.create_table(
            "food_listings",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("restaurant_id", sa.Integer(), nullable=False),
            sa.Column("food_name", sa.String(length=150), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("category", sa.String(length=80), nullable=False),
            sa.Column("available_quantity", sa.Integer(), nullable=False),
            sa.Column("regular_price", sa.Numeric(10, 2), nullable=False),
            sa.Column("discounted_price", sa.Numeric(10, 2), nullable=False),
            sa.Column("pickup_start_time", sa.Time(), nullable=False),
            sa.Column("pickup_end_time", sa.Time(), nullable=False),
            sa.Column("location", sa.String(length=255), nullable=False),
            sa.Column("food_safety_information", sa.Text(), nullable=True),
            sa.Column(
                "status",
                sa.String(length=20),
                server_default=sa.text("'available'"),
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
                "available_quantity >= 0",
                name="ck_food_listings_available_quantity_nonnegative",
            ),
            sa.CheckConstraint(
                "regular_price >= 0 AND discounted_price >= 0 "
                "AND discounted_price <= regular_price",
                name="ck_food_listings_prices",
            ),
            sa.CheckConstraint(
                "pickup_start_time < pickup_end_time",
                name="ck_food_listings_pickup_window",
            ),
            sa.CheckConstraint(
                "status IN ('available', 'sold_out', 'expired', 'paused', 'cancelled')",
                name="ck_food_listings_status",
            ),
            sa.ForeignKeyConstraint(
                ["restaurant_id"],
                ["restaurant_profiles.id"],
                ondelete="RESTRICT",
            ),
            sa.PrimaryKeyConstraint("id"),
        )
    for name, columns in (
        ("ix_food_listings_restaurant_id", ["restaurant_id"]),
        ("ix_food_listings_category", ["category"]),
        ("ix_food_listings_location", ["location"]),
        ("ix_food_listings_status", ["status"]),
    ):
        _create_index("food_listings", name, columns)

    if "bookings" not in _tables():
        op.create_table(
            "bookings",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("listing_id", sa.Integer(), nullable=False),
            sa.Column("quantity", sa.Integer(), nullable=False),
            sa.Column("total_amount", sa.Numeric(10, 2), nullable=False),
            sa.Column(
                "status",
                sa.String(length=20),
                server_default=sa.text("'pending'"),
                nullable=False,
            ),
            sa.Column(
                "booking_date",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.Column("pickup_information", sa.Text(), nullable=True),
            sa.CheckConstraint(
                "quantity > 0", name="ck_bookings_quantity_positive"
            ),
            sa.CheckConstraint(
                "total_amount >= 0",
                name="ck_bookings_total_amount_nonnegative",
            ),
            sa.CheckConstraint(
                "status IN ('pending', 'confirmed', 'cancelled', 'completed', 'no_show')",
                name="ck_bookings_status",
            ),
            sa.ForeignKeyConstraint(
                ["student_id"], ["users.id"], ondelete="RESTRICT"
            ),
            sa.ForeignKeyConstraint(
                ["listing_id"], ["food_listings.id"], ondelete="RESTRICT"
            ),
            sa.PrimaryKeyConstraint("id"),
        )
    for name, columns in (
        ("ix_bookings_student_id", ["student_id"]),
        ("ix_bookings_listing_id", ["listing_id"]),
        ("ix_bookings_status", ["status"]),
        ("ix_bookings_booking_date", ["booking_date"]),
    ):
        _create_index("bookings", name, columns)

    if "campus_events" not in _tables():
        op.create_table(
            "campus_events",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("organizer_id", sa.Integer(), nullable=False),
            sa.Column("event_name", sa.String(length=150), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("event_date", sa.Date(), nullable=False),
            sa.Column("venue", sa.String(length=255), nullable=False),
            sa.Column("expected_attendees", sa.Integer(), nullable=False),
            sa.Column("food_requirements", sa.Text(), nullable=True),
            sa.Column("budget", sa.Numeric(10, 2), nullable=False),
            sa.Column(
                "status",
                sa.String(length=20),
                server_default=sa.text("'planning'"),
                nullable=False,
            ),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.CheckConstraint(
                "expected_attendees >= 0",
                name="ck_campus_events_attendees_nonnegative",
            ),
            sa.CheckConstraint(
                "budget >= 0", name="ck_campus_events_budget_nonnegative"
            ),
            sa.CheckConstraint(
                "status IN ('planning', 'open', 'confirmed', 'completed', 'cancelled')",
                name="ck_campus_events_status",
            ),
            sa.ForeignKeyConstraint(
                ["organizer_id"], ["users.id"], ondelete="RESTRICT"
            ),
            sa.PrimaryKeyConstraint("id"),
        )
    for name, columns in (
        ("ix_campus_events_organizer_id", ["organizer_id"]),
        ("ix_campus_events_event_date", ["event_date"]),
        ("ix_campus_events_status", ["status"]),
    ):
        _create_index("campus_events", name, columns)

    if "restaurant_quotations" not in _tables():
        op.create_table(
            "restaurant_quotations",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("event_id", sa.Integer(), nullable=False),
            sa.Column("restaurant_id", sa.Integer(), nullable=False),
            sa.Column("quoted_amount", sa.Numeric(10, 2), nullable=False),
            sa.Column("food_details", sa.Text(), nullable=False),
            sa.Column("terms_and_conditions", sa.Text(), nullable=True),
            sa.Column(
                "status",
                sa.String(length=20),
                server_default=sa.text("'submitted'"),
                nullable=False,
            ),
            sa.Column(
                "submission_date",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.CheckConstraint(
                "quoted_amount >= 0",
                name="ck_restaurant_quotations_amount_nonnegative",
            ),
            sa.CheckConstraint(
                "status IN ('submitted', 'accepted', 'rejected', 'withdrawn')",
                name="ck_restaurant_quotations_status",
            ),
            sa.ForeignKeyConstraint(
                ["event_id"],
                ["campus_events.id"],
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(
                ["restaurant_id"],
                ["restaurant_profiles.id"],
                ondelete="RESTRICT",
            ),
            sa.PrimaryKeyConstraint("id"),
        )
    for name, columns in (
        ("ix_restaurant_quotations_event_id", ["event_id"]),
        ("ix_restaurant_quotations_restaurant_id", ["restaurant_id"]),
        ("ix_restaurant_quotations_status", ["status"]),
        ("ix_restaurant_quotations_submission_date", ["submission_date"]),
    ):
        _create_index("restaurant_quotations", name, columns)

    if "issue_reports" not in _tables():
        op.create_table(
            "issue_reports",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("reported_by", sa.Integer(), nullable=False),
            sa.Column("related_listing_id", sa.Integer(), nullable=True),
            sa.Column("related_booking_id", sa.Integer(), nullable=True),
            sa.Column("related_user_id", sa.Integer(), nullable=True),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column(
                "status",
                sa.String(length=20),
                server_default=sa.text("'open'"),
                nullable=False,
            ),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.CheckConstraint(
                "status IN ('open', 'reviewing', 'resolved', 'dismissed')",
                name="ck_issue_reports_status",
            ),
            sa.ForeignKeyConstraint(
                ["reported_by"], ["users.id"], ondelete="RESTRICT"
            ),
            sa.ForeignKeyConstraint(
                ["related_listing_id"],
                ["food_listings.id"],
                ondelete="SET NULL",
            ),
            sa.ForeignKeyConstraint(
                ["related_booking_id"],
                ["bookings.id"],
                ondelete="SET NULL",
            ),
            sa.ForeignKeyConstraint(
                ["related_user_id"], ["users.id"], ondelete="SET NULL"
            ),
            sa.PrimaryKeyConstraint("id"),
        )
    for name, columns in (
        ("ix_issue_reports_reported_by", ["reported_by"]),
        ("ix_issue_reports_related_listing_id", ["related_listing_id"]),
        ("ix_issue_reports_related_booking_id", ["related_booking_id"]),
        ("ix_issue_reports_related_user_id", ["related_user_id"]),
        ("ix_issue_reports_status", ["status"]),
        ("ix_issue_reports_created_at", ["created_at"]),
    ):
        _create_index("issue_reports", name, columns)


def downgrade():
    raise RuntimeError(
        "This migration is intentionally non-reversible to prevent data loss. "
        "Back up data and plan a separate, reviewed migration to remove tables."
    )
