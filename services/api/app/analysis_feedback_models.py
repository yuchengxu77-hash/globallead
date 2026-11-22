from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from .models import Base, Record


class AnalysisFeedback(Record, Base):
    __tablename__ = "analysis_feedback"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id", "candidate_id", "assessment_id"],
            ["lead_assessments.organization_id", "lead_assessments.candidate_id", "lead_assessments.id"],
            name="fk_analysis_feedback_assessment", ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organization_id", "reviewer_id"], ["users.organization_id", "users.id"],
            name="fk_analysis_feedback_reviewer",
        ),
        CheckConstraint(
            "decision IN ('confirm_type','reject_type','match_accurate','match_inaccurate',"
            "'insufficient_reason','false_positive','false_negative')",
            name="ck_analysis_feedback_decision",
        ),
        Index("ix_analysis_feedback_scope", "organization_id", "candidate_id", "assessment_id", "created_at"),
    )

    organization_id: Mapped[UUID] = mapped_column()
    candidate_id: Mapped[UUID] = mapped_column()
    assessment_id: Mapped[UUID] = mapped_column()
    reviewer_id: Mapped[UUID] = mapped_column()
    decision: Mapped[str] = mapped_column(String(24))
    note: Mapped[str] = mapped_column(String(500))
