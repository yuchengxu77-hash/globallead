from uuid import UUID

from sqlalchemy import ForeignKeyConstraint, JSON, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .models import Base, Record


class CandidateImport(Record, Base):
    __tablename__ = "candidate_imports"
    __table_args__ = (
        UniqueConstraint("organization_id", "operation_id", name="uq_candidate_import_operation"),
        UniqueConstraint("organization_id", "candidate_id", name="uq_candidate_import_candidate"),
        ForeignKeyConstraint(
            ["organization_id", "candidate_id"], ["search_candidates.organization_id", "search_candidates.id"],
            name="fk_candidate_import_candidate", ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organization_id", "actor_id"], ["users.organization_id", "users.id"],
            name="fk_candidate_import_actor",
        ),
        ForeignKeyConstraint(
            ["organization_id", "company_id"], ["companies.organization_id", "companies.id"],
            name="fk_candidate_import_company", ondelete="SET NULL (company_id)",
        ),
    )

    organization_id: Mapped[UUID] = mapped_column()
    operation_id: Mapped[UUID] = mapped_column()
    candidate_id: Mapped[UUID] = mapped_column()
    actor_id: Mapped[UUID] = mapped_column()
    company_id: Mapped[UUID | None] = mapped_column()
    record: Mapped[dict] = mapped_column(JSON)
