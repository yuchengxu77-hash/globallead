from time import perf_counter
from uuid import uuid4

from fastapi.testclient import TestClient

from app.catalog_import import run_catalog_import
from app.trade_import import run_trade_import

WRITE = {"X-GlobalLead-Request": "1"}
ROOT = "/api/v1/catalog"


def login(client, account):
    result = client.post("/api/v1/auth/login",
                         json={"email": account + "@example.com", "password": "integration-test-password"},
                         headers=WRITE)
    assert result.status_code == 200, result.text


def payload(content, kind="authorized_dataset"):
    return {"request_id": str(uuid4()), "source_label": "QA integration dataset",
            "source_type": kind, "usage_authorized": True, "content": content,
            "mapping": {"name": "LegalName", "domain": "Host", "country": "Market",
                        "industry": "Sector", "notes": "Description"}}


def test_catalog_review_scoring_identity_and_crm(app_with_accounts, setup_database, monkeypatch):
    with TestClient(app_with_accounts, base_url="https://testserver") as alpha, TestClient(
            app_with_accounts, base_url="https://testserver") as beta:
        login(alpha, "alpha")
        login(beta, "beta")
        body = payload("LegalName,Host,Market,Sector,Description\n"
                       "QA Manufacturing,www.qa-one.example,DE,Automotive,Stamped seat frame\n"
                       "QA Manufacturing,qa-two.example,DE,Automotive,Stamped seat frame\n"
                       ",wrong,DE,Automotive,Invalid\n")
        result = alpha.post(ROOT + "/imports/preview", json=body, headers=WRITE)
        assert result.status_code == 200, result.text
        assert result.json()["rows"][0]["fields"]["domain"] == "qa-one.example"
        result = alpha.post(ROOT + "/imports", json=body, headers=WRITE)
        assert result.status_code == 202, result.text
        batch = result.json()["id"]
        target = ROOT + "/imports/" + batch
        assert alpha.post(ROOT + "/imports", json=body, headers=WRITE).json()["id"] == batch
        assert run_catalog_import(setup_database)
        assert not run_catalog_import(setup_database)
        assert beta.get(target).status_code == 404
        assert alpha.get(ROOT + "/companies").json()["total"] == 0
        assert alpha.get(target + "?failed=true").json()["rows"][0]["line"] == 4

        response = alpha.post(target + "/review", json={"decision": "approve"}, headers=WRITE)
        assert response.status_code == 200, response.text
        rows = alpha.get(ROOT + "/companies?q=stamped+frame&country=DE&industry=automotive").json()["items"]
        assert len(rows) == 2
        assert beta.get(ROOT + "/companies").json()["total"] == 0
        first, second = [row["id"] for row in rows]
        favorite_path = ROOT + "/companies/" + second + "/favorite"
        for _ in range(2):
            assert alpha.put(favorite_path, params={"saved": True}, headers=WRITE).json()["favorite"]
        assert beta.put(favorite_path, params={"saved": True}, headers=WRITE).status_code == 404
        alias = {"canonical_id": first, "evidence": "Same legal identity documented by QA source"}
        response = alpha.post(ROOT + "/companies/" + second + "/identity", json=alias, headers=WRITE)
        assert response.status_code == 200, response.text
        assert [row["id"] for row in alpha.get(ROOT + "/companies?favorites=true").json()["items"]] == [first]
        assert alpha.put(ROOT + "/companies/" + first + "/favorite", params={"saved": False}, headers=WRITE).status_code == 200
        assert alpha.get(ROOT + "/companies?favorites=true").json()["total"] == 0
        profile = alpha.get(ROOT + "/companies/" + first).json()
        assert len(profile["identity_records"]) == 2 and profile["sources"][0]["sha256"]
        assert beta.get(ROOT + "/companies/" + first).status_code == 404
        result = alpha.post(ROOT + "/match", json={"product": "seat frame", "country": "DE"}, headers=WRITE)
        assert [(score["id"], score["score"]) for score in result.json()] == [(first, 100)]
        assert "supply_chain_fit" in result.json()[0]["scores"]

        product = alpha.post(ROOT + "/products", headers=WRITE, json={
            "name": "seat frame", "process": "stamping", "hs_candidates": [
                {"code": "870829", "version": "HS2022", "conditions": "Review material and vehicle use",
                 "source": "Local test reference"},
            ],
        })
        assert product.status_code == 201, product.text
        assert beta.get(ROOT + "/products").json()["items"] == []
        product_id = product.json()["id"]
        query = {"product": "seat frame", "product_id": product_id, "ids": [first]}
        assert beta.post(ROOT + "/match", json=query, headers=WRITE).status_code == 404
        trade_root = "/api/v1/trade"
        trade = alpha.post(trade_root + "/imports", headers=WRITE, json={
            "request_id": str(uuid4()), "source_type": "authorized_dataset", "source_label": "Isolated test fixture",
            "source_namespace": "test", "usage_authorized": True,
            "content": "record_id,hs_code,hs_version,product,origin,destination,direction,trade_date,importer,exporter\n"
                       "t1,870829,HS2022,Seat frame,CN,DE,export,2025-01-02,QA Manufacturing,Fixture supplier\n",
        })
        assert trade.status_code == 202, trade.text
        assert run_trade_import(setup_database)
        record = alpha.get(trade_root + "/records").json()["items"][0]
        linked = alpha.post(trade_root + "/records/" + record["id"] + "/identity/importer", headers=WRITE,
                            json={"catalog_id": second, "evidence": "Reviewed trade identity in test fixture"})
        assert linked.status_code == 200, linked.text
        match = alpha.post(ROOT + "/match", json=query, headers=WRITE)
        assert match.status_code == 200, match.text
        assert [row["id"] for row in match.json()[0]["trade_history"]] == [record["id"]]
        assert match.json()[0]["trade_history"][0]["direction"] == "import"
        assert match.json()[0]["purchase_record_ids"] == [record["id"]]

        job, candidate, evidence = reviewed_fixture_research(setup_database)
        linked = alpha.post(ROOT + "/companies/" + first + "/research", headers=WRITE, json={
            "candidate_id": candidate, "evidence_id": evidence, "rationale": "Same name and country in the fixture evidence",
        })
        assert linked.status_code == 200, linked.text
        from app.deepseek import Completion

        monkeypatch.setattr("app.analysis_routes.credential_owner", lambda: None)
        monkeypatch.setattr("app.analysis_routes.complete_json", lambda *_args, **_kw: Completion('{"indices":[0]}', {}))
        analysis = alpha.post(f"/api/v1/search-jobs/{job}/candidates/{candidate}/analysis/deepseek-preview",
                              headers=WRITE, json={})
        assert analysis.status_code == 200, analysis.text
        assert analysis.json()["analysis"]["total_score"] is not None

        crm_path = ROOT + "/companies/" + first + "/crm"
        assert alpha.get("/api/v1/companies").json()["total"] == 0
        template = alpha.post("/api/v1/email-templates", headers=WRITE, json={
            "name": "Catalog test", "category": "first_contact", "subject_template": "About {{ product_name }}",
            "body_template": "Hello {{ company_name }},\n\n{{ sender_company }} makes {{ product_name }}.",
        })
        assert template.status_code == 201, template.text
        outreach = ROOT + "/companies/" + first + "/outreach"
        generated = alpha.post(outreach, headers=WRITE, json={
            "product_id": product_id, "template_id": template.json()["id"],
            "sender_name": "QA Sales", "sender_company": "QA Sender",
        })
        assert generated.status_code == 201, generated.text
        message = generated.json()
        assert "QA Manufacturing" in message["draft"]["body_text"]
        assert alpha.get("/api/v1/companies").json()["total"] == 0
        review_path = outreach + "/" + message["id"] + "/review"
        assert beta.post(review_path, headers=WRITE, json={"decision": "approve"}).status_code == 404
        response = alpha.post(review_path, headers=WRITE, json={"decision": "approve"})
        assert response.status_code == 200, response.text
        transfer = response.json()["result"]
        company = transfer["company_id"]
        draft = alpha.get("/api/v1/outreach-drafts/" + transfer["draft_id"]).json()["draft"]
        assert draft["status"] == "draft" and draft["contact_id"] is None
        assert alpha.post(review_path, headers=WRITE, json={"decision": "approve"}).json()["result"] == transfer
        review = {"request_id": message["id"], "confirmation": True}
        assert alpha.post(crm_path, headers=WRITE, json=review).json()["company_id"] == company
        assert alpha.get("/api/v1/companies/" + company).json()["name"] == "QA Manufacturing"
        assert beta.get("/api/v1/companies/" + company).status_code == 404


