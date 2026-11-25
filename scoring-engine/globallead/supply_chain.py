"""Supply-chain role and adjacency matching."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .kb import KnowledgeBase
from .models import Candidate
from .util import clamp


@dataclass
class SupplyChainDetail:
    score: float
    relation_kind: str
    relation_path: list[str]
    best_category: str | None
    stage: str
    channel: bool
    supplier: bool
    peer: bool
    relation_scores: dict[str, float]
    candidate_categories: list[str]
    notes: list[str] = field(default_factory=list)
    unknowns: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "score": round(self.score, 1),
            "relation_kind": self.relation_kind,
            "relation_path": self.relation_path,
            "best_category": self.best_category,
            "stage": self.stage,
            "channel": self.channel,
            "supplier": self.supplier,
            "peer": self.peer,
            "relation_scores": {k: round(v, 1) for k, v in self.relation_scores.items()},
            "candidate_categories": self.candidate_categories,
            "notes": self.notes,
            "unknowns": self.unknowns,
        }


class SupplyChainMatcher:
    def __init__(self, kb: KnowledgeBase):
        self.kb = kb

    def match(
        self,
        user_category: str | None,
        candidate: Candidate,
        candidate_categories: list[str],
        product_direct_similarity: float,
    ) -> SupplyChainDetail:
        type_id = self.kb.normalize_customer_type(candidate.declared_customer_type)
        type_info = self.kb.type_info(type_id) if type_id else {}
        role = type_info.get("role", "unknown")
        notes: list[str] = []
        unknowns: list[str] = []

        category_scores: list[tuple[float, str, dict[str, Any]]] = []
        for category in candidate_categories:
            relation = self.kb.relation(user_category, category)
            kind = relation["kind"]
            if kind == "same":
                value = 8.0
            elif kind == "downstream":
                value = {1: 94.0, 2: 84.0, 3: 72.0}.get(relation["distance"], 62.0)
            elif kind == "upstream":
                value = {1: 12.0, 2: 20.0, 3: 28.0}.get(relation["distance"], 32.0)
            elif kind == "same_sector":
                value = 34.0
            elif kind == "unknown":
                value = 30.0
            else:
                value = 6.0
            category_scores.append((value, category, relation))

        category_scores.sort(key=lambda row: -row[0])
        if category_scores:
            best_value, best_category, best_relation = category_scores[0]
        else:
            best_value, best_category, best_relation = 30.0, None, {"kind": "unknown", "path": []}
            unknowns.append("candidate_category")

        relation_scores: dict[str, float] = {}
        for value, category, relation in category_scores:
            relation_scores[category] = max(value, relation_scores.get(category, 0.0))

        channel = False
        channel_score = 0.0
        if role == "channel":
            channel = True
            if product_direct_similarity >= 0.50:
                channel_score = 88.0
            elif product_direct_similarity >= 0.30:
                channel_score = 80.0
            elif candidate_categories:
                channel_score = 68.0
            else:
                channel_score = 56.0
            notes.append("Candidate is a distribution channel")

        supplier = best_relation.get("kind") == "upstream" or role == "supplier"
        peer = best_relation.get("kind") == "same" and role != "channel"

        score = best_value
        if channel:
            score = max(score, channel_score)
            best_relation = {"kind": "channel", "path": [user_category, best_category] if best_category else []}
            best_category = best_category or "distributor_industrial"
        if role == "supplier":
            score = min(score, 18.0)
            supplier = True
            notes.append("Candidate is an upstream material/service supplier")
        if peer:
            score = min(score, 10.0)
            notes.append("Candidate appears to be a same-stage peer")

        if not user_category:
            score = min(score, 30.0)
            unknowns.append("user_category")
        if not candidate_categories:
            if role == "buyer":
                score = max(score, 42.0)
                notes.append("Category unresolved, but company type is a buyer")
            else:
                score = min(score, 35.0)

        stage = {
            "downstream": "downstream_customer",
            "channel": "channel_customer",
            "upstream": "supplier",
            "same": "peer",
            "same_sector": "adjacent",
            "unrelated": "unrelated",
            "unknown": "unknown",
        }.get(best_relation.get("kind", "unknown"), "unknown")

        return SupplyChainDetail(
            score=round(clamp(score, 0.0, 100.0), 1),
            relation_kind=str(best_relation.get("kind", "unknown")),
            relation_path=[str(x) for x in best_relation.get("path", [])],
            best_category=best_category,
            stage=stage,
            channel=channel,
            supplier=supplier,
            peer=peer,
            relation_scores=relation_scores,
            candidate_categories=candidate_categories,
            notes=notes,
            unknowns=unknowns,
        )
