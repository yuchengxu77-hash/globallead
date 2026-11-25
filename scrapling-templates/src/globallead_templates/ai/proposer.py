"""Deterministic DOM-driven proposal of a site-specific template draft.

This is the offline half of the "AI generates a schema" mechanism: instead of
guessing, it probes the industry blueprint's strategies against the page and
keeps the ones that actually match, then reports why. It produces exactly the
same :class:`DraftTemplate` shape a language model must produce, so both routes
end in the same validation gate.

Nothing here needs a network or a model, which makes it testable and lets the
pipeline work when no LLM is available.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..config.models import FieldSpec, OutputSpec, Strategy, TemplateConfig
from ..config.registry import TemplateRegistry
from ..dom.document import HtmlDocument, node_text
from ..dom.locale import LocaleGuess, detect_locale
from ..extract.engine import TemplateEngine
from .constraints import DraftTemplate, draft_to_template

_GLOBAL_SOURCES = {"jsonld", "meta", "trafilatura", "url"}


@dataclass
class FieldRationale:
    field: str
    tested: int = 0
    kept: int = 0
    sources: list[str] = field(default_factory=list)
    note: str | None = None

    def as_dict(self) -> dict[str, Any]:
        payload = {
            "field": self.field,
            "strategies_tested": self.tested,
            "strategies_kept": self.kept,
            "sources": self.sources,
        }
        if self.note:
            payload["note"] = self.note
        return payload


@dataclass
class Proposal:
    config: TemplateConfig
    rationale: list[FieldRationale]
    coverage: float
    kind: str
    locale: LocaleGuess

    def as_dict(self) -> dict[str, Any]:
        return {
            "template_id": self.config.template.id,
            "kind": self.kind,
            "locale": self.locale.as_dict(),
            "coverage": round(self.coverage, 4),
            "fields": [item.as_dict() for item in self.rationale],
        }


@dataclass(frozen=True)
class BlockCandidate:
    selector: str
    count: int
    sample_text: str

    def as_dict(self) -> dict[str, Any]:
        return {"selector": self.selector, "count": self.count}


def detect_repeated_blocks(
    doc: HtmlDocument, *, min_count: int = 3, max_candidates: int = 40
) -> list[BlockCandidate]:
    """Find repeated, similarly-classed containers — the shape of a directory."""
    groups: dict[tuple[str, tuple[str, ...]], list[Any]] = {}
    for node in doc.css("article, li, div, tr"):
        classes = str(node.attrib.get("class") or "").split()
        if not classes:
            continue
        text = node_text(node)
        if not (40 <= len(text) <= 3000):
            continue
        tag = str(getattr(node, "tag", "")).lower()
        groups.setdefault((tag, tuple(sorted(classes))), []).append(node)

    candidates: list[BlockCandidate] = []
    for (tag, classes), nodes in groups.items():
        if len(nodes) < min_count:
            continue
        selector = f"{tag}." + ".".join(classes[:2])
        try:
            matched = len(doc.css(selector))
        except Exception:  # pragma: no cover - defensive
            continue
        if matched != len(nodes):
            continue
        sample = node_text(nodes[0])[:120]
        candidates.append(BlockCandidate(selector=selector, count=len(nodes), sample_text=sample))
    candidates.sort(key=lambda item: (-item.count, item.selector))
    return candidates[:max_candidates]


def propose(
    document: HtmlDocument,
    kind: str,
    *,
    registry: TemplateRegistry | None = None,
    locale: LocaleGuess | None = None,
) -> Proposal:
    """Probe a blueprint against one page and emit a validated draft."""
    registry = registry or TemplateRegistry.from_package()
    blueprints = registry.by_kind(kind)
    if not blueprints:
        raise KeyError(f"no blueprint template for kind {kind!r}")
    blueprint = blueprints[0]
    engine = TemplateEngine(blueprint, check_conflicts=False)
    guess = locale or detect_locale(document)

    fields: list[FieldSpec] = []
    rationale: list[FieldRationale] = []

    for spec in blueprint.fields:
        usable: list[Strategy] = []
        sources: list[str] = []
        for strategy in spec.strategies:
            if blueprint.output.mode == "list" and spec.scope == "item":
                if strategy.source in _GLOBAL_SOURCES:
                    continue
            hits = engine.probe(document, strategy, locale=guess)
            if hits:
                usable.append(strategy)
                sources.append(f"{strategy.source}:{hits}")
        note = None
        if not usable:
            fallback = next(
                (
                    strategy
                    for strategy in spec.strategies
                    if blueprint.output.mode != "list"
                    or spec.scope == "document"
                    or strategy.source not in _GLOBAL_SOURCES
                ),
                spec.strategies[0],
            )
            usable = [fallback]
            note = "unverified: no blueprint strategy matched this page"
        fields.append(spec.model_copy(update={"strategies": usable}))
        rationale.append(
            FieldRationale(
                field=spec.key,
                tested=len(spec.strategies),
                kept=len([source for source in sources]),
                sources=sources,
                note=note,
            )
        )

    output = blueprint.output
    if blueprint.output.mode == "list":
        candidates = detect_repeated_blocks(document)
        if candidates:
            output = OutputSpec(
                mode="list",
                base_selector=candidates[0].selector,
                item_label=blueprint.output.item_label,
                max_items=blueprint.output.max_items,
            )

    draft = DraftTemplate(
        template_id=f"{blueprint.template.id}.site",
        kind=kind,
        title=f"{blueprint.template.title} — proposed",
        locale=guess.language,
        notes="Generated by DOM probing; review before promotion.",
        fields=fields,
    )
    config = draft_to_template(draft)
    config = config.model_copy(
        update={"output": output, "match": blueprint.match}
    )
    verified = [item for item in rationale if item.kept]
    coverage = len(verified) / len(rationale) if rationale else 0.0
    return Proposal(config=config, rationale=rationale, coverage=coverage, kind=kind, locale=guess)


def propose_from_html(
    html: str | bytes,
    url: str,
    kind: str,
    *,
    registry: TemplateRegistry | None = None,
) -> Proposal:
    return propose(HtmlDocument(html, url), kind, registry=registry)
