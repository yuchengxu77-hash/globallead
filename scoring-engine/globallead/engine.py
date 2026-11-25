"""GlobalLead AI scoring engine orchestration."""

from __future__ import annotations

from datetime import date
from typing import Any

from .company_type import TypeDetector, target_type_fit
from .errors import InputValidationError
from .evidence import build_catalog, score_confidence
from .explain import ExplanationBuilder, find_contradictions
from .kb import KnowledgeBase, load_knowledge_base
from .market import MarketMatcher
from .models import Case, parse_case
from .product import ProductMatcher
from .relationship import RelationshipClassifier
from .scoring import (
    WeightProfile,
    commercial_scale,
    compute_composite,
    load_weight_profile,
)
from .signals import SignalScorer
from .supply_chain import SupplyChainMatcher
from .util import as_of_date, now_iso, stable_hash, unique_texts
from .version import ENGINE_NAME, ENGINE_VERSION, SCHEMA_VERSION


class ScoringEngine:
    """Stateless scoring engine.

    Parameters
    ----------
    kb_path:
        Optional JSON overlay merged onto the bundled industry KB.
    weights_path:
        Optional custom weight profile (JSON with a ``weights`` object).
    weight_override:
        Runtime weights, mainly for tests/experiments.
    language:
        Default explanation language (``zh`` or ``en``).
    """

    def __init__(
        self,
        kb_path: str | None = None,
        weights_path: str | None = None,
        weight_override: dict[str, Any] | None = None,
        language: str = "zh",
    ):
        self.kb_path = kb_path
        self.weights_path = weights_path
        self.weight_override = weight_override
        self.language = "zh" if language == "zh" else "en"
        self.kb: KnowledgeBase = load_knowledge_base(kb_path)
        self.product_matcher = ProductMatcher(self.kb)
        self.chain_matcher = SupplyChainMatcher(self.kb)
        self.type_detector = TypeDetector(self.kb)
        self.market_matcher = MarketMatcher(self.kb)
        self.signal_scorer = SignalScorer(self.kb)
        self._profiles: dict[str, WeightProfile] = {}

    def _profile(self, industry: str) -> WeightProfile:
        if industry not in self._profiles:
            self._profiles[industry] = load_weight_profile(
                self.kb,
                industry=industry,
                path=self.weights_path,
                override=self.weight_override,
            )
        return self._profiles[industry]

    # ------------------------------------------------------------- public
    def score_case(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._score_case(parse_case(payload))

    def score(self, payload: dict[str, Any] | list[dict[str, Any]]) -> dict[str, Any]:
        if isinstance(payload, list):
            return self._score_batch({"cases": payload})
        if not isinstance(payload, dict):
            raise InputValidationError("Input must be a JSON object")
        if "cases" in payload:
            return self._score_batch(payload)
        if "candidates" in payload:
            return self._score_batch(payload)
        case = parse_case(payload)
        profile = self._profile(case.industry)
        result = self._score_case(case, profile)
        return self._wrapper(
            request_id=case.request_id,
            results=[result],
            profile=profile,
            warnings=result.get("warnings", []),
        )

    # ------------------------------------------------------------ internal
    def _score_batch(self, payload: dict[str, Any]) -> dict[str, Any]:
        raw_cases: list[dict[str, Any]] = []
        request_id = str(payload.get("request_id") or f"batch-{stable_hash(payload, 8)}")
        if "cases" in payload:
            cases = payload["cases"]
            if not isinstance(cases, list) or not cases:
                raise InputValidationError("cases must be a non-empty array")
            for item in cases:
                if not isinstance(item, dict):
                    raise InputValidationError("Each case must be an object")
                raw_cases.append(item)
        else:
            user_profile = payload.get("user_profile")
            candidates = payload.get("candidates")
            if not isinstance(candidates, list) or not candidates:
                raise InputValidationError("candidates must be a non-empty array")
            if not isinstance(user_profile, dict):
                raise InputValidationError("user_profile is required for a batch")
            for index, candidate in enumerate(candidates, start=1):
                raw_cases.append(
                    {
                        "request_id": f"{request_id}-{index:03d}",
                        "user_profile": user_profile,
                        "candidate": candidate,
                        "industry": payload.get("industry"),
                        "language": payload.get("language"),
                        "as_of": payload.get("as_of"),
                    }
                )

        results: list[dict[str, Any]] = []
        all_warnings: list[str] = []
        profiles: dict[str, WeightProfile] = {}
        for item in raw_cases:
            try:
                case = parse_case(item)
                profile = self._profile(case.industry)
                result = self._score_case(case, profile)
                results.append(result)
                all_warnings.extend(result.get("warnings", []))
                profiles[case.industry] = profile
            except InputValidationError as exc:
                results.append(
                    {
                        "candidate_id": (item.get("candidate") or {}).get("id")
                        if isinstance(item.get("candidate"), dict)
                        else None,
                        "error": {
                            "type": "InputValidationError",
                            "message": str(exc),
                        },
                    }
                )
                all_warnings.append("CASE_INPUT_ERROR")
        primary_profile = next(iter(profiles.values())) if profiles else self._profile(
            str(payload.get("industry") or "industrial_auto_parts")
        )
        return self._wrapper(
            request_id=request_id,
            results=results,
            profile=primary_profile,
            warnings=all_warnings,
        )

    def _score_case(
        self, case: Case, profile: WeightProfile | None = None
    ) -> dict[str, Any]:
        profile = profile or self._profile(case.industry)
        as_of: date = case.as_of_date or date.today()
        catalog = build_catalog(case.candidate, self.kb, as_of)

        product = self.product_matcher.match(case.user, case.candidate)
        chain = self.chain_matcher.match(
            product.user_category,
            case.candidate,
            product.candidate_categories,
            product.direct_similarity,
        )

        type_rows = catalog.by_dimension("customer_type")
        type_quality = max((row.reliability for row in type_rows), default=0.0)
        type_evidence_text = " ".join(
            row.claim for row in type_rows + catalog.by_dimension("manufacturing")
        )[:4000]
        type_detail = self.type_detector.detect(
            case.candidate,
            evidence_text=type_evidence_text,
            type_evidence_quality=type_quality * 100.0,
        )
        type_role = self.kb.type_info(type_detail.primary).get("role", "unknown")
        rel_quality = max(
            [
                *(row.reliability for row in catalog.by_dimension("products")),
                *(row.reliability for row in catalog.by_dimension("customer_type")),
                0.0,
            ]
        )
        relationship = RelationshipClassifier(rel_quality * 100.0).classify(
            case.candidate,
            product,
            chain,
            type_detail,
            type_role=type_role,
        )

        contradictions = find_contradictions(
            case, type_detail, relationship, catalog, case.language or self.language
        )
        confidence = score_confidence(
            case.candidate, catalog, self.kb, as_of, contradictions=contradictions
        )

        target_types, unknown_targets = self.kb.normalize_target_types(
            case.user.target_customer_types
        )
        target_warnings: list[str] = []
        if not target_types:
            defaults = self.kb.industry_profile(case.industry).get(
                "default_target_customer_types", []
            )
            target_types, _ = self.kb.normalize_target_types(defaults)
            target_warnings.append("TARGET_TYPES_DEFAULTED")
        if unknown_targets:
            target_warnings.append("UNKNOWN_TARGET_TYPES")
        type_fit, target_details, type_warnings = target_type_fit(
            self.kb,
            type_detail.primary,
            type_detail.confidence,
            target_types,
            relationship.relationship,
        )
        target_warnings.extend(type_warnings)

        market = self.market_matcher.match(case.user, case.candidate, product.user_category)
        signal = self.signal_scorer.match(
            case.user,
            case.candidate,
            as_of,
            evidence_by_claim={
                row.claim: row.id
                for row in catalog.records
                if row.origin == "signal"
            },
        )
        scale = commercial_scale(case.candidate)

        component_scores = {
            "product_match": product.score,
            "supply_chain_fit": chain.score,
            "customer_type_fit": type_fit,
            "market_fit": market.score,
            "procurement_signal": signal.score,
            "commercial_scale": scale.score,
        }
        language = case.language or self.language
        composite = compute_composite(
            component_scores=component_scores,
            weights=profile.weights,
            confidence=confidence["score"],
            relationship=relationship.relationship,
            customer_type=type_detail.primary,
            market_eligible=market.eligible,
            no_external_evidence=confidence.get("no_external_evidence", False),
            kb=self.kb,
        )

        explanation = ExplanationBuilder(self.kb, language).build(
            case=case,
            product=product,
            chain=chain,
            type_detail=type_detail,
            market=market,
            signal=signal,
            scale=scale,
            relationship=relationship,
            composite=composite,
            confidence=confidence,
            catalog=catalog,
            contradictions=contradictions,
            warnings=[],
            component_scores=component_scores,
        )

        warnings: list[str] = []
        warnings.extend(target_warnings)
        if product.user_category is None:
            warnings.append("UNKNOWN_PRODUCT_CATEGORY")
        if type_detail.primary == "unknown":
            warnings.append("TYPE_UNKNOWN")
        if relationship.relationship == "unknown":
            warnings.append("RELATIONSHIP_UNKNOWN")
        if not market.eligible:
            warnings.append("MARKET_INELIGIBLE")
        if not market.compliance_gaps:
            pass
        else:
            warnings.append("COMPLIANCE_GAP")
        warnings.extend(confidence.get("warnings", []))
        if signal.state == "unknown":
            warnings.append("PROCUREMENT_NOT_SEARCHED")
        if signal.state == "inferred":
            warnings.append("PROCUREMENT_INFERRED_ONLY")
        if contradictions:
            warnings.append("CONTRADICTORY_EVIDENCE")
        if confidence["score"] < 40:
            warnings.append("LOW_CONFIDENCE")
        warnings = unique_texts(warnings)

        evidence_rows = catalog.to_list()
        reason_codes_by_evidence: dict[str, list[str]] = {}
        for reason in explanation["reasons"]:
            for evidence_id in reason["evidence_ids"]:
                reason_codes_by_evidence.setdefault(evidence_id, []).append(reason["code"])
        for row in evidence_rows:
            row["used_in"] = unique_texts(reason_codes_by_evidence.get(row["id"], []))

        result = {
            "candidate_id": case.candidate.id,
            "candidate_name": case.candidate.name,
            "country": case.candidate.country,
            "website": case.candidate.website,
            "scores": {
                **component_scores,
                "match_score": composite["match_score"],
                "purchase_potential": composite["purchase_potential"],
                "data_confidence": confidence["score"],
                "priority": composite["priority"],
            },
            "priority_band": composite["priority_band"],
            "priority_label": composite["priority_label"]
            if language == "zh"
            else composite["priority_label_en"],
            "classification": {
                "relationship": relationship.relationship,
                "relationship_confidence": relationship.confidence,
                "customer_type": type_detail.primary,
                "customer_type_confidence": type_detail.confidence,
                "is_customer": relationship.is_customer,
                "is_competitor": relationship.is_competitor,
                "is_supplier": relationship.is_supplier,
                "competitor_risk": relationship.competitor_risk,
                "target_types": target_types,
                "target_type_fit": type_fit,
                "market_access": market.access,
                "procurement_state": signal.state,
            },
            "components": {
                "product": product.to_dict(),
                "supply_chain": chain.to_dict(),
                "customer_type": {
                    **type_detail.to_dict(),
                    "fit": type_fit,
                    "target_types": target_types,
                    "target_details": target_details,
                },
                "market": market.to_dict(),
                "procurement": signal.to_dict(),
                "commercial_scale": scale.to_dict(),
                "relationship": relationship.to_dict(),
                "data_confidence": confidence,
            },
            "explanation": explanation,
            "evidence": evidence_rows,
            "score_breakdown": {
                "weight_profile": profile.to_dict(),
                "weights": profile.weights,
                "match": {
                    "score": composite["match_score"],
                    "component_contributions": composite["match_component_contributions"],
                },
                "potential": {
                    "score": composite["purchase_potential"],
                    "component_contributions": composite["component_contributions"],
                },
                "priority": {
                    "potential": composite["purchase_potential"],
                    "relationship_factor": composite["relationship_factor"],
                    "confidence_factor": composite["confidence_factor"],
                    "raw_before_caps": composite["raw_priority_before_caps"],
                    "caps_applied": composite["caps_applied"],
                    "final": composite["priority"],
                },
            },
            "warnings": warnings,
        }
        if contradictions:
            result["contradictions"] = contradictions
            result["explanation"]["contradictions"] = contradictions
        return result

    def _wrapper(
        self,
        request_id: str,
        results: list[dict[str, Any]],
        profile: WeightProfile,
        warnings: list[str],
    ) -> dict[str, Any]:
        return {
            "schema_version": SCHEMA_VERSION,
            "request_id": request_id,
            "generated_at": now_iso(),
            "engine": {
                "name": ENGINE_NAME,
                "version": ENGINE_VERSION,
                "mode": "semantic_nlp + rules + constrained_feedback",
                "knowledge_base_version": self.kb.version,
                "knowledge_base_source": self.kb.source,
            },
            "profile": profile.to_dict(),
            "results": results,
            "warnings": unique_texts(warnings),
        }
