"""Weight profiles, commercial scale, composite scores and priority bands."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .errors import WeightProfileError
from .kb import KnowledgeBase
from .models import Candidate
from .util import clamp, log_scale, read_json


WEIGHT_KEYS = (
    "product_match",
    "supply_chain_fit",
    "customer_type_fit",
    "market_fit",
    "procurement_signal",
    "commercial_scale",
)
MATCH_KEYS = ("product_match", "supply_chain_fit", "customer_type_fit", "market_fit")
KNOWN_WEIGHT_KEYS = set(WEIGHT_KEYS)


@dataclass
class WeightProfile:
    id: str
    industry: str
    weights: dict[str, float]
    source: str
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "industry": self.industry,
            "weights": {key: round(value, 4) for key, value in self.weights.items()},
            "source": self.source,
            "notes": self.notes,
        }


def validate_weights(weights: dict[str, Any]) -> dict[str, float]:
    if not isinstance(weights, dict) or not weights:
        raise WeightProfileError("weights must be a non-empty object")
    unknown = set(weights) - KNOWN_WEIGHT_KEYS
    if unknown:
        raise WeightProfileError(
            f"Unknown weight keys: {sorted(unknown)}; expected {list(WEIGHT_KEYS)}"
        )
    missing = KNOWN_WEIGHT_KEYS - set(weights)
    if missing:
        raise WeightProfileError(f"Missing weight keys: {sorted(missing)}")
    parsed: dict[str, float] = {}
    for key, value in weights.items():
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise WeightProfileError(f"Weight {key!r} is not numeric") from exc
        if number < 0 or number > 1:
            raise WeightProfileError(f"Weight {key!r} must be between 0 and 1")
        parsed[key] = number
    total = sum(parsed.values())
    if total <= 0:
        raise WeightProfileError("Weights must sum to a positive value")
    return {key: parsed[key] / total for key in WEIGHT_KEYS}


def load_weight_profile(
    kb: KnowledgeBase,
    industry: str | None = None,
    path: str | None = None,
    override: dict[str, Any] | None = None,
) -> WeightProfile:
    industry_id = industry or kb.data.get("default_industry", "industrial_auto_parts")
    base = kb.weights_for_industry(industry_id)
    notes: list[str] = []
    source = f"knowledge_base:industries.{industry_id}"
    profile_id = f"{industry_id}-default"
    incoming: dict[str, Any] = {}

    if path:
        payload = read_json(path)
        if not isinstance(payload, dict):
            raise WeightProfileError("Weight profile file must contain a JSON object")
        nested_profile = payload.get("profile") if isinstance(payload.get("profile"), dict) else {}
        if isinstance(payload.get("weights"), dict):
            incoming = payload["weights"]
        elif isinstance(nested_profile.get("weights"), dict):
            incoming = nested_profile["weights"]
        elif set(payload) <= KNOWN_WEIGHT_KEYS:
            incoming = payload
        else:
            raise WeightProfileError(
                "Weight profile must contain a weights object (optionally nested under profile)"
            )
        profile_id = str(
            payload.get("id")
            or nested_profile.get("id")
            or profile_id
        )
        source = path
        notes.append("Loaded custom weight profile")
    if override:
        incoming = {**incoming, **override}
        notes.append("Runtime weight override applied")
    if incoming:
        base = {**base, **incoming}
    weights = validate_weights(base)
    return WeightProfile(
        id=profile_id,
        industry=industry_id,
        weights=weights,
        source=source,
        notes=notes,
    )


@dataclass
class ScaleDetail:
    score: float
    employees: float | None
    revenue_eur_m: float | None
    band: str
    unknown: bool
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "score": round(self.score, 1),
            "employees": self.employees,
            "revenue_eur_m": self.revenue_eur_m,
            "band": self.band,
            "unknown": self.unknown,
            "notes": self.notes,
        }


def commercial_scale(candidate: Candidate) -> ScaleDetail:
    employees = candidate.employees
    revenue = candidate.revenue_eur_m
    notes: list[str] = []
    components: list[float] = []
    if employees and employees > 0:
        components.append(log_scale(employees, 5, 100_000))
    if revenue and revenue > 0:
        components.append(log_scale(revenue, 1, 10_000))
    if not components:
        return ScaleDetail(
            score=35.0,
            employees=employees,
            revenue_eur_m=revenue,
            band="unknown",
            unknown=True,
            notes=["Company size is not evidenced; neutral-low prior used"],
        )
    normalized = sum(components) / len(components)
    score = 100.0 * (0.25 + 0.75 * normalized)
    if score < 40:
        band = "small"
    elif score < 65:
        band = "mid"
    elif score < 85:
        band = "large"
    else:
        band = "very_large"
    if employees:
        notes.append(f"Employees: {int(employees)}")
    if revenue:
        notes.append(f"Revenue (EUR m): {revenue}")
    return ScaleDetail(
        score=round(clamp(score, 0.0, 100.0), 1),
        employees=employees,
        revenue_eur_m=revenue,
        band=band,
        unknown=False,
        notes=notes,
    )


def compute_composite(
    component_scores: dict[str, float],
    weights: dict[str, float],
    confidence: float,
    relationship: str,
    customer_type: str,
    market_eligible: bool,
    no_external_evidence: bool,
    kb: KnowledgeBase,
) -> dict[str, Any]:
    priority_config = kb.priority_config
    floors = priority_config.get("bands", {})
    factors = priority_config.get("relationship_factors", {})
    caps = priority_config.get("caps", {})

    match_denominator = sum(weights[key] for key in MATCH_KEYS) or 1.0
    match_score = sum(
        weights[key] * component_scores[key] for key in MATCH_KEYS
    ) / match_denominator
    potential = sum(weights[key] * component_scores[key] for key in WEIGHT_KEYS)

    relationship_factor = float(factors.get(relationship, 0.5))
    confidence_floor = float(priority_config.get("confidence_floor", 0.55))
    confidence_factor = confidence_floor + (1.0 - confidence_floor) * clamp(confidence / 100.0)
    raw_priority = potential * relationship_factor * confidence_factor

    applied_caps: list[dict[str, Any]] = []

    def cap(name: str, value: float, reason: str) -> None:
        nonlocal raw_priority
        if raw_priority > value:
            applied_caps.append({"cap": name, "value": value, "reason": reason})
            raw_priority = value

    if relationship == "competitor":
        cap("competitor", float(caps.get("competitor", 15)), "Competitor, not a customer")
    elif relationship == "supplier":
        cap("supplier", float(caps.get("supplier", 25)), "Upstream supplier, not a customer")
    elif relationship == "unrelated":
        cap("unrelated", float(caps.get("unrelated", 30)), "No credible demand relationship")
    elif relationship == "unknown":
        cap(
            "unknown_relationship",
            float(caps.get("unknown_relationship", 55)),
            "Buying role is unresolved",
        )
    if no_external_evidence:
        cap(
            "no_external_evidence",
            float(caps.get("no_external_evidence", 46)),
            "No external evidence; input claims only",
        )
    if confidence < 25:
        cap("confidence_below_25", float(caps.get("confidence_below_25", 40)), "Very low confidence")
    elif confidence < 40:
        cap("confidence_below_40", float(caps.get("confidence_below_40", 55)), "Low confidence")
    if customer_type == "unknown":
        cap(
            "unknown_customer_type",
            float(caps.get("unknown_customer_type", 70)),
            "Customer type unknown",
        )
    if not market_eligible:
        cap(
            "market_ineligible",
            float(caps.get("market_ineligible", 48)),
            "Target-market access not evidenced",
        )

    priority = clamp(raw_priority, 0.0, 100.0)
    band_a = float(floors.get("A", 74))
    band_b = float(floors.get("B", 58))
    band_c = float(floors.get("C", 40))
    min_conf_a = float(priority_config.get("minimum_confidence_for_A", 58))

    if (
        priority >= band_a
        and confidence >= min_conf_a
        and relationship in {"customer", "channel_customer"}
        and market_eligible
    ):
        band = "A"
    elif priority >= band_b and confidence >= 30:
        band = "B"
    elif priority >= band_c:
        band = "C"
    else:
        band = "D"

    labels_zh = {"A": "优先开发", "B": "重点跟进", "C": "持续观察", "D": "暂不开发"}
    labels_en = {"A": "Priority", "B": "Follow up", "C": "Monitor", "D": "Do not pursue"}
    return {
        "match_score": round(match_score, 1),
        "purchase_potential": round(clamp(potential, 0.0, 100.0), 1),
        "priority": round(priority, 1),
        "priority_band": band,
        "priority_label": labels_zh[band],
        "priority_label_en": labels_en[band],
        "relationship_factor": round(relationship_factor, 3),
        "confidence_factor": round(confidence_factor, 3),
        "raw_priority_before_caps": round(
            potential * relationship_factor * confidence_factor, 1
        ),
        "caps_applied": applied_caps,
        "bands": {"A": band_a, "B": band_b, "C": band_c},
        "component_contributions": {
            key: round(weights[key] * component_scores[key], 2) for key in WEIGHT_KEYS
        },
        "match_component_contributions": {
            key: round(weights[key] / match_denominator * component_scores[key], 2)
            for key in MATCH_KEYS
        },
    }
