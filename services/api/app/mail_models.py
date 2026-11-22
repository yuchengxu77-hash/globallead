from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, ForeignKeyConstraint, Index, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .models import Base, Record
from .sales_models import CompanyRecord, company_key, related_key, user_key


class EmailAccount(Record, Base):
    __tablename__ = "email_accounts"
    __table_args__ = (user_key("created_by"), UniqueConstraint("organization_id", "id", name="uq_email_account_scope"),
                      UniqueConstraint("organization_id", "address", name="uq_email_account_address"))
    organization_id: Mapped[UUID] = mapped_column()
    created_by: Mapped[UUID] = mapped_column()
    address: Mapped[str] = mapped_column(String(254))
    display_name: Mapped[str] = mapped_column(String(100))
    provider: Mapped[str] = mapped_column(String(20))
    connection_status: Mapped[str] = mapped_column(String(24))
    sending_enabled: Mapped[bool] = mapped_column(default=True)
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class FollowUpRule(Record, Base):
    __tablename__ = "followup_automation_rules"
    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"), unique=True)
    enabled: Mapped[bool] = mapped_column(default=True)
    interval_days: Mapped[int] = mapped_column(default=5)
    pause_on_reply: Mapped[bool] = mapped_column(default=True)
    review_bounce: Mapped[bool] = mapped_column(default=True)


class EmailSendJob(CompanyRecord, Record, Base):
    __tablename__ = "email_send_jobs"
    __table_args__ = (
        company_key(), user_key("created_by"), related_key("contacts", "contact_id"),
        related_key("outreach_drafts", "draft_id"),
        ForeignKeyConstraint(
            ["organization_id", "company_id", "followup_task_id"],
            ["sales_followup_tasks.organization_id", "sales_followup_tasks.company_id", "sales_followup_tasks.id"],
            ondelete="SET NULL (followup_task_id)",
        ),
        ForeignKeyConstraint(["organization_id", "account_id"], ["email_accounts.organization_id", "email_accounts.id"]),
        UniqueConstraint("organization_id", "id", name="uq_email_job_scope"),
        UniqueConstraint("organization_id", "operation_id", name="uq_email_job_operation"),
        UniqueConstraint("organization_id", "draft_id", "draft_version", name="uq_email_job_approval"),
        Index("ix_email_job_due", "status", "dispatch_at", "id"),
        Index("ix_email_job_quota", "organization_id", "scheduled_at"),
    )
    contact_id: Mapped[UUID] = mapped_column()
    draft_id: Mapped[UUID] = mapped_column()
    account_id: Mapped[UUID] = mapped_column()
    followup_task_id: Mapped[UUID | None] = mapped_column()
    draft_version: Mapped[int] = mapped_column()
    operation_id: Mapped[UUID] = mapped_column()
    approved_digest: Mapped[str | None] = mapped_column(String(64))
    recipient_digest: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(32))
    delivery_status: Mapped[str] = mapped_column(String(20), default="not_confirmed")
    reply_status: Mapped[str] = mapped_column(String(20), default="no_reply")
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    dispatch_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_code: Mapped[str | None] = mapped_column(String(64))
    message_id: Mapped[str | None] = mapped_column(String(120))
    attempt_count: Mapped[int] = mapped_column(default=0)
    dispatch_count: Mapped[int] = mapped_column(default=0)
    scenario: Mapped[str] = mapped_column(String(24), default="accept")
    privacy_review: Mapped[bool] = mapped_column(default=False)


class EmailEvent(Record, Base):
    __tablename__ = "email_events"
    __table_args__ = (
        ForeignKeyConstraint(["organization_id", "job_id"], ["email_send_jobs.organization_id", "email_send_jobs.id"],
                             ondelete="CASCADE"),
        UniqueConstraint("organization_id", "job_id", "event_key", name="uq_email_event_key"),
        Index("ix_email_event_order", "organization_id", "job_id", "event_at", "id"),
    )
    organization_id: Mapped[UUID] = mapped_column()
    job_id: Mapped[UUID] = mapped_column()
    event_key: Mapped[str] = mapped_column(String(100))
    kind: Mapped[str] = mapped_column(String(32))
    source_type: Mapped[str] = mapped_column(String(16))
    event_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    metadata_json: Mapped[dict] = mapped_column(JSON)
