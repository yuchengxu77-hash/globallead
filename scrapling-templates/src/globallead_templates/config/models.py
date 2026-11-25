"""Declarative template grammar.

Everything a template can say is data. There is no expression language, no
templating, no callables: a template can name a *source* (CSS, XPath, JSON-LD,
meta tag, microdata, label/value table, Trafilatura metadata, regex over the
main text, source URL) and a fixed *extraction mode*. Anything outside this
grammar is rejected by Pydantic before a single byte of HTML is touched.
"""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SourceKind = Literal[
    "jsonld",
    "css",
    "xpath",
    "meta",
    "itemprop",
    "table",
    "trafilatura",
    "regex_text",
    "url",
    "literal",
]

ExtractMode = Literal["text", "all_text", "html", "attr", "value"]

FieldType = Literal[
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
]

TemplateKind = Literal[
    "generic_corporate",
    "oem",
    "tier1",
    "tier2",
    "dealer",
    "industrial_manufacturing",
    "machinery",
    "association",
    "exhibitor_directory",
    "procurement_notice",
]

TrafilaturaField = Literal[
    "title",
    "author",
    "date",
    "sitename",
    "description",
    "language",
    "text",
    "excerpt",
    "categories",
    "tags",
    "hostname",
    "image",
    "pagetype",
]

URLField = Literal["host", "origin", "path", "url", "tld"]

ENGINE_VERSION = "1.0.0"
API_VERSION = "globallead.templates/v1"

_CODE_PATTERN = re.compile(
    r"(?:\b(?:eval|exec|compile|__import__|getattr|setattr)\s*\(|"
    r"\b(?:lambda|yield)\b|"
    r"\b__[a-zA-Z][a-zA-Z0-9_]*__\b|"
    r"\b(?:subprocess|os\.system|os\.popen|pickle\.loads|marshal\.loads)\b|"
    r"\{\{|\{%|<script)",
)
_ALLOWED_ID = re.compile(r"^[a-z][a-z0-9_.-]{1,80}$")
_SEMVER = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")
_ENGINE_SPEC = re.compile(r"^(?:[<>=!]=?\s*\d+\.\d+\.\d+(?:\s*,\s*)?)+$")


def _check_plain_text(value: str, *, where: str) -> str:
    """Reject anything that looks like code or template injection."""
    from ..errors import ConfigSecurityError

    if _CODE_PATTERN.search(value):
        raise ConfigSecurityError(
            f"{where} contains code-like content; templates are data only",
            detail={"value": value[:200]},
        )
    return value


class Base(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True, str_strip_whitespace=False)


class NormalizeOp(Base):
    """One named normalisation step; ``args`` are checked against the registry."""

    op: str = Field(min_length=1, max_length=48)
    args: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="before")
    @classmethod
    def _shorthand(cls, value: Any) -> Any:
        if isinstance(value, str):
            return {"op": value, "args": {}}
        return value


class FieldValidation(Base):
    min_length: int | None = Field(default=None, ge=0, le=20000)
    max_length: int | None = Field(default=None, ge=1, le=20000)
    pattern: str | None = Field(default=None, max_length=300)
    enum: list[str] | None = None
    min_items: int | None = Field(default=None, ge=0, le=10000)
    max_items: int | None = Field(default=None, ge=1, le=10000)
    url_schemes: list[str] | None = None
    reject_patterns: list[str] | None = None
    min_value: float | None = None
    max_value: float | None = None

    @field_validator("pattern")
    @classmethod
    def _safe_pattern(cls, value: str | None) -> str | None:
        if value is None:
            return value
        _check_plain_text(value, where="validation.pattern")
        return value

    @field_validator("reject_patterns")
    @classmethod
    def _safe_reject(cls, value: list[str] | None) -> list[str] | None:
        for pattern in value or []:
            _check_plain_text(pattern, where="validation.reject_patterns")
        return value

    @model_validator(mode="after")
    def _ranges(self) -> "FieldValidation":
        if self.min_length is not None and self.max_length is not None:
            if self.min_length > self.max_length:
                raise ValueError("min_length must not exceed max_length")
        if self.min_items is not None and self.max_items is not None:
            if self.min_items > self.max_items:
                raise ValueError("min_items must not exceed max_items")
        return self


