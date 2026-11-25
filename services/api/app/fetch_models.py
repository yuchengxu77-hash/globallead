from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, Index, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .models import Base, Record


class FetchAuthorization(Record, Base):
    __tablename__ = "fetch_authorizations"
    __table_args__ = (
        UniqueConstraint("organization_id", "candidate_id", "id", name="uq_fetch_auth_scope"),
        ForeignKeyConstraint(["organization_id", "candidate_id"],
                             ["search_candidates.organization_id", "search_candidates.id"],
                             ondelete="CASCADE", name="fk_fetch_auth_candidate"),
        ForeignKeyConstraint(["organization_id", "reviewer_id"], ["users.organization_id", "users.id"],
                             name="fk_fetch_auth_reviewer"),
        CheckConstraint("status IN ('pending','approved','rejected','revoked','expired')",
                        name="ck_fetch_auth_status"),
        CheckConstraint("request_budget BETWEEN 1 AND 15 AND byte_budget BETWEEN 1 AND 8388608",
                        name="ck_fetch_auth_budget"),
    )

    organization_id: Mapped[UUID] = mapped_column()
    candidate_id: Mapped[UUID] = mapped_column()
    origin: Mapped[str] = mapped_column(String(512))
    paths: Mapped[list[str]] = mapped_column(JSON)
    fields: Mapped[list[str]] = mapped_column(JSON)
    purpose: Mapped[str] = mapped_column(String(160))
    basis: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(16))
    reviewer_id: Mapped[UUID | None] = mapped_column()
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    retain_until: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    request_budget: Mapped[int] = mapped_column()
    byte_budget: Mapped[int] = mapped_column()


class FetchJob(Record, Base):
    __tablename__ = "fetch_jobs"
    __table_args__ = (
        UniqueConstraint("organization_id", "operation_id", name="uq_fetch_job_operation"),
        ForeignKeyConstraint(["organization_id", "candidate_id", "authorization_id"],
                             ["fetch_authorizations.organization_id", "fetch_authorizations.candidate_id",
                              "fetch_authorizations.id"], ondelete="CASCADE", name="fk_fetch_job_auth"),
        ForeignKeyConstraint(["organization_id", "candidate_id", "snapshot_id"],
                             ["fetch_snapshots.organization_id", "fetch_snapshots.candidate_id", "fetch_snapshots.id"],
                             name="fk_fetch_job_snapshot"),
        CheckConstraint("status IN ('queued','leased','running','completed','blocked','failed','cancelled','outcome_unknown')",
                        name="ck_fetch_job_status"),
        CheckConstraint("request_limit BETWEEN 1 AND 4 AND byte_limit BETWEEN 1 AND 2097152",
                        name="ck_fetch_job_budget"),
        Index("ix_fetch_job_dispatch", "status", "created_at"),
    )

    organization_id: Mapped[UUID] = mapped_column()
    candidate_id: Mapped[UUID] = mapped_column()
    authorization_id: Mapped[UUID] = mapped_column()
    operation_id: Mapped[UUID] = mapped_column()
    url: Mapped[str] = mapped_column(String(2048))
    status: Mapped[str] = mapped_column(String(24))
    request_limit: Mapped[int] = mapped_column()
    byte_limit: Mapped[int] = mapped_column()
    lease_token: Mapped[UUID | None] = mapped_column()
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    handed_off_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    snapshot_id: Mapped[UUID | None] = mapped_column()
    error_code: Mapped[str | None] = mapped_column(String(64))


class FetchRequestReservation(Base):
    """A charged network attempt, including attempts with unknown outcomes."""

    __tablename__ = "fetch_request_reservations"
    __table_args__ = (
        Index("ix_fetch_reservation_org_time", "organization_id", "reserved_at"),
        Index("ix_fetch_reservation_approval", "authorization_id"),
    )

    job_id: Mapped[UUID] = mapped_column(primary_key=True)
    url_digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[UUID] = mapped_column()
    authorization_id: Mapped[UUID] = mapped_column()
    reserved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
