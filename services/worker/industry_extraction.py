"""Map source-backed company fields from the versioned template library."""
from functools import lru_cache

from globallead_templates import HtmlDocument, TemplateEngine, TemplateRegistry


FIELDS = {
    "company.legal_name": "company_name_observed",
    "company.display_name": "company_name_observed",
    "company.description": "business_description_observed",
    "company.business.products": "product_category_observed",
    "company.business.parts_categories": "product_category_observed",
    "company.business.services": "service_category_observed",
}


@lru_cache(maxsize=1)
def registry():
    return TemplateRegistry.from_package()


@lru_cache(maxsize=10)
def engine(template_id):
    return TemplateEngine(registry().get(template_id))


def extract_industry(data, source_url, revision=None):
    document = HtmlDocument(data, source_url)
    if revision is not None:
        from globallead_templates.ai.constraints import draft_to_template, validate_draft

        selected = draft_to_template(validate_draft(revision.draft), version=f"0.0.{revision.version}")
        selected_engine = TemplateEngine(selected)
    else:
        selected = registry().select(document)
        selected_engine = engine(selected.template.id) if selected is not None else None
    if selected is None or selected.output.mode != "single":
        return None, (), ()
    metadata = selected.template
    result = selected_engine.run(document)
    observations = []
    review = []
    for key, field in FIELDS.items():
        evidence = result.evidence.get(key)
        if evidence is None or evidence.status == "missing" or evidence.source == "literal":
            continue
        if evidence.status != "found" or evidence.confidence < 0.8 or evidence.adaptive:
            review.append(key)
            continue
        # Only promote scalar values that can be located verbatim in the page.
        if isinstance(evidence.value, str) and evidence.match_start is not None:
            observations.append((field, evidence.value, "template_selector_exact"))
    return f"{metadata.id}@{metadata.version}", observations, review
