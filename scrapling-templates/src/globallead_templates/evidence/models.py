"""Field evidence: every value carries a citation.

A downstream reviewer must be able to answer "where did this come from, and how
sure are we?" without re-running the extraction. Each field therefore records
the winning strategy, the locator that matched, the DOM path, a snippet of the
visible text with its offset, and every attempt that was rejected on the way.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Status = Literal["found", "missing", "invalid", "conflict"]


class Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RejectedAttempt(Base):
    strategy_rank: int = Field(ge=0)
    source: str
    value: str | None = None
    reason: str


class FieldEvidence(Base):
    field: str
    status: Status
    value: Any | None = None
    raw: str | None = None
    source: str | None = None
    selector: str | None = None
    document_path: str | None = None
    snippet: str | None = None
    snippet_start: int | None = None
    snippet_end: int | None = None
    match_start: int | None = None
    match_end: int | None = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    strategy_rank: int = Field(default=-1, ge=-1)
    adaptive: bool = False
    adaptive_via: str | None = None
    adaptive_score: float | None = Field(default=None, ge=0.0, le=100.0)
    rejected: list[RejectedAttempt] = Field(default_factory=list)
    note: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return self.model_dump(exclude_none=True)


class EvidenceSummary(Base):
    fields_total: int = 0
    fields_found: int = 0
    fields_missing: int = 0
    fields_invalid: int = 0
    fields_adaptive: int = 0
    required_total: int = 0
    required_found: int = 0

    @property
    def coverage(self) -> float:
        return (self.fields_found / self.fields_total) if self.fields_total else 0.0
