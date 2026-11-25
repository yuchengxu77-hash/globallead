"""Public convenience API: HTML in, standardised document out."""

from __future__ import annotations

from typing import Any

from .config.models import TemplateConfig
from .config.registry import TemplateRegistry
from .dom.document import HtmlDocument
from .errors import GlobalLeadError
from .extract.engine import ExtractionResult, TemplateEngine
from .output.company import CompanyDocument, build_document


def parse(
    html: str | bytes,
    url: str,
    *,
    retrieved_at: str | None = None,
    encoding: str = "utf-8",
) -> HtmlDocument:
    return HtmlDocument(html, url, retrieved_at=retrieved_at, encoding=encoding)


def extract(
    html: str | bytes,
    url: str,
    template: str | TemplateConfig,
    *,
    registry: TemplateRegistry | None = None,
    retrieved_at: str | None = None,
    encoding: str = "utf-8",
    check_conflicts: bool = True,
) -> ExtractionResult:
    """Extract with a named or explicit template."""
    if isinstance(template, str):
        registry = registry or TemplateRegistry.from_package()
        config = registry.get(template)
    else:
        config = template
    document = parse(html, url, retrieved_at=retrieved_at, encoding=encoding)
    engine = TemplateEngine(config, check_conflicts=check_conflicts)
    return engine.run(document)


def extract_auto(
    html: str | bytes,
    url: str,
    *,
    registry: TemplateRegistry | None = None,
    retrieved_at: str | None = None,
    encoding: str = "utf-8",
    check_conflicts: bool = True,
) -> ExtractionResult:
    """Pick the best-matching template for the page, then extract."""
    registry = registry or TemplateRegistry.from_package()
    document = parse(html, url, retrieved_at=retrieved_at, encoding=encoding)
    config = registry.select(document)
    if config is None:
        raise GlobalLeadError(
            "no template matched this page; pass an explicit template id",
            detail={"candidates": [item.as_dict() for item in registry.score(document)[:3]]},
        )
    return TemplateEngine(config, check_conflicts=check_conflicts).run(document)


def to_document(result: ExtractionResult) -> CompanyDocument:
    return build_document(result)


def to_json(result: ExtractionResult, *, indent: int = 2, include_evidence: bool = True) -> str:
    return build_document(result).to_json(indent=indent, include_evidence=include_evidence)


def summarise(result: ExtractionResult) -> dict[str, Any]:
    """A compact, log-friendly view of a run."""
    return {
        "template": f"{result.template.template.id}@{result.template.template.version}",
        "kind": result.template.template.kind,
        "locale": result.locale.code,
        "items": len(result.items),
        "fields_filled": result.quality.fields_filled,
        "fields_total": result.quality.fields_total,
        "completeness": result.quality.completeness,
        "required_ok": result.quality.required_ok,
        "avg_confidence": result.quality.avg_confidence,
        "adaptive_fields": result.quality.adaptive_fields,
        "conflicts": [conflict.field for conflict in result.quality.conflicts],
        "elapsed_ms": result.elapsed_ms,
    }
