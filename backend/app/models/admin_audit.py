from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database.connection import Base


class AdminAuditLog(Base):
    __tablename__ = "admin_audit_logs"
    __table_args__ = (
        CheckConstraint(
            "length(trim(action_type)) > 0",
            name="ck_admin_audit_logs_action_type",
        ),
        CheckConstraint(
            "length(trim(target_entity)) > 0",
            name="ck_admin_audit_logs_target_entity",
        ),
    )

    id = Column(Integer, primary_key=True)
    admin_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    action_type = Column(String(80), nullable=False, index=True)
    target_entity = Column(String(80), nullable=False, index=True)
    target_entity_id = Column(Integer, nullable=True, index=True)
    description = Column(Text, nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True,
    )

    admin = relationship("User")
