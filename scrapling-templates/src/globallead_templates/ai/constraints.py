"""Constrained configuration generation — the grammar an AI draft may use.

Crawl4AI's ``generate_schema`` asks a model for a CSS schema and then runs it;
the interesting engineering question is what the model is *allowed* to say. This
module answers it by construction:

* the draft is a Pydantic object with ``extra='forbid'`` at every level, so an
  unknown key is a rejection, not a silently ignored field;
* string values are scanned for code-like content (``eval(``, ``__import__``,
  template braces, ``<script``, ``javascript:``);
* regexes must pass the same admission checks the runtime uses;
* field keys must exist in the canonical company contract;
* the accepted draft is converted to a normal :class:`TemplateConfig` with status
  ``draft`` and version ``0.1.0`` — it can then be diffed, reviewed and promoted.

Nothing here executes anything. A draft that survives validation is data.
"""

from __future__ import annotations

import re
from typing import Any, Iterable

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from ..config.models import FieldSpec, TemplateConfig, TemplateKind, TemplateMeta
from ..errors import ConfigSecurityError, TemplateValidationError
from ..extract.regexsafe import assert_safe_regex
from ..extract.transforms import available_ops, op_help
from ..output.canonical import PATHS, is_canonical

MAX_FIELDS = 60
MAX_STRATEGIES_PER_FIELD = 10

FORBIDDEN_KEYS = {
    "code",
    "exec",
    "eval",
    "script",
    "python",
    "javascript",
    "callable",
    "import",
    "lambda",
    "shell",
    "command",
    "hook",
    "$ref",
    "template_code",
}

_CODE_MARKERS = re.compile(
    r"(?:\b(?:eval|exec|compile|__import__|getattr|setattr)\s*\(|"
    r"\b(?:lambda|yield)\b|"
    r"\b__[a-zA-Z][a-zA-Z0-9_]*__\b|"
    r"\b(?:subprocess|os\.system|os\.popen|pickle\.loads|marshal\.loads)\b|"
    r"\{\{|\{%|<script|javascript:)",
    re.IGNORECASE,
)


class DraftTemplate(BaseModel):
    """The only shape an AI proposal may take."""

    model_config = ConfigDict(extra="forbid")

    template_id: str = Field(min_length=3, max_length=80, pattern=r"^[a-z][a-z0-9_.-]+$")
    kind: TemplateKind
    title: str = Field(min_length=2, max_length=200)
    locale: str | None = Field(default=None, max_length=20)
    notes: str | None = Field(default=None, max_length=1000)
    fields: list[FieldSpec]

    @field_validator("fields")
    @classmethod
    def _field_count(cls, value: list[FieldSpec]) -> list[FieldSpec]:
        if not value:
            raise ValueError("a draft needs at least one field")
        if len(value) > MAX_FIELDS:
            raise ValueError(f"a draft may declare at most {MAX_FIELDS} fields")
        keys = [field.key for field in value]
        if len(set(keys)) != len(keys):
            raise ValueError("duplicate field keys in draft")
        for field in value:
            if len(field.strategies) > MAX_STRATEGIES_PER_FIELD:
                raise ValueError(
                    f"field '{field.key}' has {len(field.strategies)} strategies; "
                    f"max {MAX_STRATEGIES_PER_FIELD}"
                )
        return value


def _walk(value: Any, path: str = "") -> Iterable[tuple[str, Any]]:
    if isinstance(value, dict):
        for key, child in value.items():
            yield (f"{path}.{key}" if path else str(key)), child
            yield from _walk(child, f"{path}.{key}" if path else str(key))
    elif isinstance(value, (list, tuple)):
        for index, child in enumerate(value):
            yield from _walk(child, f"{path}[{index}]")
    else:
        yield path, value