def reviewed_fixture_research(engine):
    from datetime import timedelta

    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app.candidate_review_models import CandidateReview
    from app.models import User
    from app.search_models import CompanyEvidence, FetchSnapshot, SearchCandidate, SearchJob
    from app.search_state import database_now

    with Session(engine) as db, db.begin():
        owner = db.scalar(select(User).where(User.email == "alpha@example.com"))
        org, now = owner.organization_id, database_now(db)
        job = SearchJob(organization_id=org, created_by=owner.id, request_id=uuid4(), product_keyword="Seat frame",
                        target_countries=["DE"], target_customer_types=[], status="completed",
                        current_stage="result_processing", progress=100, budget_limit=0)
        db.add(job)
        db.flush()
        url = "https://www.wikidata.org/wiki/Q657"
        candidate = SearchCandidate(organization_id=org, job_id=job.id, website_url=url, normalized_host="www.wikidata.org",
                                    source_type="wikidata", candidate_type="unknown", evaluated_at=now)
        db.add(candidate)
        db.flush()
        db.add(CandidateReview(organization_id=org, job_id=job.id, candidate_id=candidate.id, reviewer_id=owner.id,
                               decision="confirmed", note="Isolated fixture review", fixture=False))
        snapshot = FetchSnapshot(organization_id=org, candidate_id=candidate.id, source_url=url, source_type="wikidata_cc0",
                                 permission_basis="wikidata_cc0_structured_data", fetched_at=now, retain_until=now + timedelta(days=1),
                                 content_sha256="a" * 64, ingest_key="a" * 64, extractor_version="test",
                                 page_details={"status": "success"})
        db.add(snapshot)
        db.flush()
        evidence = CompanyEvidence(organization_id=org, candidate_id=candidate.id, snapshot_id=snapshot.id,
                                   field_name="company_name_observed", excerpt="QA Manufacturing",
                                   source_locator="structured_reference_exact", verification_status="verified")
        db.add(evidence)
        db.flush()
        return str(job.id), str(candidate.id), str(evidence.id)


