"""Add admin report resolution fields and audit history.

Revision ID: 20261204_0008
Revises: 20261204_0007
Create Date: 2026-12-04
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "20261204_0008"
down_revision = "20261204_0007"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    invalid_reports = connection.execute(
        sa.text(
            "SELECT COUNT(*) FROM issue_reports "
            "WHERE length(trim(description)) = 0"
        )
    ).scalar_one()
    if invalid_reports:
        raise RuntimeError(
            "Existing issue reports contain blank descriptions; "
            "resolve them before applying this migration."
        )

    op.add_column(
        "issue_reports",
        sa.Column("related_event_id", sa.Integer(), nullable=True),
    )
    op.add_column(
        "issue_reports",
        sa.Column("admin_notes", sa.Text(), nullable=True),
    )
    op.add_column(
        "issue_reports",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )
    with op.batch_alter_table("issue_reports") as batch_op:
        batch_op.drop_constraint("ck_issue_reports_status", type_="check")
    op.execute(
        sa.text(
            "UPDATE issue_reports SET "
            "status = CASE status "
            "WHEN 'open' THEN 'pending' "
            "WHEN 'reviewing' THEN 'under_review' "
            "WHEN 'dismissed' THEN 'rejected' "
            "ELSE status END, "
            "updated_at = COALESCE(updated_at, created_at, CURRENT_TIMESTAMP)"
        )
    )
    with op.batch_alter_table("issue_reports") as batch_op:
        batch_op.alter_column(
            "status",
            existing_type=sa.String(length=20),
            nullable=False,
            server_default=sa.text("'pending'"),
        )
        batch_op.alter_column(
            "updated_at",
            existing_type=sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        )
        batch_op.create_check_constraint(
            "ck_issue_reports_status",
            "status IN ('pending', 'under_review', 'resolved', 'rejected')",
        )
        batch_op.create_foreign_key(
            "fk_issue_reports_related_event_id",
            "campus_events",
            ["related_event_id"],
            ["id"],
            ondelete="SET NULL",
        )

    indexes = {
        item["name"]
        for item in inspect(connection).get_indexes("issue_reports")
    }
    if "ix_issue_reports_related_event_id" not in indexes:
        op.create_index(
            "ix_issue_reports_related_event_id",
            "issue_reports",
            ["related_event_id"],
        )

    op.create_table(
        "admin_audit_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("admin_id", sa.Integer(), nullable=False),
        sa.Column("action_type", sa.String(length=80), nullable=False),
        sa.Column("target_entity", sa.String(length=80), nullable=False),
        sa.Column("target_entity_id", sa.Integer(), nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(trim(action_type)) > 0",
            name="ck_admin_audit_logs_action_type",
        ),
        sa.CheckConstraint(
            "length(trim(target_entity)) > 0",
            name="ck_admin_audit_logs_target_entity",
        ),
        sa.ForeignKeyConstraint(
            ["admin_id"],
            ["users.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_admin_audit_logs_admin_id",
        "admin_audit_logs",
        ["admin_id"],
    )
    op.create_index(
        "ix_admin_audit_logs_action_type",
        "admin_audit_logs",
        ["action_type"],
    )
    op.create_index(
        "ix_admin_audit_logs_target_entity",
        "admin_audit_logs",
        ["target_entity"],
    )
    op.create_index(
        "ix_admin_audit_logs_target_entity_id",
        "admin_audit_logs",
        ["target_entity_id"],
    )
    op.create_index(
        "ix_admin_audit_logs_created_at",
        "admin_audit_logs",
        ["created_at"],
    )


def downgrade():
    raise RuntimeError(
        "This migration is intentionally non-reversible to preserve admin "
        "resolution history and audit logs."
    )
