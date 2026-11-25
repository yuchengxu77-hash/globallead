import json
from pathlib import Path

from app import outreach_routes
from app.automotive_knowledge import product_reference, stable_prefix
from app.template_routes import PreviewInput, extract_preview, registry
from test_search_jobs import clients  # noqa: F401


def test_template_selection_from_supplied_html():
    root = Path(__file__).resolve().parents[3]
    sample = root / "scrapling-templates" / "samples" / "html" / "automotive_oem_de.classic.html"
    result = extract_preview(PreviewInput(html=sample.read_text(encoding="utf-8")))
    assert len(registry()) == 10
    assert result["template"]["id"] == "automotive_oem_v1"
    assert result["evidence"]["company.legal_name"]["status"] in {"found", "conflict"}
    assert result["source"]["allow_fetching"] is False


def test_product_reference_and_manifest():
    data = product_reference("Zylinderblock")
    assert data["version"] == "1.0.0"
    assert data["items"][0]["id"] == "P-001"
    assert set(data["items"][0]["search_terms"]) == {"en", "zh", "de", "fr", "es", "ja"}
    assert data["items"][0]["hs_candidates"]
    assert "STABLE PREFIX" in stable_prefix()


def test_template_revisions_are_tenant_scoped(clients):
    path = "/api/v1/extraction-templates/revisions"
    alpha, beta = clients["alpha"], clients["beta"]
    payload = {"expected_version": 0, "draft_json": json.dumps({
        "template_id": "review-example", "title": "Review example", "kind": "generic_corporate",
        "fields": [{"key": "company.display_name", "label": "Name",
                    "strategies": [{"source": "css", "selector": "main h1"}]}],
    })}
    assert alpha.post(path, json=payload).status_code == 201
    assert alpha.post(path, json=payload).status_code == 409
    assert alpha.post(path, json={**payload, "expected_version": 1}).json()["version"] == 2
    assert beta.get(path).json() == {"items": []}
    assert beta.get(path + "/review-example/1").status_code == 404


def test_saved_deepseek_domains_require_identity_review(clients, monkeypatch):
    monkeypatch.setattr(outreach_routes, "credential_owner", lambda: "")
    monkeypatch.setattr(outreach_routes, "search_sources", lambda *_: {
        "candidates": [{"domain": "business.example.org",
                        "sources": [{"url": "https://business.example.org/catalog", "title": "", "snippet": ""}]}],
        "supplier_reported_results": 1,
    })
    alpha, beta = clients["alpha"], clients["beta"]
    result = alpha.post("/api/v1/deepseek/search", json={"query": "brake parts", "save_job": True})
    assert result.status_code == 200
    endpoint = "/api/v1/search-jobs/" + result.json()["job_id"] + "/candidates"
    candidates = alpha.get(endpoint).json()
    assert candidates[0]["source_type"] == "deepseek_search"
    assert candidates[0]["website_type"] == "unknown"
    assert not candidates[0]["identity_verified"]
    assert beta.get(endpoint).status_code == 404
