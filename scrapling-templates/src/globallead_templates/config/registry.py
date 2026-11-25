"""Matching a page to one of the ten templates."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from ..dom.document import HtmlDocument
from ..extract.jsonld import find_nodes
from .loader import discover_templates, load_template, load_templates
from .models import MatchCondition, TemplateConfig


@dataclass(frozen=True)
class MatchScore:
    template: TemplateConfig
    score: float
    matched: tuple[str, ...]
    total: int

    def as_dict(self) -> dict[str, Any]:
        return {
            "template_id": self.template.template.id,
            "kind": self.template.template.kind,
            "score": round(self.score, 3),
            "matched": list(self.matched),
            "conditions": self.total,
        }


def _condition_holds(condition: MatchCondition, doc: HtmlDocument) -> bool:
    value = condition.value
    lowered = value.lower()
    if condition.source == "jsonld_type":
        types = {
            name.lower()
            for node in doc.jsonld_nodes
            for name in (
                node.get("@type") if isinstance(node.get("@type"), list) else [node.get("@type")]
            )
            if isinstance(name, str)
        }
        return lowered in types
    if condition.source == "meta_property":
        key, _, expected = value.partition("=")
        actual = doc.meta(key.strip())
        return bool(actual) and (expected.strip().lower() in actual.lower() if expected else True)
    if condition.source == "css_present":
        try:
            return bool(doc.css(value))
        except Exception:
            return False
    if condition.source == "text_contains":
        return lowered in doc.visible_text.lower()
    if condition.source == "url_host":
        return lowered in doc.parsed_url.netloc.lower()
    if condition.source == "url_path":
        return lowered in doc.parsed_url.path.lower()
    if condition.source == "html_lang":
        for node in doc.css("html[lang]")[:1]:
            return str(node.attrib.get("lang", "")).lower().startswith(lowered)
        return False
    return False


class TemplateRegistry:
    """All templates in one place, with page-to-template scoring."""

    def __init__(self, templates: Iterable[TemplateConfig]) -> None:
        self._by_id: dict[str, TemplateConfig] = {}
        for template in templates:
            self._by_id[template.template.id] = template

    @classmethod
    def from_package(cls) -> "TemplateRegistry":
        return cls(load_templates(discover_templates()))

    @classmethod
    def from_directory(cls, directory: str | Path) -> "TemplateRegistry":
        return cls(load_templates(discover_templates(directory)))

    @classmethod
    def from_files(cls, paths: Iterable[str | Path]) -> "TemplateRegistry":
        return cls(load_template(path) for path in paths)

    def __len__(self) -> int:
        return len(self._by_id)

    def __iter__(self):
        return iter(self._by_id.values())

    def get(self, template_id: str) -> TemplateConfig:
        try:
            return self._by_id[template_id]
        except KeyError as exc:
            raise KeyError(
                f"unknown template '{template_id}'; known: {sorted(self._by_id)}"
            ) from exc

    def by_kind(self, kind: str) -> list[TemplateConfig]:
        return [item for item in self._by_id.values() if item.template.kind == kind]

    def list(self) -> list[TemplateConfig]:
        return sorted(self._by_id.values(), key=lambda item: item.template.id)

    def score(self, doc: HtmlDocument) -> list[MatchScore]:
        """Weighted share of a template's match conditions that hold."""
        scored: list[MatchScore] = []
        for template in self._by_id.values():
            rule = template.match
            if rule is None or not rule.any_of:
                continue
            total_weight = sum(condition.weight for condition in rule.any_of) or 1.0
            matched_weight = 0.0
            matched: list[str] = []
            for condition in rule.any_of:
                try:
                    holds = _condition_holds(condition, doc)
                except Exception:  # pragma: no cover - a bad rule must not stop selection
                    holds = False
                if holds:
                    matched_weight += condition.weight
                    matched.append(f"{condition.source}:{condition.value}")
            if not matched:
                continue
            scored.append(
                MatchScore(
                    template=template,
                    score=matched_weight / total_weight,
                    matched=tuple(matched),
                    total=len(rule.any_of),
                )
            )
        scored.sort(key=lambda item: (-item.score, item.template.template.id))
        return scored

    def select(self, doc: HtmlDocument, *, min_score: float | None = None) -> TemplateConfig | None:
        """Best matching template; industry templates outrank the fallback."""
        candidates = self.score(doc)
        primaries = [item for item in candidates if not item.template.template.fallback]
        fallbacks = [item for item in candidates if item.template.template.fallback]

        for candidate in primaries:
            threshold = min_score if min_score is not None else (
                candidate.template.match.min_score if candidate.template.match else 0.5
            )
            if candidate.score >= threshold:
                return candidate.template

        for candidate in fallbacks:
            threshold = min_score if min_score is not None else (
                candidate.template.match.min_score if candidate.template.match else 0.5
            )
            if candidate.score >= threshold:
                return candidate.template

        # Nothing matched: an explicit generic template is the documented default,
        # because "a corporate page we could not classify" is still a page the
        # generic template can read. Callers wanting a hard failure pass min_score=1.
        if min_score is None and fallbacks:
            return fallbacks[0].template
        return None


def select_template(doc: HtmlDocument, *, min_score: float | None = None) -> TemplateConfig | None:
    return TemplateRegistry.from_package().select(doc, min_score=min_score)