def test_synthetic_12000_import_stays_out_of_catalog(app_with_accounts, setup_database):
    with TestClient(app_with_accounts, base_url="https://testserver") as client:
        login(client, "alpha")
        names = "\n".join(f"Synthetic {i},synthetic{i}.example,DE,Automotive,Seat frame" for i in range(12000))
        body = payload("LegalName,Host,Market,Sector,Description\n" + names, "synthetic")
        started = perf_counter()
        job = client.post(ROOT + "/imports", json=body, headers=WRITE).json()
        assert run_catalog_import(setup_database)
        elapsed = perf_counter() - started
        target = ROOT + "/imports/" + job["id"]
        assert client.get(target).json()["summary"] == {"valid": 12000, "failed": 0}
        assert client.post(target + "/review", json={"decision": "approve"}, headers=WRITE).status_code == 200
        assert client.get(ROOT + "/companies").json()["total"] == 0
        assert client.get("/api/v1/companies").json()["total"] == 0
        print(f"synthetic import: 12,000 rows in {elapsed:.2f}s")


def test_cleaned_company_contact_and_product_share_reviewed_source_key(app_with_accounts, setup_database):
    with TestClient(app_with_accounts, base_url="https://testserver") as client:
        login(client, "alpha")
        company = payload("company_id,LegalName,Host,Market,Sector,Description\n"
                          "cmp_1,Fixture Buyer,fixture.example,DE,Automotive,Seat frame\n")
        company.update(source_namespace="isolated-fixture")
        inputs = {
            "companies": company,
            "contacts": {"content": "company_id,contact_id,name,title,email,phone,source_record_id\n"
                                    "cmp_1,c_1,Fixture Liaison,Buyer,buyer@example.test,,src_1\n"
                                    "cmp_1,,,,,,src_2\n"},
            "products": {"content": "company_id,product_id,product_name,evidence_count\n"
                                    "cmp_1,p_1,Fixture seat frame,1\n"},
        }
        for kind, body in inputs.items():
            if kind != "companies":
                body.update(kind=kind, source_namespace="isolated-fixture", request_id=str(uuid4()),
                            source_label="Isolated fixture " + kind, source_type="authorized_dataset",
                            usage_authorized=True, mapping={})
            preview = client.post(ROOT + "/imports/preview", json=body, headers=WRITE)
            assert preview.status_code == 200, preview.text
            assert "fields" in preview.json()["rows"][0]
            job = client.post(ROOT + "/imports", json=body, headers=WRITE)
            assert job.status_code == 202, job.text
            assert run_catalog_import(setup_database)
            if kind == "contacts":
                detail = ROOT + "/imports/" + job.json()["id"]
                assert client.get(detail).json()["rows"][0]["fields"]["name"] == "Fixture Liaison"
                failed = client.get(detail + "?failed=true").json()["rows"]
                assert [(row["line"], row["error"]) for row in failed] == [(3, "invalid_cleaning_engine_source_row")]
            review = "/imports/" + job.json()["id"] + "/review"
            assert client.post(ROOT + review, json={"decision": "approve"}, headers=WRITE).status_code == 200
        item = client.get(ROOT + "/companies").json()["items"][0]
        related = client.get(ROOT + "/companies/" + item["id"]).json()["related_records"]
        assert {row["external_id"] for row in related} == {"c_1", "p_1"}
        assert all(row["source"]["sha256"] and row["line"] == 2 for row in related)
