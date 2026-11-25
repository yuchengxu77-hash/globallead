"""Comparison and scoring for the template benchmark.

Correctness is judged per expected field, not per document, so a single bad
selector cannot hide behind a good average. List fields report both exact set
equality and a Jaccard overlap, because a partial list is materially different
from a wrong one.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

_ITEM_PATH = re.compile(r"^items\[(\d+)\]\.(.+)$")


def resolve(result: Any, path: str) -> Any | None:
    """Read a dotted path out of an extraction result (``items[0].company.x``)."""
    match = _ITEM_PATH.match(path)
    if match:
        index, rest = int(match.group(1)), match.group(2)
        if index >= len(result.items):
            return None
        return result.items[index].values.get(rest)
    return result.values.get(path)


def normalize_scalar(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return f"{value:g}"
    text = unicodedata.normalize("NFKC", str(value))
    text = " ".join(text.split()).strip().casefold()
    if text.startswith(("http://", "https://")):
        text = text.rstrip("/")
    return text


def digits(value: Any) -> str:
    return re.sub(r"\D", "", str(value or ""))


def _same_scalar(expected: Any, actual: Any) -> bool:
    if actual is None:
        return False
    if isinstance(expected, (int, float)) and not isinstance(expected, bool):
        try:
            return float(actual) == float(expected)
        except (TypeError, ValueError):
            return False
    left, right = normalize_scalar(expected), normalize_scalar(actual)
    if left == right:
        return True
    # Phone numbers match on their digits, regardless of punctuation.
    if digits(expected) and digits(expected) == digits(actual) and len(digits(expected)) >= 6:
        return True
    return False


def compare(expected: Any, actual: Any) -> tuple[bool, float]:
    """Return ``(exact_match, jaccard)`` for one field."""
    if isinstance(expected, list):
        if actual is None:
            return False, 0.0
        actual_items = actual if isinstance(actual, list) else [actual]
        expected_set = {normalize_scalar(item) for item in expected if normalize_scalar(item)}
        actual_set = {normalize_scalar(item) for item in actual_items if normalize_scalar(item)}
        if not expected_set and not actual_set:
            return True, 1.0
        if not expected_set or not actual_set:
            return False, 0.0
        intersection = len(expected_set & actual_set)
        union = len(expected_set | actual_set)
        jaccard = intersection / union if union else 0.0
        return expected_set == actual_set, round(jaccard, 4)
    return _same_scalar(expected, actual), 1.0 if _same_scalar(expected, actual) else 0.0


@dataclass
class FieldResult:
    path: str
    expected: Any
    actual: Any
    correct: bool
    partial: float

    def as_dict(self) -> dict[str, Any]:
        return {
            "field": self.path,
            "expected": self.expected,
            "actual": self.actual,
            "correct": self.correct,
            "jaccard": self.partial,
        }


@dataclass
class SampleScore:
    key: str
    kind: str
    locale: str
    variant: str
    expected_fields: int
    correct: int
    partial_sum: float
    completeness: float
    quality_score: float
    latency_ms: float
    adaptive_fields: int
    fallback_fields: int = 0
    fields: list[FieldResult] = field(default_factory=list)

    @property
    def accuracy(self) -> float:
        return self.correct / self.expected_fields if self.expected_fields else 0.0

    @property
    def partial_accuracy(self) -> float:
        return self.partial_sum / self.expected_fields if self.expected_fields else 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "kind": self.kind,
            "locale": self.locale,
            "variant": self.variant,
            "expected_fields": self.expected_fields,
            "correct": self.correct,
            "accuracy": round(self.accuracy, 4),
            "partial_accuracy": round(self.partial_accuracy, 4),
            "completeness": round(self.completeness, 4),
            "quality_score": round(self.quality_score, 4),
            "latency_ms": round(self.latency_ms, 2),
            "adaptive_fields": self.adaptive_fields,
            "fallback_fields": self.fallback_fields,
            "fields": [item.as_dict() for item in self.fields],
        }


def score_sample(
    *,
    key: str,
    kind: str,
    locale: str,
    variant: str,
    expected: dict[str, Any],
    result: Any,
    fallback_fields: int = 0,
) -> SampleScore:
    fields: list[FieldResult] = []
    for path, wanted in expected.items():
        actual = resolve(result, path)
        correct, partial = compare(wanted, actual)
        fields.append(
            FieldResult(path=path, expected=wanted, actual=actual, correct=correct, partial=partial)
        )
    return SampleScore(
        key=key,
        kind=kind,
        locale=locale,
        variant=variant,
        expected_fields=len(expected),
        correct=sum(1 for item in fields if item.correct),
        partial_sum=sum(item.partial for item in fields),
        completeness=float(result.quality.completeness),
        quality_score=float(result.quality.score),
        latency_ms=float(result.elapsed_ms),
        adaptive_fields=len(result.quality.adaptive_fields),
        fallback_fields=fallback_fields,
        fields=fields,
    )
