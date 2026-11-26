from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKeyConstraint, Index, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .models import Base, Record


class OpportunityWatch(Record, Base):
    __tablename__ = "opportunity_watches"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        ForeignKeyConstraint(["organization_id", "user_id"], ["users.organization_id", "users.id"]),
        Index("ix_opportunity_watch_due", "next_run", "id"),
        Index("ix_opportunity_watch_user", "organization_id", "user_id"),
    )

    organization_id: Mapped[UUID] = mapped_column()
    user_id: Mapped[UUID] = mapped_column()
    keyword: Mapped[str] = mapped_column(String(160))
    sources: Mapped[list[str]] = mapped_column(JSON)
    next_run: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class OpportunityAlert(Record, Base):
    __tablename__ = "opportunity_alerts"
    __table_args__ = (
        UniqueConstraint("organization_id", "watch_id", "fingerprint"),
        ForeignKeyConstraint(["organization_id", "watch_id"],
                             ["opportunity_watches.organization_id", "opportunity_watches.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(["organization_id", "candidate_id", "evidence_id"],
                             ["company_evidence.organization_id", "company_evidence.candidate_id", "company_evidence.id"],
                             ondelete="CASCADE"),
        Index("ix_opportunity_alert_evidence", "organization_id", "candidate_id", "evidence_id"),
    )

    organization_id: Mapped[UUID] = mapped_column()
    watch_id: Mapped[UUID] = mapped_column()
    candidate_id: Mapped[UUID] = mapped_column()
    evidence_id: Mapped[UUID] = mapped_column()
    fingerprint: Mapped[str] = mapped_column(String(32))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