def scan_payload(payload: Any) -> list[str]:
    """Return every violation found by walking the raw draft."""
    violations: list[str] = []
    for path, value in _walk(payload):
        leaf = path.rsplit(".", 1)[-1]
        if isinstance(value, dict):
            for key in value:
                if str(key).strip().lower() in FORBIDDEN_KEYS:
                    violations.append(f"{path or '<root>'}: forbidden key '{key}'")
        if isinstance(value, str):
            if leaf.lower() in FORBIDDEN_KEYS:
                violations.append(f"{path}: forbidden key")
                continue
            match = _CODE_MARKERS.search(value)
            if match:
                violations.append(
                    f"{path}: code-like content '{match.group(0)}' is not allowed in a template"
                )
        elif callable(value):  # pragma: no cover - JSON cannot carry callables
            violations.append(f"{path}: callables are not allowed")
    return violations


def _validate_non_draft_rules(draft: DraftTemplate) -> list[str]:
    problems: list[str] = []
    for field in draft.fields:
        if not is_canonical(field.key):
            problems.append(
                f"field '{field.key}' is not a canonical path (see output.canonical.PATHS)"
            )
        if field.checks:
            try:
                if field.checks.pattern:
                    assert_safe_regex(field.checks.pattern, where=f"{field.key}.pattern")
                for pattern in field.checks.reject_patterns or []:
                    assert_safe_regex(pattern, where=f"{field.key}.reject_patterns")
            except ConfigSecurityError as exc:
                problems.append(str(exc))
        for strategy in field.strategies:
            if strategy.source == "regex_text" and strategy.pattern:
                try:
                    assert_safe_regex(strategy.pattern, where=f"{field.key}.regex_text")
                except ConfigSecurityError as exc:
                    problems.append(str(exc))
        for op in field.normalize:
            if op.op not in available_ops():
                problems.append(f"field '{field.key}': unknown normalise op '{op.op}'")
                continue
            pattern = op.args.get("pattern")
            if pattern:
                try:
                    assert_safe_regex(str(pattern), where=f"{field.key}.{op.op}")
                except ConfigSecurityError as exc:
                    problems.append(str(exc))
    return problems


def validate_draft(payload: Any) -> DraftTemplate:
    """Validate an AI proposal; raise :class:`ConfigSecurityError` if it escapes the grammar."""
    violations = scan_payload(payload)
    if violations:
        raise ConfigSecurityError(
            "AI draft rejected by the constrained grammar", detail={"violations": violations}
        )
    try:
        draft = DraftTemplate.model_validate(payload)
    except ValidationError as exc:
        raise TemplateValidationError(
            "AI draft does not match the template grammar",
            detail=exc.errors(include_url=False),
        ) from exc
    problems = _validate_non_draft_rules(draft)
    if problems:
        raise ConfigSecurityError(
            "AI draft rejected by strategy rules", detail={"violations": problems}
        )
    return draft


def draft_to_template(draft: DraftTemplate, *, version: str = "0.1.0") -> TemplateConfig:
    """Promote a validated draft to a runnable, unapproved template."""
    return TemplateConfig(
        template=TemplateMeta(
            id=draft.template_id,
            version=version,
            kind=draft.kind,
            title=draft.title,
            status="draft",
            locales=[draft.locale] if draft.locale else ["en"],
            description=draft.notes,
            changelog=["generated: constrained draft, not reviewed"],
        ),
        fields=draft.fields,
    )


def describe_grammar() -> dict[str, Any]:
    """What a language model is told it may emit (and nothing more)."""
    from ..config.models import Strategy

    return {
        "api_version": "globallead.templates/v1",
        "sources": list(Strategy.model_fields["source"].annotation.__args__),  # type: ignore[union-attr]
        "extract_modes": ["text", "all_text", "html", "attr", "value"],
        "field_types": [
            "string",
            "url",
            "email",
            "phone",
            "date",
            "datetime",
            "integer",
            "number",
            "boolean",
            "list[string]",
            "list[url]",
            "list[date]",
        ],
        "normalize_ops": {name: help["args"] for name, help in op_help().items()},
        "canonical_paths": [
            {"path": item.path, "type": item.kind, "description": item.description}
            for item in PATHS
        ],
        "draft_schema": DraftTemplate.model_json_schema(),
        "forbidden": sorted(FORBIDDEN_KEYS),
        "limits": {
            "max_fields": MAX_FIELDS,
            "max_strategies_per_field": MAX_STRATEGIES_PER_FIELD,
            "max_regex_length": 300,
        },
    }