class Strategy(Base):
    """One ordered attempt at locating a value."""

    source: SourceKind

    # --- locator -------------------------------------------------------
    selector: str | None = Field(default=None, max_length=500)
    xpath: str | None = Field(default=None, max_length=500)
    scope: str | None = Field(default=None, max_length=500)
    itemprop: str | None = Field(default=None, max_length=120)
    meta_key: str | None = Field(default=None, max_length=120)
    ld_type: str | None = Field(default=None, max_length=120)
    ld_path: str | None = Field(default=None, max_length=200)
    labels: dict[str, list[str]] | None = None
    trafilatura_field: TrafilaturaField | None = None
    url_field: URLField | None = None
    literal: str | int | float | bool | list[str] | None = None
    pattern: str | None = Field(default=None, max_length=300)
    group: int = Field(default=1, ge=0, le=9)
    ignore_case: bool = True

    # --- extraction ----------------------------------------------------
    extract: ExtractMode = "text"
    attribute: str | None = Field(default=None, max_length=120)
    all: bool = False
    index: int | None = Field(default=None, ge=0, le=5000)
    join: str = " "

    # --- adaptation ----------------------------------------------------
    fallback_tag: str | None = Field(default=None, max_length=40)
    text_hint: str | None = Field(default=None, max_length=300)
    anchor: dict[str, Any] | None = None
    adaptive: bool = True

    # --- trust ---------------------------------------------------------
    confidence: float = Field(default=0.9, ge=0.0, le=1.0)

    @field_validator("selector", "xpath", "scope", "itemprop", "meta_key", "ld_path", "pattern", "text_hint")
    @classmethod
    def _no_code(cls, value: str | None) -> str | None:
        if value is None:
            return value
        return _check_plain_text(value, where="strategy locator")

    @model_validator(mode="after")
    def _requirements(self) -> "Strategy":
        source = self.source
        if source == "css":
            if not self.selector:
                raise ValueError("css strategy requires 'selector'")
        elif source == "xpath":
            if not (self.xpath or self.selector):
                raise ValueError("xpath strategy requires 'xpath'")
            if self.xpath is None:
                self.xpath = self.selector
        elif source == "jsonld":
            if not self.ld_path:
                raise ValueError("jsonld strategy requires 'ld_path'")
        elif source == "meta":
            if not self.meta_key:
                raise ValueError("meta strategy requires 'meta_key'")
        elif source == "itemprop":
            if not self.itemprop:
                raise ValueError("itemprop strategy requires 'itemprop'")
        elif source == "table":
            if not self.labels:
                raise ValueError("table strategy requires 'labels' (locale -> aliases)")
            for locale, names in self.labels.items():
                if not names:
                    raise ValueError(f"table strategy labels for '{locale}' is empty")
        elif source == "trafilatura":
            if not self.trafilatura_field:
                raise ValueError("trafilatura strategy requires 'trafilatura_field'")
        elif source == "regex_text":
            if not self.pattern:
                raise ValueError("regex_text strategy requires 'pattern'")
        elif source == "url":
            if not self.url_field:
                raise ValueError("url strategy requires 'url_field'")
        elif source == "literal":
            if self.literal is None:
                raise ValueError("literal strategy requires 'literal'")
        if self.extract == "attr" and not self.attribute:
            raise ValueError("extract='attr' requires 'attribute'")
        if self.all and self.index is not None:
            raise ValueError("'all' and 'index' are mutually exclusive")
        return self

    def locale_labels(self, locale: str) -> list[str]:
        """Aliases for a locale, falling back to the base language and 'default'."""
        if not self.labels:
            return []
        candidates = [locale, locale.split("-")[0], "default"]
        for key in candidates:
            if key in self.labels:
                return list(self.labels[key])
        return []


