"""V7.2 contract and permission regressions; all entities here are synthetic."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.acquisition_evaluation import evaluate
from app.catalog_import import run_catalog_import
from app.catalog_quality import identity_quality
from test_company_catalog import ROOT, WRITE, login, payload


def test_identity_tiers_and_independent_evaluation():
    assert identity_quality("Germany", "directory.example", "DE") == "lead"
    assert identity_quality("Synthetic Works", None, "DE") == "candidate"
    assert identity_quality("Synthetic Works", "works.example", "DE") == "confirmed"
    assert identity_quality("Synthetic Branch", "works.example", "DE", {"is_branch": "true"}) == "candidate"
    assert evaluate([], [])["verified_buyer_recall"] is None
    records = [{"entity_key": f"isolated-{i}.example", "label": label, "reviewer": "fixture-reviewer",
                "source_locator": "synthetic:test", "purchase_evidence_locator": "synthetic:purchase"}
               for i, label in enumerate(("verified_buyer", "potential", "competitor", "unrelated"))]
    predictions = [{"entity_key": row["entity_key"], "classification": row["label"]} for row in records]
    assert evaluate(records, predictions)["verified_buyer_recall"] == 1
    with pytest.raises(ValueError, match="development"):
        evaluate(records, predictions, [records[0]["entity_key"]])
    records[0].pop("purchase_evidence_locator")
    with pytest.raises(ValueError, match="purchase_evidence"):
        evaluate(records, predictions)


def test_database_only_quality_products_and_list_permissions(app_with_accounts, setup_database, monkeypatch):
    monkeypatch.setattr("app.autonomous_routes.configuration", lambda: {"search_enabled": False})
    monkeypatch.delenv("DEEPSEEK_CONFIG_OWNER", raising=False)
    with TestClient(app_with_accounts, base_url="https://testserver") as client, TestClient(
            app_with_accounts, base_url="https://testserver") as other:
        login(client, "alpha")
        login(other, "beta")
        body = payload("LegalName,Host,Market,Sector,Description,company_id,identity_status\n"
                       "Synthetic Integrator,integrator.example,DE,Systems,Equipment,c1,confirmed\n"
                       "Synthetic Candidate,,DE,Systems,Equipment,c2,candidate\n"
                       "Germany,directory.example,DE,Other,Generic,c3,lead\n")
        body.update(source_namespace="v72-fixture")
        assert client.post(ROOT + "/imports", json=body, headers=WRITE).status_code == 422
        body["permission"] = {"reference": "synthetic fixture permission", "source_locator": "synthetic:test",
                              "expires_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
                              "ai_allowed": False}
        batch = client.post(ROOT + "/imports", json=body, headers=WRITE)
        assert batch.status_code == 202, batch.text
        assert run_catalog_import(setup_database)
        assert client.post(ROOT + "/imports/" + batch.json()["id"] + "/review",
                           json={"decision": "approve"}, headers=WRITE).status_code == 200
        assert client.get(ROOT + "/companies").json()["total"] == 2
        assert client.get(ROOT + "/companies?identity_status=lead").json()["total"] == 1
        company = client.get(ROOT + "/companies?identity_status=confirmed").json()["items"][0]
        product_body = {"request_id": str(uuid4()), "source_type": "authorized_dataset", "usage_authorized": True,
                        "source_label": "Synthetic isolated product occurrences", "source_namespace": "v72-fixture",
                        "kind": "products", "mapping": {},
                        "content": "company_id,product_id,product_name,evidence_count\nc1,p1,Ring Blower,1\n"}
        product_batch = client.post(ROOT + "/imports", json=product_body, headers=WRITE).json()
        assert run_catalog_import(setup_database)
        assert client.post(ROOT + "/imports/" + product_batch["id"] + "/review",
                           json={"decision": "approve"}, headers=WRITE).status_code == 200
        assert client.get(ROOT + "/companies?q=Ring+Blower").json()["total"] == 1
        matches = client.post(ROOT + "/match", json={"product": "Ring Blower"}, headers=WRITE)
        assert matches.status_code == 200, matches.text
        assert matches.json()[0]["evidence_layers"]["company_products"] == ["Ring Blower"]
        assert matches.json()[0]["recommended"] is False
        assert other.post(ROOT + "/analyze-list", json={"ids": [company["id"]]}, headers=WRITE).status_code == 404
        analysis = client.post(ROOT + "/analyze-list", json={"ids": [company["id"]]}, headers=WRITE)
        assert analysis.status_code == 200, analysis.text
        assert analysis.json()["items"][0]["reason"] == "dataset_ai_permission_required"
        seed_request = {"request_id": str(uuid4()), "product": "Ring Blower"}
        seed_path = ROOT + "/companies/" + company["id"] + "/research-seed"
        assert other.post(seed_path, json=seed_request, headers=WRITE).status_code == 404
        seed = client.post(seed_path, json=seed_request, headers=WRITE)
        assert seed.status_code == 201, seed.text
        assert seed.json()["search_calls"] == 0
        assert client.post(seed_path, json=seed_request, headers=WRITE).json() == seed.json()
        from sqlalchemy.orm import Session
        from app.fetch_models import FetchAuthorization
        from app.fetch_state import eligible_candidate
        from uuid import UUID
        monkeypatch.setenv("FETCH_APPROVED_PUBLIC_ENABLED", "true")
        with Session(setup_database) as db:
            from app.search_models import SearchCandidate
            seeded = db.get(SearchCandidate, UUID(seed.json()["candidate_id"]))
            assert seeded.source_type == "catalog_seed" and seeded.review_status == "pending"
            approval = FetchAuthorization(organization_id=seeded.organization_id, candidate_id=seeded.id,
                                          origin="https://integrator.example", paths=["/"])
            assert eligible_candidate(db, approval) is None  # No website permission.
            from app.autonomous_models import WebsitePermission
            from app.models import User
            from sqlalchemy import select
            owner = db.scalar(select(User).where(User.email == "alpha@example.com"))
            scope = WebsitePermission(organization_id=seeded.organization_id, reviewed_by=owner.id,
                                      domain="integrator.example", status="approved", terms={
                                          "expires_at": body["permission"]["expires_at"], "allowed_paths": ["/"]})
            db.add(scope)
            db.flush()
            assert eligible_candidate(db, approval).id == seeded.id
            approval.paths = ["/not-approved"]
            assert eligible_candidate(db, approval) is None
        request = {"request_id": str(uuid4()), "product": "Ring Blower", "markets": ["DE"],
                   "buyer_types": ["system integrator"]}
        task = client.post("/api/v1/acquisition/tasks", json=request, headers=WRITE)
        assert task.status_code == 202, task.text
        assert task.json()["status"] == "needs_review"
        assert len(task.json()["queries"]) == 1
        assert task.json()["queries"][0]["search_cost_cny"] == "0"
        assert client.post("/api/v1/acquisition/tasks", json={**request, "request_id": str(uuid4()), "mode": "online"},
                           headers=WRITE).status_code == 409
        candidate = client.get(ROOT + "/companies?identity_status=candidate").json()["items"][0]
        crm = {"request_id": str(uuid4()), "confirmation": True}
        assert client.post(ROOT + "/companies/" + candidate["id"] + "/crm", json=crm, headers=WRITE).status_code == 409
        promoted = client.post(ROOT + "/companies/" + candidate["id"] + "/quality-review", headers=WRITE,
                              json={"registration_id": "SYNTHETIC-ONLY-123", "evidence": "Synthetic registry review evidence"})
        assert promoted.status_code == 200, promoted.text
        assert promoted.json()["identity_status"] == "confirmed"

        # Explicit permission + reviewed evidence enables cached list-driven AI without any search.
        from sqlalchemy.orm import Session
        from app.catalog_models import CatalogImport
        from app.deepseek import Completion
        from test_company_catalog import reviewed_fixture_research
        _, research_id, evidence_id = reviewed_fixture_research(setup_database)
        linked = client.post(ROOT + "/companies/" + company["id"] + "/research", headers=WRITE,
                             json={"candidate_id": research_id, "evidence_id": evidence_id,
                                   "rationale": "Synthetic manually reviewed entity association"})
        assert linked.status_code == 200, linked.text
        with Session(setup_database) as db, db.begin():
            source = db.get(CatalogImport, UUID(batch.json()["id"]))
            source.source = {**source.source, "permission": {**source.source["permission"], "ai_allowed": True}}
        calls = []
        monkeypatch.setattr("app.analysis_routes.credential_owner", lambda: None)
        monkeypatch.setattr("app.analysis_routes.complete_json", lambda *_args, **_kw:
                            calls.append(1) or Completion('{"indices":[0]}', {}))
        for cached in (False, True):
            response = client.post(ROOT + "/analyze-list", json={"ids": [company["id"]]}, headers=WRITE)
            assert response.status_code == 200, response.text
            assert response.json()["items"][0]["status"] == "completed", response.text
            assert response.json()["items"][0]["cached"] is cached
        assert calls == [1]
        with Session(setup_database) as db, db.begin():
            source = db.get(CatalogImport, UUID(batch.json()["id"]))
            source.source = {**source.source, "permission": {**source.source["permission"],
                "expires_at": (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()}}
        assert client.get(ROOT + "/companies").json()["total"] == 0
        assert client.post(ROOT + "/analyze-list", json={"ids": [company["id"]]}, headers=WRITE).status_code == 404
