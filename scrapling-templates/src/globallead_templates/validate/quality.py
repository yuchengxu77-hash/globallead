"""Document quality scoring.

Quality is reported, never hidden: completeness, required-field success,
confidence, adaptive rescues and conflicts are all separate numbers. The single
``score`` is only a convenience for ranking candidates in a pipeline, and its
formula is published in ``docs/03-evidence-and-quality.md``.
"""

from __future__ import annotations

from typing import Any, Iterable

from pydantic import BaseModel, ConfigDict, Field

from ..config.models import FieldSpec
from ..evidence.models import FieldEvidence


class Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Conflict(Base):
    field: str
    chosen: Any | None = None
    chosen_confidence: float | None = None
    alternatives: list[dict[str, Any]] = Field(default_factory=list)


class QualityReport(Base):
    fields_total: int = 0
    fields_filled: int = 0
    fields_invalid: int = 0
    fields_missing: int = 0
    required_total: int = 0
    required_filled: int = 0
    required_ok: bool = False
    completeness: float = 0.0
    weighted_completeness: float = 0.0
    avg_confidence: float = 0.0
    adaptive_fields: list[str] = Field(default_factory=list)
    invalid_fields: list[str] = Field(default_factory=list)
    missing_required: list[str] = Field(default_factory=list)
    conflicts: list[Conflict] = Field(default_factory=list)
    score: float = 0.0


def compute_quality(
    fields: Iterable[FieldSpec],
    evidence: dict[str, FieldEvidence],
    conflicts: Iterable[Conflict] = (),
) -> QualityReport:
    specs = list(fields)
    total = len(specs)
    found = 0
    invalid = 0
    missing = 0
    weight_total = 0.0
    weight_found = 0.0
    confidence_sum = 0.0
    confidence_n = 0
    required_total = 0
    required_filled = 0
    missing_required: list[str] = []
    invalid_fields: list[str] = []
    adaptive: list[str] = []

    for spec in specs:
        item = evidence.get(spec.key)
        weight_total += spec.weight
        if spec.required:
            required_total += 1
        status = item.status if item else "missing"
        if status in {"found", "conflict"}:
            found += 1
            weight_found += spec.weight
            confidence_sum += item.confidence if item else 0.0
            confidence_n += 1
            if spec.required:
                required_filled += 1
            if item and item.adaptive:
                adaptive.append(spec.key)
        elif status == "invalid":
            invalid += 1
            invalid_fields.append(spec.key)
            if spec.required:
                missing_required.append(spec.key)
        else:
            missing += 1
            if spec.required:
                missing_required.append(spec.key)

    conflict_list = list(conflicts)
    completeness = found / total if total else 0.0
    weighted = weight_found / weight_total if weight_total else 0.0
    avg_conf = confidence_sum / confidence_n if confidence_n else 0.0
    required_ratio = required_filled / required_total if required_total else 1.0
    score = 0.45 * completeness + 0.25 * required_ratio + 0.30 * avg_conf
    score = max(0.0, min(1.0, score - min(0.2, 0.05 * len(conflict_list))))

    return QualityReport(
        fields_total=total,
        fields_filled=found,
        fields_invalid=invalid,
        fields_missing=missing,
        required_total=required_total,
        required_filled=required_filled,
        required_ok=required_filled == required_total,
        completeness=round(completeness, 4),
        weighted_completeness=round(weighted, 4),
        avg_confidence=round(avg_conf, 4),
        adaptive_fields=adaptive,
        invalid_fields=invalid_fields,
        missing_required=missing_required,
        conflicts=conflict_list,
        score=round(score, 4),
    )


def aggregate_quality(reports: Iterable[QualityReport], *, items_total: int) -> QualityReport:
    """Roll item-level reports into one document-level report."""
    reports = list(reports)
    if not reports:
        return QualityReport()
    fields_total = sum(report.fields_total for report in reports)
    fields_filled = sum(report.fields_filled for report in reports)
    required_total = sum(report.required_total for report in reports)
    required_filled = sum(report.required_filled for report in reports)
    weighted = (
        sum(report.weighted_completeness * report.fields_total for report in reports) / fields_total
        if fields_total
        else 0.0
    )
    confidence = (
        sum(report.avg_confidence * report.fields_filled for report in reports) / fields_filled
        if fields_filled
        else 0.0
    )
    completeness = fields_filled / fields_total if fields_total else 0.0
    required_ratio = required_filled / required_total if required_total else 1.0
    conflicts = [conflict for report in reports for conflict in report.conflicts]
    base = min(report.score for report in reports) if reports else 0.0
    return QualityReport(
        fields_total=fields_total,
        fields_filled=fields_filled,
        fields_invalid=sum(report.fields_invalid for report in reports),
        fields_missing=sum(report.fields_missing for report in reports),
        required_total=required_total,
        required_filled=required_filled,
        required_ok=all(report.required_ok for report in reports),
        completeness=round(completeness, 4),
        weighted_completeness=round(weighted, 4),
        avg_confidence=round(confidence, 4),
        adaptive_fields=[item for report in reports for item in report.adaptive_fields],
        invalid_fields=[item for report in reports for item in report.invalid_fields],
        missing_required=[item for report in reports for item in report.missing_required],
        conflicts=conflicts,
        score=round(0.5 * base + 0.5 * (0.45 * completeness + 0.25 * required_ratio + 0.30 * confidence), 4),
    )
