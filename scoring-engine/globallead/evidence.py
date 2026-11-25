"""Evidence catalogue, source reliability and data-confidence scoring.

Fit (does this company look like a customer?) and evidence confidence (how
well do we know it?) are deliberately separate. Nothing here changes a product
or supply-chain score; it only discounts the commercial priority and states the
limitations of the data.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Iterable

from .kb import KnowledgeBase
from .models import Candidate
from .textnorm import compact_text, normalize_text
from .util import clamp, domain_of, parse_date, recency_factor

DIMENSIONS = ("identity", "products", "customer_type", "manufacturing", "procurement", "trade")

_FIELD_DIMENSIONS = {
    "identity": ["identity"],
    "company_identity": ["identity"],
    "name": ["identity"],
    "company_name": ["identity"],
    "legal_name": ["identity"],
    "country": ["identity"],
    "hq_country": ["identity"],
    "headquarters": ["identity"],
    "registration": ["identity"],
    "registry": ["identity"],
    "address": ["identity"],
    "main_products": ["products"],
    "main_product": ["products"],
    "products": ["products"],
    "product": ["products"],
    "product_portfolio": ["products"],
    "catalog": ["products"],
    "catalogue": ["products"],
    "offering": ["products"],
    "offerings": ["products"],
    "description": ["products"],
    "profile": ["products"],
    "customer_type": ["customer_type"],
    "company_type": ["customer_type"],
    "type": ["customer_type"],
    "business_model": ["customer_type"],
    "industry": ["customer_type"],
    "industry_tags": ["customer_type"],
    "manufacturing": ["manufacturing"],
    "capabilities": ["manufacturing"],
    "processes": ["manufacturing"],
    "production": ["manufacturing"],
    "plants": ["manufacturing"],
    "certification": ["manufacturing"],
    "certifications": ["manufacturing"],
    "employees": ["manufacturing"],
    "revenue": ["manufacturing"],
    "procurement_signal": ["procurement"],
    "buying_signal": ["procurement"],
    "signal": ["procurement"],
    "expansion": ["procurement"],
    "rfq": ["procurement"],
    "tender": ["procurement"],
    "supplier_search": ["procurement"],
    "import": ["trade"],
    "trade": ["trade"],
    "trade_history": ["trade"],
    "trade_record": ["trade"],
    "import_record": ["trade"],
    "customs": ["trade"],
    "customs_record": ["trade"],
    "shipment": ["trade"],
    "bill_of_lading": ["trade"],
}

_SOURCE_ALIASES = {
    "official_website": "official_site",
    "company_website": "official_site",
    "website": "official_site",
    "homepage": "official_site",
    "registry": "official_registry",
    "company_registry": "official_registry",
    "government_registry": "official_registry",
    "annual_report": "financial_filing",
    "filing": "financial_filing",
    "news": "news_major",
    "press": "trade_press",
    "trade_publication": "trade_press",
    "linkedin": "social_media",
    "social": "social_media",
    "customs_data": "customs",
    "import_export_data": "customs",
    "user": "user_input",
    "manual": "user_input",
    "input": "input_claim",
    "self_declared": "input_claim",
}

_PROCESS_HINTS = {
    "machining", "cnc", "stamping", "casting", "forging", "injection", "assembly",
    "welding", "painting", "anodizing", "heat treatment", "production", "manufacturing",
    "加工", "冲压", "铸造", "锻造", "注塑", "装配", "焊接", "生产", "制造",
}
_CERT_HINTS = {"iso", "iatf", "vda", "iatf 16949", "iso 9001", "ce", "reach", "rohs", "认证"}

TYPE_TEXT_HINTS = (
    "tier", "supplier", "manufacturer", "distributor", "wholesale", "aftermarket",
    "oem", "machine builder", "system integrator", "trading", "供应商", "制造商",
    "经销商", "批发", "主机厂", "贸易", "设备制造", "系统集成",
)


@dataclass
class EvidenceRecord:
    id: str
    field: str
    dimensions: list[str]
    claim: str
    value: str
    source_url: str | None
    source_type: str
    snippet: str
    retrieved_at: str | None
    verified: bool
    origin: str
    external: bool
    reliability: float
    domain: str
    linkable: bool
    raw: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "field": self.field,
            "dimensions": self.dimensions,
            "claim": self.claim,
            "value": self.value,
            "source_url": self.source_url,
            "source_type": self.source_type,
            "snippet": self.snippet,
            "retrieved_at": self.retrieved_at,
            "verified": self.verified,
            "origin": self.origin,
            "external": self.external,
            "reliability": round(self.reliability, 2),
            "domain": self.domain,
            "linkable": self.linkable,
            "used_in": [],
        }


def _normalize_source_type(value: str | None) -> str:
    text = (value or "unknown").strip().casefold().replace(" ", "_")
    return _SOURCE_ALIASES.get(text, text or "unknown")


def _dimensions_for(field_name: str, claim: str) -> list[str]:
    key = field_name.strip().casefold().replace(" ", "_")
    if key in _FIELD_DIMENSIONS:
        dims = list(_FIELD_DIMENSIONS[key])
    else:
        dims = []
        for token, mapped in _FIELD_DIMENSIONS.items():
            if token in key:
                dims.extend(mapped)
        if not dims:
            dims = ["products"]

    text = normalize_text(claim)
    compact = compact_text(claim)
    # A description/homepage can also establish company type and manufacturing.
    if "products" in dims:
        if any(h in text or compact_text(h) in compact for h in TYPE_TEXT_HINTS):
            dims.append("customer_type")
        if any(h in text or compact_text(h) in compact for h in _PROCESS_HINTS | _CERT_HINTS):
            dims.append("manufacturing")
    # A type/description claim may name certifications or production processes.
    if "customer_type" in dims and any(h in text for h in _CERT_HINTS):
        dims.append("manufacturing")
    result: list[str] = []
    for dim in dims:
        if dim not in result:
            result.append(dim)
    return result[:3]


class EvidenceCatalog:
    def __init__(self, records: list[EvidenceRecord], kb: KnowledgeBase, as_of: date):
        self.records = records
        self.kb = kb
        self.as_of = as_of

    def by_dimension(self, dimension: str) -> list[EvidenceRecord]:
        return [record for record in self.records if dimension in record.dimensions]

    def external(self) -> list[EvidenceRecord]:
        return [record for record in self.records if record.external]

    def input_claims(self) -> list[EvidenceRecord]:
        return [record for record in self.records if record.origin == "input_claim"]

    def by_id(self) -> dict[str, EvidenceRecord]:
        return {record.id: record for record in self.records}

    def ids_for(self, dimensions: Iterable[str], external_only: bool = False, limit: int = 4) -> list[str]:
        wanted = set(dimensions)
        rows = [
            record
            for record in self.records
            if wanted & set(record.dimensions) and (record.external or not external_only)
        ]
        rows.sort(key=lambda r: (-r.reliability, r.id))
        return [row.id for row in rows[:limit]]

    def all_ids(self, external_only: bool = False, limit: int = 6) -> list[str]:
        rows = [r for r in self.records if r.external or not external_only]
        rows.sort(key=lambda r: (-r.reliability, r.id))
        return [row.id for row in rows[:limit]]

    def to_list(self) -> list[dict[str, Any]]:
        return [record.to_dict() for record in self.records]


def build_catalog(candidate: Candidate, kb: KnowledgeBase, as_of: date) -> EvidenceCatalog:
    """Merge explicit evidence, signal/trade evidence and input claims.

    Signals and trade records are evidence in their own right. Input-only
    assertions are represented explicitly with low reliability so that a
    candidate's self-description is citable *and* visibly unverified.
    """
    records: list[EvidenceRecord] = []
    seen_ids: set[str] = set()
    seen_signatures: set[tuple[str, str, str]] = set()

    def unique_id(base: str) -> str:
        if base not in seen_ids:
            seen_ids.add(base)
            return base
        counter = 2
        while f"{base}-{counter}" in seen_ids:
            counter += 1
        final = f"{base}-{counter}"
        seen_ids.add(final)
        return final

    def add(record: EvidenceRecord) -> None:
        signature = (
            record.field.casefold(),
            compact_text(record.claim)[:220],
            (record.source_url or "").casefold(),
        )
        if signature in seen_signatures:
            return
        seen_signatures.add(signature)
        records.append(record)

    for ev in candidate.evidence:
        source_type = _normalize_source_type(ev.source_type)
        external = source_type not in {"input_claim", "user_input", "inferred"}
        base = kb.source_reliability_value(source_type, ev.verified)
        linkable = bool(ev.source_url)
        reliability = base * (1.0 if linkable else 0.70)
        if source_type in {"input_claim", "user_input"}:
            reliability = min(reliability, 0.27)
        dims = _dimensions_for(ev.field, " ".join([ev.claim, ev.value, ev.snippet]))
        add(
            EvidenceRecord(
                id=unique_id(ev.id),
                field=ev.field or "general",
                dimensions=dims,
                claim=ev.claim,
                value=ev.value,
                source_url=ev.source_url,
                source_type=source_type,
                snippet=ev.snippet,
                retrieved_at=ev.retrieved_at,
                verified=ev.verified,
                origin="external",
                external=external,
                reliability=clamp(reliability, 0.05, 0.99),
                domain=domain_of(ev.source_url) if linkable else "",
                linkable=linkable,
                raw=ev.raw,
            )
        )

    seen_signal_ids: set[str] = set()
    for signal in candidate.signals:
        if signal.id in seen_signal_ids:
            continue
        seen_signal_ids.add(signal.id)
        source_type = _normalize_source_type(signal.source_type)
        linkable = bool(signal.source_url)
        reliability = kb.source_reliability_value(source_type, False) * (1.0 if linkable else 0.65)
        add(
            EvidenceRecord(
                id=unique_id(f"ev:signal:{signal.id}"),
                field="procurement_signal",
                dimensions=["procurement"],
                claim=signal.description,
                value=signal.type,
                source_url=signal.source_url,
                source_type=source_type,
                snippet=signal.description,
                retrieved_at=signal.date,
                verified=False,
                origin="signal",
                external=source_type not in {"input_claim", "user_input", "inferred"},
                reliability=clamp(reliability, 0.05, 0.95),
                domain=domain_of(signal.source_url) if linkable else "",
                linkable=linkable,
                raw=signal.raw,
            )
        )

    seen_trade_ids: set[str] = set()
    for trade in candidate.trade_history:
        if trade.id in seen_trade_ids:
            continue
        seen_trade_ids.add(trade.id)
        source_type = _normalize_source_type(trade.source_type)
        linkable = bool(trade.source_url)
        reliability = kb.source_reliability_value(source_type, False) * (1.0 if linkable else 0.65)
        add(
            EvidenceRecord(
                id=unique_id(f"ev:trade:{trade.id}"),
                field="trade",
                dimensions=["trade"],
                claim=trade.product_desc or f"HS {trade.hs_code}",
                value=trade.hs_code or "",
                source_url=trade.source_url,
                source_type=source_type,
                snippet=trade.product_desc,
                retrieved_at=trade.date,
                verified=False,
                origin="trade",
                external=True,
                reliability=clamp(reliability, 0.05, 0.95),
                domain=domain_of(trade.source_url) if linkable else "",
                linkable=linkable,
                raw=trade.raw,
            )
        )

    def has_dimension(dimension: str) -> bool:
        return any(dimension in record.dimensions for record in records)

    if candidate.name or candidate.country:
        if not has_dimension("identity"):
            add(
                EvidenceRecord(
                    id=unique_id("input:identity"),
                    field="identity",
                    dimensions=["identity"],
                    claim="；".join(x for x in [candidate.name, candidate.country or ""] if x),
                    value=candidate.country or "",
                    source_url=None,
                    source_type="input_claim",
                    snippet="",
                    retrieved_at=None,
                    verified=False,
                    origin="input_claim",
                    external=False,
                    reliability=0.27,
                    domain="",
                    linkable=False,
                )
            )
    if candidate.products or candidate.description:
        if not has_dimension("products"):
            claim = candidate.product_text or candidate.description
            add(
                EvidenceRecord(
                    id=unique_id("input:products"),
                    field="main_products",
                    dimensions=["products"],
                    claim=claim[:600],
                    value=claim[:600],
                    source_url=None,
                    source_type="input_claim",
                    snippet="",
                    retrieved_at=None,
                    verified=False,
                    origin="input_claim",
                    external=False,
                    reliability=0.27,
                    domain="",
                    linkable=False,
                )
            )
    if candidate.declared_customer_type and not has_dimension("customer_type"):
        add(
            EvidenceRecord(
                id=unique_id("input:customer_type"),
                field="customer_type",
                dimensions=["customer_type"],
                claim=f"自述企业类型：{candidate.declared_customer_type}",
                value=candidate.declared_customer_type,
                source_url=None,
                source_type="input_claim",
                snippet="",
                retrieved_at=None,
                verified=False,
                origin="input_claim",
                external=False,
                reliability=0.27,
                domain="",
                linkable=False,
            )
        )
    manufacturing_parts = [
        *candidate.processes,
        *candidate.certifications,
        *candidate.manufacturing.get("plants", []),
    ]
    if manufacturing_parts and not has_dimension("manufacturing"):
        add(
            EvidenceRecord(
                id=unique_id("input:manufacturing"),
                field="manufacturing",
                dimensions=["manufacturing"],
                claim="；".join(str(x) for x in manufacturing_parts)[:600],
                value="",
                source_url=None,
                source_type="input_claim",
                snippet="",
                retrieved_at=None,
                verified=False,
                origin="input_claim",
                external=False,
                reliability=0.27,
                domain="",
                linkable=False,
            )
        )

    return EvidenceCatalog(records, kb, as_of)


def _dimension_present(candidate: Candidate, dimension: str) -> bool:
    if dimension == "identity":
        return bool(candidate.name or candidate.country)
    if dimension == "products":
        return bool(candidate.products or candidate.description)
    if dimension == "customer_type":
        return bool(candidate.declared_customer_type)
    if dimension == "manufacturing":
        return bool(candidate.processes or candidate.certifications or candidate.manufacturing)
    if dimension == "procurement":
        return bool(candidate.signals)
    if dimension == "trade":
        return bool(candidate.trade_history)
    return False


def score_confidence(
    candidate: Candidate,
    catalog: EvidenceCatalog,
    kb: KnowledgeBase,
    as_of: date,
    contradictions: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    config = kb.confidence_config
    dim_weights = kb.dimension_weights()
    half_life = float(config.get("recency_half_life_days", 540))
    external_min = float(config.get("external_source_min", 0.5))
    contradictions = contradictions or []

    details: dict[str, Any] = {}
    weighted_coverage = 0.0
    weighted_quality = 0.0
    weighted_corroboration = 0.0
    weighted_recency = 0.0
    total_external = 0
    total_input = 0

    for dimension, weight in dim_weights.items():
        rows = catalog.by_dimension(dimension)
        external_rows = [row for row in rows if row.external]
        input_rows = [row for row in rows if not row.external]
        total_external += len(external_rows)
        total_input += len(input_rows)

        if external_rows:
            coverage = 1.0
            best_quality = max(row.reliability for row in external_rows)
            domains = {row.domain for row in external_rows if row.domain}
            if len(domains) >= 3:
                corroboration = 1.0
            elif len(domains) == 2:
                corroboration = 0.65
            elif len(domains) == 1:
                corroboration = 0.30
            else:
                corroboration = 0.0
            recencies = [
                recency_factor(row.retrieved_at, as_of, half_life, missing=0.5)[0]
                for row in external_rows
            ]
            recency = sum(recencies) / len(recencies)
            external = True
        elif input_rows:
            coverage = 0.40
            best_quality = max(row.reliability for row in input_rows)
            corroboration = 0.0
            recency = 0.30
            external = False
        elif dimension == "procurement" and candidate.research.search_completed:
            # An active search that found nothing is still information, but it
            # is not evidence of demand.
            coverage = 0.45
            best_quality = 0.35
            corroboration = 0.25
            recency = 0.5
            external = False
        else:
            coverage = 0.0
            best_quality = 0.0
            corroboration = 0.0
            recency = 0.0
            external = False

        present = _dimension_present(candidate, dimension) or bool(rows)
        if dimension == "procurement" and candidate.research.search_completed:
            present = True
        weighted_coverage += weight * coverage
        weighted_quality += weight * best_quality
        weighted_corroboration += weight * corroboration
        weighted_recency += weight * recency
        details[dimension] = {
            "weight": round(weight, 3),
            "present": present,
            "external": external,
            "coverage": round(coverage, 2),
            "best_reliability": round(best_quality, 2),
            "corroboration": round(corroboration, 2),
            "evidence_count": len(rows),
            "external_evidence_count": len(external_rows),
            "domains": sorted({row.domain for row in external_rows if row.domain}),
            "evidence_ids": [row.id for row in rows[:6]],
        }

    raw = 100.0 * (
        0.45 * weighted_coverage
        + 0.30 * weighted_quality
        + 0.15 * weighted_corroboration
        + 0.10 * weighted_recency
    )
    conflict_penalty = min(
        float(config.get("max_conflict_penalty", 0.35)),
        float(config.get("conflict_penalty_each", 0.15)) * len(contradictions),
    )
    score = raw * (1.0 - conflict_penalty)
    no_external = total_external == 0
    if no_external:
        score = min(score, float(config.get("no_external_cap", 30)))

    warnings: list[str] = []
    if no_external:
        warnings.append("NO_EXTERNAL_EVIDENCE")
    if not _dimension_present(candidate, "products") and not any(
        "products" in row.dimensions for row in catalog.records
    ):
        warnings.append("NO_PRODUCT_DATA")
    if not any("manufacturing" in row.dimensions for row in catalog.records):
        warnings.append("NO_MANUFACTURING_EVIDENCE")
    if not candidate.signals and not candidate.research.search_completed:
        warnings.append("PROCUREMENT_NOT_SEARCHED")
    if contradictions:
        warnings.append("CONTRADICTORY_EVIDENCE")

    return {
        "score": round(clamp(score, 0.0, 100.0), 1),
        "raw_score": round(raw, 1),
        "conflict_penalty": round(conflict_penalty, 2),
        "no_external_evidence": no_external,
        "external_evidence_count": total_external,
        "input_claim_count": total_input,
        "dimensions": details,
        "warnings": warnings,
    }
