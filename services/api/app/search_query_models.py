from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import JSON, CheckConstraint, DateTime, ForeignKeyConstraint, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .models import Base, Record
from .search_models import MONEY


class SearchQuery(Record, Base):
    __tablename__ = "search_queries"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id", "search_job_id"], ["search_jobs.organization_id", "search_jobs.id"],
            ondelete="CASCADE", name="fk_search_queries_job",
        ),
        UniqueConstraint("organization_id", "search_job_id", "id", name="uq_search_queries_scope"),
        UniqueConstraint("organization_id", "search_job_id", "sequence", name="uq_search_queries_sequence"),
        UniqueConstraint("organization_id", "search_job_id", "normalized_query", "target_country",
                         "language", "customer_type", name="uq_search_queries_semantics"),
        CheckConstraint("sequence BETWEEN 1 AND 4 AND attempt_count BETWEEN 0 AND 3 "
                        "AND result_count BETWEEN 0 AND 20 AND actual_cost >= 0 AND estimated_cost >= 0",
                        name="ck_search_queries_bounds"),
        CheckConstraint("status IN ('pending','running','retry_wait','completed','failed','cancelled','reconcile')",
                        name="ck_search_queries_status"),
    )
    organization_id: Mapped[UUID] = mapped_column()
    search_job_id: Mapped[UUID] = mapped_column()
    query_text: Mapped[str] = mapped_column(String(500))
    normalized_query: Mapped[str] = mapped_column(String(500))
    target_country: Mapped[str] = mapped_column(String(160))
    language: Mapped[str] = mapped_column(String(8))
    customer_type: Mapped[str] = mapped_column(String(160))
    generation_method: Mapped[str] = mapped_column(String(16))
    generation_version: Mapped[str] = mapped_column(String(40))
    sequence: Mapped[int] = mapped_column()
    provider: Mapped[str] = mapped_column(String(40), default="fixture")
    provider_request_id: Mapped[str | None] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(16), default="pending")
    attempt_count: Mapped[int] = mapped_column(default=0)
    result_count: Mapped[int] = mapped_column(default=0)
    estimated_cost: Mapped[Decimal] = mapped_column(MONEY, default=0)
    actual_cost: Mapped[Decimal] = mapped_column(MONEY, default=0)
    error_code: Mapped[str | None] = mapped_column(String(40))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SearchQueryCandidate(Base):
    __tablename__ = "search_query_candidates"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id", "job_id", "query_id"],
            ["search_queries.organization_id", "search_queries.search_job_id", "search_queries.id"],
            name="fk_query_candidates_query", ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organization_id", "job_id", "candidate_id"],
            ["search_candidates.organization_id", "search_candidates.job_id", "search_candidates.id"],
            name="fk_query_candidates_candidate", ondelete="CASCADE",
        ),
        CheckConstraint("rank BETWEEN 1 AND 20", name="ck_query_candidates_rank"),
    )
    organization_id: Mapped[UUID] = mapped_column(primary_key=True)
    job_id: Mapped[UUID] = mapped_column(primary_key=True)
    query_id: Mapped[UUID] = mapped_column(primary_key=True)
    candidate_id: Mapped[UUID] = mapped_column(primary_key=True)
    rank: Mapped[int] = mapped_column()
    normalized_url: Mapped[str] = mapped_column(String(2048))
    source_hits: Mapped[list[dict] | None] = mapped_column(JSON)
