from functools import lru_cache

from sqlalchemy import select

from .search_models import AssessmentEvidence, LeadAssessment

SCORING_VERSION = "globallead-scoring-1.0.0:v43"


EVIDENCE_FIELDS = {
    "company_name_observed": "company_name",
    "location_statement_observed": "country",
    "business_description_observed": "description",
    "business_activity_observed": "industry",
    "product_category_observed": "products",
    "service_category_observed": "offerings",
    "procurement_statement_observed": "procurement_signal",
}


@lru_cache(maxsize=1)
def scorer():
    from globallead.engine import ScoringEngine

    return ScoringEngine()


def industry_score(request):
    items = request.bundle.items
    engine = scorer()
    country_codes = {
        country for item in items if item.field == "location_statement_observed"
        and item.locator == "structured_reference_exact"
        and (country := engine.kb.normalize_country(item.excerpt))
    }

    def values(*fields):
        return list(dict.fromkeys(item.excerpt for item in items if item.field in fields))

    company = {
        "id": str(request.bundle.candidate_id),
        "name": next(iter(values("company_name_observed")), ""),
        "country": next(iter(country_codes)) if len(country_codes) == 1 else None,
        "description": " ".join(values("business_description_observed", "business_activity_observed")),
        "main_products": values("product_category_observed", "service_category_observed"),
        "evidence": [
            {"id": str(item.evidence_id), "field": EVIDENCE_FIELDS[item.field], "claim": item.excerpt,
             "snippet": item.excerpt, "source_url": item.source_url,
             "source_type": "company_website" if item.locator != "structured_reference_exact" else "open_data",
             "verified": item.verification_status == "verified", "retrieved_at": item.fetched_at.isoformat()}
            for item in items
        ],
    }
    result = engine.score_case({
        "industry": "industrial_auto_parts",
        "user_profile": {"product": {"name": request.product},
                         "target_countries": request.markets, "target_customer_types": request.target_types},
        "candidate": company,
    })
    scores = result["scores"]
    classification = result["classification"]
    return {
        "scores": {key: scores[key] for key in (
            "product_match", "supply_chain_fit", "customer_type_fit", "data_confidence", "priority"
        )},
        "priority_band": result["priority_band"],
        "company_type": classification["customer_type"],
        "relationship": classification["relationship"],
        "verified_procurement_evidence_ids": [
            str(item.evidence_id) for item in items if item.field == "procurement_statement_observed"
            and item.verification_status == "verified"
        ],
        "reasons": result["explanation"]["reasons"],
        "unknowns": result["explanation"]["unknowns"],
        "evidence": [{"id": str(item.evidence_id), "source_url": item.source_url, "excerpt": item.excerpt}
                     for item in items],
    }


def industry_assessment(db, request, *, save=False):
    bundle = request.bundle
    digest = request.digest(SCORING_VERSION)
    existing = db.scalar(select(LeadAssessment).where(
        LeadAssessment.organization_id == bundle.organization_id,
        LeadAssessment.candidate_id == bundle.candidate_id,
        LeadAssessment.provider == "industry", LeadAssessment.input_hash == digest,
        LeadAssessment.invalidated_at.is_(None),
    ))
    if existing is not None:
        return existing.inference
    report = industry_score(request)
    if save:
        row = LeadAssessment(
            organization_id=bundle.organization_id, candidate_id=bundle.candidate_id, provider="industry",
            model_version=SCORING_VERSION, rules_version=SCORING_VERSION, input_hash=digest,
            analysis_status="completed", total_score=round(report["scores"]["priority"]), inference=report,
        )
        db.add(row)
        db.flush()
        db.add_all(AssessmentEvidence(
            organization_id=bundle.organization_id, candidate_id=bundle.candidate_id,
            assessment_id=row.id, evidence_id=item.evidence_id,
        ) for item in bundle.items)
    return report
