from uuid import UUID

from sqlalchemy import ForeignKey, Index, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .models import Base, Record


class AcquisitionTask(Record, Base):
    __tablename__ = "acquisition_tasks"
    __table_args__ = (
        UniqueConstraint("organization_id", "request_id"),
        Index("ix_acquisition_task_queue", "status", "updated_at", "id"),
        Index("ix_acquisition_task_actor_recent", "organization_id", "created_by", "updated_at"),
    )

    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    request_id: Mapped[UUID] = mapped_column()
    status: Mapped[str] = mapped_column(String(24), default="queued")
    request: Mapped[dict] = mapped_column(JSON)
    queries: Mapped[list] = mapped_column(JSON)
    candidates: Mapped[list] = mapped_column(JSON, default=list)
    error_code: Mapped[str | None] = mapped_column(String(80))


class WebsitePermission(Record, Base):
    __tablename__ = "website_permissions"
    __table_args__ = (UniqueConstraint("organization_id", "domain"),)

    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    reviewed_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    domain: Mapped[str] = mapped_column(String(253))
    status: Mapped[str] = mapped_column(String(24))
    terms: Mapped[dict] = mapped_column(JSON)
