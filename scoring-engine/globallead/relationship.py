"""Customer / competitor / supplier relationship classification."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .company_type import TypeDetail
from .models import Candidate
from .product import ProductMatchDetail
from .supply_chain import SupplyChainDetail
from .util import clamp


@dataclass
class RelationshipDetail:
    relationship: str
    confidence: float
    competitor_risk: float
    customer_score: float
    channel_score: float
    supplier_score: float
    competitor_score: float
    unrelated_score: float
    scores: dict[str, float]
    notes: list[str] = field(default_factory=list)
    unknowns: list[str] = field(default_factory=list)

    @property
    def is_customer(self) -> bool:
        return self.relationship in {"customer", "channel_customer"}

    @property
    def is_competitor(self) -> bool:
        return self.relationship == "competitor"

    @property
    def is_supplier(self) -> bool:
        return self.relationship == "supplier"

    def to_dict(self) -> dict[str, Any]:
        return {
            "relationship": self.relationship,
            "confidence": round(self.confidence, 3),
            "competitor_risk": round(self.competitor_risk, 1),
            "is_customer": self.is_customer,
            "is_competitor": self.is_competitor,
            "is_supplier": self.is_supplier,
            "role_scores": {k: round(v, 1) for k, v in self.scores.items()},
            "notes": self.notes,
            "unknowns": self.unknowns,
        }


class RelationshipClassifier:
    def __init__(self, evidence_quality: float = 0.0):
        self.evidence_quality = clamp(evidence_quality)

    def classify(
        self,
        candidate: Candidate,
        product: ProductMatchDetail,
        chain: SupplyChainDetail,
        type_detail: TypeDetail,
        type_role: str = "unknown",
    ) -> RelationshipDetail:
        role = type_role or "unknown"
        if role == "unknown":
            if chain.channel:
                role = "channel"
            elif chain.supplier:
                role = "supplier"
            elif chain.peer:
                role = "peer"

        direct = product.direct_similarity
        same_category = any(
            relation.get("kind") == "same" for relation in product.category_relations
        )
        downstream = chain.relation_kind == "downstream"
        upstream = chain.relation_kind == "upstream"

        competitor = 0.0
        if same_category and not chain.channel:
            competitor = 78.0 + 18.0 * direct
        elif direct >= 0.62 and role == "peer":
            competitor = 62.0 + 35.0 * direct
        elif direct >= 0.55 and role == "unknown":
            competitor = 38.0 + 30.0 * direct
        if same_category and "manufactur" in " ".join(candidate.processes).casefold():
            competitor = max(competitor, 88.0)
        if chain.channel:
            competitor = min(competitor, 20.0)
        competitor = clamp(competitor, 0.0, 100.0)

        supplier = 0.0
        if upstream:
            supplier = 88.0
        if role == "supplier":
            supplier = max(supplier, 92.0)
        if candidate.declared_customer_type and "raw material" in candidate.declared_customer_type.casefold():
            supplier = max(supplier, 85.0)

        channel = 0.0
        if chain.channel:
            channel = 45.0 + 50.0 * direct + (10.0 if product.candidate_categories else 0.0)
            channel = clamp(channel, 0.0, 95.0)

        customer = 0.0
        if downstream:
            customer = 45.0 + 0.36 * chain.score + 0.19 * product.score
        elif chain.stage == "adjacent":
            customer = 25.0 + 0.25 * product.score
        if role in {"customer", "buyer"}:
            customer = max(customer, 42.0 + 0.32 * product.score)
        if product.score >= 60 and not same_category and not chain.channel:
            customer = max(customer, 38.0 + 0.30 * product.score)
        customer = clamp(customer, 0.0, 100.0)

        unrelated = 0.0
        if product.score < 28 and chain.score < 30:
            unrelated = 72.0
        elif not product.candidate_categories and not chain.channel and product.score < 35:
            unrelated = 62.0

        scores = {
            "customer": customer,
            "channel_customer": channel,
            "supplier": supplier,
            "competitor": competitor,
            "unrelated": unrelated,
        }
        ranked = sorted(scores.items(), key=lambda item: -item[1])
        primary, top = ranked[0]
        second = ranked[1][1] if len(ranked) > 1 else 0.0
        notes: list[str] = []
        unknowns: list[str] = []

        if competitor >= 65.0:
            relationship = "competitor"
        elif supplier >= 60.0 and competitor < 50.0:
            relationship = "supplier"
        elif channel >= 60.0:
            relationship = "channel_customer"
        elif customer >= 45.0:
            relationship = "customer"
        elif top >= 45.0 and product.score >= 45.0:
            relationship = "unknown"
            unknowns.append("relationship_unresolved")
            notes.append("Product relevance exists, but the buying role is not supported by evidence")
        else:
            relationship = "unrelated"

        top_score = scores.get(relationship, top)
        margin = (top_score - second) / max(top_score, 1e-9) if top_score else 0.0
        confidence = 0.45 + 0.35 * min(top_score / 100.0, 1.0) + 0.20 * margin
        confidence *= 0.72 + 0.28 * self.evidence_quality
        if relationship == "unknown":
            confidence = min(confidence, 0.50)
        if relationship == "unrelated":
            confidence = min(confidence, 0.72)
        if role == "unknown" and relationship == "customer":
            confidence *= 0.90
        confidence = clamp(confidence, 0.0, 0.95)

        if relationship == "competitor":
            notes.append("Product catalogue overlaps the supplier's own offering")
        if relationship == "supplier":
            notes.append("Candidate sits upstream in the bill of materials")
        if relationship == "channel_customer":
            notes.append("Candidate distributes or resells rather than consuming the part")
        if relationship == "customer":
            notes.append("Candidate's products consume the supplier's component category")

        return RelationshipDetail(
            relationship=relationship,
            confidence=confidence,
            competitor_risk=competitor,
            customer_score=customer,
            channel_score=channel,
            supplier_score=supplier,
            competitor_score=competitor,
            unrelated_score=unrelated,
            scores=scores,
            notes=notes,
            unknowns=unknowns,
        )
