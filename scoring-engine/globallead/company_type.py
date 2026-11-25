"""Enterprise-type identification and target-type compatibility."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable

from .kb import KnowledgeBase
from .models import Candidate
from .textnorm import compact_text, normalize_text
from .util import clamp


# Target-type compatibility. Values are deliberately conservative: "Tier 1"
# is a strong target for a component maker, "contract manufacturer" is not.
_COMPATIBILITY: dict[str, dict[str, float]] = {
    "automotive_tier1": {
        "automotive_tier1": 1.0,
        "automotive_oem": 0.90,
        "automotive_tier2": 0.75,
        "automotive_supplier": 0.65,
        "industrial_oem": 0.60,
        "engineering_integrator": 0.55,
        "contract_manufacturer": 0.45,
        "end_user": 0.40,
        "distributor": 0.35,
        "aftermarket_distributor": 0.25,
        "trading_company": 0.25,
        "materials_supplier": 0.15,
    },
    "automotive_oem": {
        "automotive_oem": 1.0,
        "automotive_tier1": 0.85,
        "automotive_supplier": 0.55,
        "automotive_tier2": 0.55,
        "industrial_oem": 0.45,
        "contract_manufacturer": 0.35,
        "distributor": 0.25,
        "aftermarket_distributor": 0.20,
        "materials_supplier": 0.10,
    },
    "automotive_tier2": {
        "automotive_tier2": 1.0,
        "automotive_tier1": 0.85,
        "automotive_supplier": 0.75,
        "automotive_oem": 0.65,
        "contract_manufacturer": 0.40,
        "distributor": 0.35,
        "materials_supplier": 0.20,
    },
    "automotive_supplier": {
        "automotive_supplier": 1.0,
        "automotive_tier2": 0.80,
        "automotive_tier1": 0.75,
        "automotive_oem": 0.55,
        "contract_manufacturer": 0.40,
        "distributor": 0.35,
        "materials_supplier": 0.20,
    },
    "industrial_oem": {
        "industrial_oem": 1.0,
        "engineering_integrator": 0.85,
        "end_user": 0.70,
        "distributor": 0.55,
        "automotive_tier1": 0.55,
        "contract_manufacturer": 0.50,
        "automotive_supplier": 0.40,
        "trading_company": 0.35,
        "materials_supplier": 0.15,
    },
    "engineering_integrator": {
        "engineering_integrator": 1.0,
        "industrial_oem": 0.80,
        "end_user": 0.65,
        "automotive_tier1": 0.45,
        "contract_manufacturer": 0.40,
        "distributor": 0.35,
    },
    "distributor": {
        "distributor": 1.0,
        "aftermarket_distributor": 0.90,
        "trading_company": 0.85,
        "industrial_oem": 0.45,
        "automotive_tier1": 0.35,
        "materials_supplier": 0.25,
    },
    "aftermarket_distributor": {
        "aftermarket_distributor": 1.0,
        "distributor": 0.90,
        "trading_company": 0.80,
        "automotive_tier1": 0.25,
        "industrial_oem": 0.25,
    },
    "trading_company": {
        "trading_company": 1.0,
        "distributor": 0.85,
        "aftermarket_distributor": 0.80,
        "industrial_oem": 0.35,
        "automotive_tier1": 0.25,
    },
    "contract_manufacturer": {
        "contract_manufacturer": 1.0,
        "automotive_tier2": 0.65,
        "automotive_supplier": 0.55,
        "industrial_oem": 0.45,
        "distributor": 0.30,
    },
    "materials_supplier": {
        "materials_supplier": 1.0,
        "distributor": 0.40,
        "contract_manufacturer": 0.30,
        "automotive_tier2": 0.20,
    },
    "end_user": {
        "end_user": 1.0,
        "industrial_oem": 0.65,
        "engineering_integrator": 0.60,
        "distributor": 0.30,
    },
}


@dataclass
class TypeDetail:
    primary: str
    confidence: float
    scores: dict[str, float]
    matched_patterns: dict[str, list[str]]
    declared: str | None
    declared_supported: bool
    alternatives: list[dict[str, Any]]
    evidence_text_used: bool
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "primary": self.primary,
            "confidence": round(self.confidence, 3),
            "scores": {k: round(v, 3) for k, v in self.scores.items()},
            "matched_patterns": self.matched_patterns,
            "declared": self.declared,
            "declared_supported": self.declared_supported,
            "alternatives": self.alternatives,
            "evidence_text_used": self.evidence_text_used,
            "notes": self.notes,
        }


class TypeDetector:
    def __init__(self, kb: KnowledgeBase):
        self.kb = kb

    def detect(
        self,
        candidate: Candidate,
        evidence_text: str = "",
        type_evidence_quality: float = 0.0,
    ) -> TypeDetail:
        text = " | ".join(
            [
                candidate.name,
                candidate.description,
                *[p.text for p in candidate.products],
                *candidate.industry_tags,
                *candidate.processes,
                *candidate.certifications,
                str(candidate.manufacturing.get("description", "")),
                evidence_text,
            ]
        )
        normalized = normalize_text(text)
        compact = compact_text(text)
        declared = self.kb.normalize_customer_type(candidate.declared_customer_type)

        scores: dict[str, float] = {}
        matched: dict[str, list[str]] = {}
        for type_id, info in self.kb.customer_types.items():
            score = 0.0
            hits: list[str] = []
            for pattern in info.get("patterns", []):
                pattern_text = str(pattern.get("text", ""))
                if not pattern_text:
                    continue
                pcompact = compact_text(pattern_text)
                if pcompact and (pcompact in compact or normalize_text(pattern_text) in normalized):
                    score += float(pattern.get("weight", 0.5))
                    hits.append(pattern_text)
            if hits:
                scores[type_id] = min(score, 2.0)
                matched[type_id] = hits
            else:
                scores[type_id] = 0.0
                matched[type_id] = []

        cert_text = " ".join(candidate.certifications).casefold()
        if "iatf" in cert_text or "iatf 16949" in cert_text:
            scores["automotive_supplier"] = scores.get("automotive_supplier", 0.0) + 0.45
            matched.setdefault("automotive_supplier", []).append("IATF 16949")
            # A quality-system certificate alone does not prove Tier 2 status;
            # it only raises the likelihood of being an automotive supplier.
            scores["automotive_tier2"] = scores.get("automotive_tier2", 0.0) + 0.12
        if "iso 9001" in cert_text:
            scores["contract_manufacturer"] = scores.get("contract_manufacturer", 0.0) + 0.12

        if candidate.processes or candidate.manufacturing.get("plants"):
            scores["contract_manufacturer"] = scores.get("contract_manufacturer", 0.0) + 0.18
            matched.setdefault("contract_manufacturer", []).append("manufacturing capability")
            if "iatf" in cert_text:
                scores["automotive_supplier"] = scores.get("automotive_supplier", 0.0) + 0.10

        declared_supported = False
        if declared:
            before = scores.get(declared, 0.0)
            scores[declared] = before + 1.0
            matched.setdefault(declared, []).append("declared by input")
            declared_supported = before >= 0.25
            if not declared_supported:
                matched[declared].append("declared-only")

        ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
        primary, top = ranked[0] if ranked else ("unknown", 0.0)
        second = ranked[1][1] if len(ranked) > 1 else 0.0
        if top < 0.30:
            return TypeDetail(
                primary="unknown",
                confidence=0.0,
                scores=scores,
                matched_patterns=matched,
                declared=declared,
                declared_supported=False,
                alternatives=[],
                evidence_text_used=bool(evidence_text),
                notes=["No enterprise-type signal found"],
            )

        margin = (top - second) / max(top, 1e-9)
        quality = (
            type_evidence_quality / 100.0
            if type_evidence_quality > 1.0
            else type_evidence_quality
        )
        evidence_factor = 0.75 + 0.25 * clamp(quality)
        confidence = (0.35 + 0.32 * min(top, 1.20) + 0.25 * margin) * evidence_factor
        if declared and primary == declared and not declared_supported:
            # Self-declaration without independent type language is weaker.
            confidence = min(confidence, 0.58)
        if not evidence_text:
            confidence *= 0.92
        confidence = clamp(confidence, 0.0, 0.95)

        alternatives = [
            {
                "type": type_id,
                "label_zh": self.kb.type_label(type_id, "zh"),
                "label_en": self.kb.type_label(type_id, "en"),
                "score": round(score, 3),
            }
            for type_id, score in ranked[1:4]
            if score >= 0.25
        ]
        notes: list[str] = []
        if declared and declared != primary:
            notes.append(f"Declared type {declared} differs from detected {primary}")
        if primary == "unknown":
            notes.append("Enterprise type unresolved")
        return TypeDetail(
            primary=primary,
            confidence=confidence,
            scores=scores,
            matched_patterns=matched,
            declared=declared,
            declared_supported=declared_supported,
            alternatives=alternatives,
            evidence_text_used=bool(evidence_text),
            notes=notes,
        )


def target_type_fit(
    kb: KnowledgeBase,
    primary: str,
    confidence: float,
    target_types: Iterable[str],
    relationship: str = "unknown",
) -> tuple[float, list[dict[str, Any]], list[str]]:
    """Return fit 0..100, per-target details, and warnings."""
    targets = [t for t in target_types if t]
    warnings: list[str] = []
    if not targets:
        targets = [
            kb.normalize_customer_type(x) or ""
            for x in kb.industry_profile().get("default_target_customer_types", [])
        ]
        targets = [t for t in targets if t]
        warnings.append("TARGET_TYPES_DEFAULTED")

    if primary == "unknown":
        base = 42.0
        details = [
            {
                "target": target,
                "label_zh": kb.type_label(target, "zh"),
                "fit": 42.0,
                "compatible": False,
                "reason": "enterprise type unknown",
            }
            for target in targets
        ]
    else:
        details = []
        best = 0.0
        for target in targets:
            matrix = _COMPATIBILITY.get(target, {})
            value = matrix.get(primary, 0.35 if target == primary else 0.30)
            value *= 0.62 + 0.38 * clamp(confidence)
            if value > best:
                best = value
            details.append(
                {
                    "target": target,
                    "label_zh": kb.type_label(target, "zh"),
                    "fit": round(100.0 * value, 1),
                    "compatible": value >= 0.6,
                    "reason": "exact type match" if target == primary else "compatible role",
                }
            )
        base = 100.0 * best

    if relationship == "competitor":
        base = min(base, 20.0)
    elif relationship == "supplier":
        base = min(base, 25.0)
    elif relationship == "unrelated":
        base = min(base, 30.0)
    return round(clamp(base, 0.0, 100.0), 1), details, warnings
