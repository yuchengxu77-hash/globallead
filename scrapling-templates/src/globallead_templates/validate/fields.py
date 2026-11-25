"""Field validation and type coercion.

Validation runs *after* normalisation and *before* a value is accepted. A
strategy whose value fails validation is not used; the engine falls through to
the next strategy. That is what keeps a plausible-but-wrong selector from
filling a field: the field stays empty and the evidence says why.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Any, Callable

from ..config.models import FieldSpec, FieldValidation

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z\u00a1-\uffff]{2,}$")
_URL = re.compile(r"^https?://[^\s/]+", re.I)
_ISO_DATE = re.compile(r"^\d{4}-\d{2}(?:-\d{2})?$")
_ISO_DATETIME = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:?\d{2})?$")


@dataclass(frozen=True)
class ValidationOutcome:
    ok: bool
    value: Any
    reason: str | None = None

    @property
    def reason_code(self) -> str | None:
        return self.reason.split(":", 1)[0] if self.reason else None


def _coerce_scalar(value: Any, field_type: str) -> tuple[Any, str | None]:
    if value is None:
        return None, "empty"
    if isinstance(value, bool):
        return value, None
    text = unicodedata.normalize("NFKC", str(value)).strip()
    if not text:
        return None, "empty"

    if field_type == "string":
        return text, None
    if field_type == "url":
        if not _URL.match(text):
            return None, "not_a_url"
        return text, None
    if field_type == "email":
        if not _EMAIL.match(text):
            return None, "not_an_email"
        return text.lower(), None
    if field_type == "phone":
        digits = re.sub(r"\D", "", text)
        if len(digits) < 6:
            return None, "too_few_digits"
        return text, None
    if field_type == "date":
        if not _ISO_DATE.match(text):
            return None, "not_iso_date"
        return text, None
    if field_type == "datetime":
        if not _ISO_DATETIME.match(text):
            return None, "not_iso_datetime"
        return text, None
    if field_type == "integer":
        try:
            return int(text.replace(" ", "").replace(",", "")), None
        except ValueError:
            return None, "not_integer"
    if field_type == "number":
        try:
            return float(text.replace(" ", "").replace(",", "")), None
        except ValueError:
            return None, "not_number"
    if field_type == "boolean":
        lowered = text.lower()
        if lowered in {"true", "yes", "1", "是"}:
            return True, None
        if lowered in {"false", "no", "0", "否"}:
            return False, None
        return None, "not_boolean"
    return text, None


def _coerce(value: Any, spec: FieldSpec) -> tuple[Any, str | None]:
    if spec.is_list:
        item_type = spec.type[5:-1]
        items = value if isinstance(value, list) else [value]
        coerced: list[Any] = []
        for item in items:
            converted, reason = _coerce_scalar(item, item_type)
            if reason:
                return None, f"item_{reason}"
            if converted is not None:
                coerced.append(converted)
        if not coerced:
            return None, "empty"
        return coerced, None
    converted, reason = _coerce_scalar(value, spec.type)
    return converted, reason


def _check_pattern(pattern: str, text: str) -> bool:
    from ..extract.regexsafe import assert_safe_regex

    compiled = re.compile(assert_safe_regex(pattern, where="validation.pattern"))
    if pattern.startswith("^") and pattern.endswith("$"):
        return bool(compiled.fullmatch(text))
    return bool(compiled.search(text))


def _check(value: Any, spec: FieldSpec) -> str | None:
    rules: FieldValidation | None = spec.checks
    if not value:
        return "empty"
    items = value if isinstance(value, list) else None
    text = None if items is not None else str(value)

    if rules:
        if items is not None:
            if rules.min_items is not None and len(items) < rules.min_items:
                return f"min_items:{len(items)}<{rules.min_items}"
            if rules.max_items is not None and len(items) > rules.max_items:
                return f"max_items:{len(items)}>{rules.max_items}"
        else:
            assert text is not None
            if rules.min_length is not None and len(text) < rules.min_length:
                return f"min_length:{len(text)}<{rules.min_length}"
            if rules.max_length is not None and len(text) > rules.max_length:
                return f"max_length:{len(text)}>{rules.max_length}"
            if rules.pattern and not _check_pattern(rules.pattern, text):
                return "pattern_mismatch"
            if rules.enum:
                lowered = {item.casefold() for item in rules.enum}
                if text.casefold() not in lowered:
                    return "not_in_enum"
        if rules.url_schemes and spec.type in {"url", "list[url]"}:
            targets = items if items is not None else [text]
            for item in targets:
                scheme = str(item).split(":", 1)[0].lower()
                if scheme not in {code.lower() for code in rules.url_schemes}:
                    return f"scheme:{scheme}"
        if rules.reject_patterns:
            targets = items if items is not None else [text]
            for item in targets:
                for pattern in rules.reject_patterns:
                    if _check_pattern(pattern, str(item)):
                        return "rejected_pattern"
        if rules.min_value is not None or rules.max_value is not None:
            targets = items if items is not None else [value]
            for item in targets:
                try:
                    number = float(item)
                except (TypeError, ValueError):
                    return "not_numeric"
                if rules.min_value is not None and number < rules.min_value:
                    return f"min_value:{number}<{rules.min_value}"
                if rules.max_value is not None and number > rules.max_value:
                    return f"max_value:{number}>{rules.max_value}"
    return None


class FieldValidator:
    """Coerce then check one field's candidate value."""

    def __init__(self, spec: FieldSpec) -> None:
        self.spec = spec

    def validate(self, value: Any) -> ValidationOutcome:
        converted, reason = _coerce(value, self.spec)
        if reason:
            return ValidationOutcome(False, None, reason)
        problem = _check(converted, self.spec)
        if problem:
            return ValidationOutcome(False, converted, problem)
        return ValidationOutcome(True, converted, None)


def validate_document(
    values: dict[str, Any],
    specs: dict[str, FieldSpec],
    *,
    required_only: bool = False,
) -> dict[str, str]:
    """Return ``{field: reason}`` for every value that fails its field rules."""
    problems: dict[str, str] = {}
    for key, spec in specs.items():
        if required_only and not spec.required:
            continue
        outcome = FieldValidator(spec).validate(values.get(key))
        if not outcome.ok:
            problems[key] = outcome.reason or "invalid"
    return problems