class FieldSpec(Base):
    """A canonical output field and the ordered ways to obtain it."""

    key: str = Field(min_length=3, max_length=120)
    label: str | None = Field(default=None, max_length=160)
    type: FieldType = "string"
    required: bool = False
    weight: float = Field(default=1.0, ge=0.0, le=10.0)
    scope: Literal["item", "document"] = "item"
    normalize: list[NormalizeOp] = Field(default_factory=list)
    checks: FieldValidation | None = Field(default=None, alias="validate")
    strategies: list[Strategy] = Field(default_factory=list)
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("key")
    @classmethod
    def _key_shape(cls, value: str) -> str:
        if not _ALLOWED_ID.match(value):
            raise ValueError(
                "field keys are lowercase dotted paths, e.g. 'company.legal_name'"
            )
        if "." not in value:
            raise ValueError("field keys must contain a section, e.g. 'company.website'")
        return value

    @model_validator(mode="after")
    def _has_strategy(self) -> "FieldSpec":
        if not self.strategies:
            raise ValueError(f"field '{self.key}' needs at least one strategy")
        return self

    @property
    def is_list(self) -> bool:
        return self.type.startswith("list[")


class MatchCondition(Base):
    source: Literal[
        "jsonld_type", "meta_property", "css_present", "text_contains", "url_host", "url_path", "html_lang"
    ]
    value: str = Field(min_length=1, max_length=200)
    weight: float = Field(default=1.0, ge=0.0, le=10.0)

    @field_validator("value")
    @classmethod
    def _no_code(cls, value: str) -> str:
        return _check_plain_text(value, where="match condition")


class MatchRule(Base):
    any_of: list[MatchCondition] = Field(default_factory=list)
    min_score: float = Field(default=0.5, ge=0.0, le=1.0)


class OutputSpec(Base):
    """How the extracted fields become a document."""

    mode: Literal["single", "list"] = "single"
    base_selector: str | None = Field(default=None, max_length=500)
    item_label: str | None = Field(default=None, max_length=80)
    max_items: int = Field(default=200, ge=1, le=5000)

    @model_validator(mode="after")
    def _list_needs_base(self) -> "OutputSpec":
        if self.mode == "list" and not self.base_selector:
            raise ValueError("output.mode='list' requires 'base_selector'")
        return self


class TemplateMeta(Base):
    """Identity and lifecycle of a template.

    ``fallback`` marks the template used when no industry-specific template
    matches: it must never outrank a positive industry match.
    """

    id: str = Field(min_length=3, max_length=80)
    version: str
    kind: TemplateKind
    title: str = Field(min_length=2, max_length=200)
    title_en: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    status: Literal["stable", "beta", "draft", "deprecated"] = "stable"
    fallback: bool = False
    locales: list[str] = Field(default_factory=lambda: ["en"])
    requires_engine: str = ">=1.0.0,<2.0.0"
    maintainer: str | None = Field(default=None, max_length=200)
    updated_at: str | None = Field(default=None, max_length=40)
    changelog: list[str] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)

    @field_validator("version")
    @classmethod
    def _semver(cls, value: str) -> str:
        if not _SEMVER.match(value):
            raise ValueError("template version must be semver, e.g. '1.2.0'")
        return value

    @field_validator("requires_engine")
    @classmethod
    def _engine_spec(cls, value: str) -> str:
        if not _ENGINE_SPEC.match(value):
            raise ValueError("requires_engine must look like '>=1.0.0,<2.0.0'")
        return value


class TemplateConfig(Base):
    """A complete template document as authored in YAML/JSON."""

    api_version: Literal["globallead.templates/v1"] = API_VERSION
    extends: str | None = None
    template: TemplateMeta
    match: MatchRule | None = None
    output: OutputSpec = Field(default_factory=OutputSpec)
    fields: list[FieldSpec] = Field(default_factory=list)

    @model_validator(mode="after")
    def _unique_fields(self) -> "TemplateConfig":
        seen: set[str] = set()
        duplicates: list[str] = []
        for field in self.fields:
            if field.key in seen:
                duplicates.append(field.key)
            seen.add(field.key)
        if duplicates:
            raise ValueError(f"duplicate field keys: {sorted(set(duplicates))}")
        return self
