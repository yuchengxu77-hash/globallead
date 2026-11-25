"""Target-market access, demand and compliance-readiness matching."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .kb import KnowledgeBase
from .models import Candidate, UserProfile
from .util import clamp


@dataclass
class MarketDetail:
    score: float
    country_score: float
    demand_fit: float
    compliance_fit: float
    access: str
    eligible: bool
    target: str | None
    candidate_country: str | None
    matched_targets: list[dict[str, Any]]
    demand_index: float
    required_certifications: list[str]
    compliance_gaps: list[str]
    notes: list[str] = field(default_factory=list)
    knowledge_refs: list[str] = field(default_factory=list)
    unknowns: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "score": round(self.score, 1),
            "country_score": round(self.country_score, 1),
            "demand_fit": round(self.demand_fit, 1),
            "compliance_fit": round(self.compliance_fit, 1),
            "access": self.access,
            "eligible": self.eligible,
            "target": self.target,
            "candidate_country": self.candidate_country,
            "matched_targets": self.matched_targets,
            "demand_index": round(self.demand_index, 3),
            "required_certifications": self.required_certifications,
            "compliance_gaps": self.compliance_gaps,
            "notes": self.notes,
            "knowledge_refs": self.knowledge_refs,
            "unknowns": self.unknowns,
        }


def _cert_present(user_certs: list[str], required: str) -> bool:
    needle = required.casefold().replace(" ", "")
    for cert in user_certs:
        haystack = cert.casefold().replace(" ", "")
        if needle in haystack or haystack in needle:
            return True
    return False


class MarketMatcher:
    def __init__(self, kb: KnowledgeBase):
        self.kb = kb

    def match(
        self,
        user: UserProfile,
        candidate: Candidate,
        user_category: str | None,
    ) -> MarketDetail:
        candidate_country = self.kb.normalize_country(candidate.country)
        targets: list[tuple[str, str]] = []
        for raw in user.target_countries:
            normalized = self.kb.normalize_market(raw)
            if not normalized:
                continue
            kind = "region" if normalized in self.kb.data.get("region_aliases", {}) else "country"
            targets.append((normalized, kind))
        if not targets:
            targets = [("DE", "country")]

        served: set[str] = set()
        for value in candidate.markets_served:
            normalized = self.kb.normalize_market(value)
            if normalized:
                served.add(normalized)

        best: dict[str, Any] | None = None
        matched_targets: list[dict[str, Any]] = []
        notes: list[str] = []
        unknowns: list[str] = []
        if not candidate_country:
            unknowns.append("candidate_country")

        for target, kind in targets:
            if kind == "region":
                if candidate_country and self.kb.region_of(candidate_country) == target:
                    country_score, access = 82.0, "region_direct"
                elif target in served:
                    country_score, access = 78.0, "served"
                else:
                    country_score, access = 18.0, "out_of_market"
            else:
                if candidate_country and candidate_country == target:
                    country_score, access = 100.0, "direct"
                elif target in served:
                    country_score, access = 85.0, "served"
                elif candidate_country and self.kb.same_region(candidate_country, target):
                    country_score, access = 55.0, "regional"
                elif not candidate_country:
                    country_score, access = 40.0, "unknown"
                else:
                    country_score, access = 10.0, "out_of_market"
            row = {
                "target": target,
                "kind": kind,
                "label_zh": self.kb.market_label(target, "zh")
                if kind == "country"
                else target,
                "country_score": country_score,
                "access": access,
            }
            matched_targets.append(row)
            if best is None or country_score > best["country_score"]:
                best = row

        best = best or {
            "target": None,
            "kind": "country",
            "country_score": 10.0,
            "access": "out_of_market",
        }
        country_score = float(best["country_score"])
        access = str(best["access"])
        eligible = access in {"direct", "served", "region_direct"}

        # Sector demand in the target market.
        sector = self.kb.category_sector(user_category)
        profile = self.kb.market_profile(best["target"]) if best["target"] in self.kb.markets else {}
        demand_map = profile.get("demand", {})
        if sector == "automotive":
            demand_index = float(demand_map.get("automotive", 0.6))
        elif sector == "industrial":
            demand_index = float(demand_map.get("industrial", 0.6))
        elif sector == "cross":
            demand_index = max(
                float(demand_map.get("automotive", 0.6)),
                float(demand_map.get("industrial", 0.6)),
            )
        else:
            demand_index = 0.6
        demand_fit = 100.0 * demand_index

        # Compliance readiness is about the supplier's capability versus the
        # market's formal requirement; it is not a judgement of the buyer.
        if sector == "cross":
            applications = set(user.product.applications) | set(
                self.kb.category_applications(user_category)
            )
            requirement_sector = "automotive" if "automotive" in applications else "industrial"
        else:
            requirement_sector = sector
        required = [
            str(x)
            for x in profile.get("required_certifications", {}).get(requirement_sector, [])
        ]
        user_certs = user.certifications
        gaps = [cert for cert in required if not _cert_present(user_certs, cert)]
        if not required:
            compliance_fit = 100.0
        elif not gaps:
            compliance_fit = 100.0
        elif len(gaps) < len(required):
            compliance_fit = 55.0
        else:
            compliance_fit = 25.0

        score = 0.55 * country_score + 0.25 * demand_fit + 0.20 * compliance_fit
        if not eligible:
            score = min(score, 52.0)
            notes.append("Market access is not evidenced; priority is capped")
        if access == "regional":
            notes.append("Same region as target, but no direct market evidence")
        if gaps:
            notes.append("Supplier compliance gap for this market: " + ", ".join(gaps))
        if not profile:
            notes.append("No market profile; demand defaults to neutral")
            unknowns.append("market_profile")

        if candidate_country and best["target"] and access == "direct":
            notes.append("Candidate is headquartered in the target country")
        elif access == "served":
            notes.append("Candidate evidences that it serves the target market")

        refs = [f"kb:market:{best['target']}"] if best["target"] in self.kb.markets else []
        return MarketDetail(
            score=round(clamp(score, 0.0, 100.0), 1),
            country_score=country_score,
            demand_fit=demand_fit,
            compliance_fit=compliance_fit,
            access=access,
            eligible=eligible,
            target=best["target"],
            candidate_country=candidate_country,
            matched_targets=matched_targets,
            demand_index=demand_index,
            required_certifications=required,
            compliance_gaps=gaps,
            notes=notes,
            knowledge_refs=refs,
            unknowns=unknowns,
        )
