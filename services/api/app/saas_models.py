from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, DateTime, ForeignKey, ForeignKeyConstraint, Index, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .models import Base, Record


class PlanVersion(Record, Base):
    __tablename__ = "saas_plan_versions"
    __table_args__ = (UniqueConstraint("code", "version"),)
    code: Mapped[str] = mapped_column(String(24))
    version: Mapped[int] = mapped_column()
    name: Mapped[str] = mapped_column(String(100))
    terms: Mapped[dict] = mapped_column(JSON)


class Subscription(Record, Base):
    __tablename__ = "saas_subscriptions"
    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"), unique=True)
    plan_id: Mapped[UUID] = mapped_column(ForeignKey("saas_plan_versions.id"))
    status: Mapped[str] = mapped_column(String(24))
    version: Mapped[int] = mapped_column(default=1)
    renew: Mapped[bool] = mapped_column(Boolean, default=True)


class Invitation(Record, Base):
    __tablename__ = "saas_invitations"
    __table_args__ = (
        ForeignKeyConstraint(["organization_id", "created_by"], ["users.organization_id", "users.id"]),
        Index("ix_saas_invitation_org", "organization_id", "expires_at"),
    )
    organization_id: Mapped[UUID] = mapped_column()
    created_by: Mapped[UUID] = mapped_column()
    email: Mapped[str] = mapped_column(String(254))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    status: Mapped[str] = mapped_column(String(16))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class SaaSAudit(Record, Base):
    __tablename__ = "saas_audit"
    __table_args__ = (UniqueConstraint("organization_id", "operation_id"),
                      Index("ix_saas_audit_org", "organization_id", "created_at"))
    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    actor_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    operation_id: Mapped[UUID] = mapped_column()
    action: Mapped[str] = mapped_column(String(40))
    details: Mapped[dict] = mapped_column(JSON)
