from uuid import UUID

from sqlalchemy import Boolean, CheckConstraint, ForeignKeyConstraint, Index, String, false
from sqlalchemy.orm import Mapped, mapped_column

from .models import Base, Record


class CandidateReview(Record, Base):
    __tablename__ = "candidate_reviews"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id", "job_id", "candidate_id"],
            ["search_candidates.organization_id", "search_candidates.job_id", "search_candidates.id"],
            name="fk_candidate_reviews_candidate", ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organization_id", "reviewer_id"], ["users.organization_id", "users.id"],
            name="fk_candidate_reviews_reviewer",
        ),
        CheckConstraint("decision IN ('confirmed','rejected','needs_review')", name="ck_candidate_reviews_decision"),
        Index("ix_candidate_reviews_scope", "organization_id", "job_id", "candidate_id", "created_at"),
    )

    organization_id: Mapped[UUID] = mapped_column()
    job_id: Mapped[UUID] = mapped_column()
    candidate_id: Mapped[UUID] = mapped_column()
    reviewer_id: Mapped[UUID] = mapped_column()
    decision: Mapped[str] = mapped_column(String(16))
    note: Mapped[str] = mapped_column(String(500))
    fixture: Mapped[bool] = mapped_column(Boolean)
    potential_duplicate: Mapped[bool] = mapped_column(Boolean, server_default=false())
