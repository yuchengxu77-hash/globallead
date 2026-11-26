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


def test_catalog_review_scoring_identity_and_crm(app_with_accounts, setup_database):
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
        alias = {"canonical_id": first, "evidence": "Same legal identity documented by QA source"}
        response = alpha.post(ROOT + "/companies/" + second + "/identity", json=alias, headers=WRITE)
        assert response.status_code == 200, response.text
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
                       "t1,870829,HS2022,Seat frame,CN,DE,import,2025-01-02,QA Manufacturing,Fixture supplier\n",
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

        crm_path = ROOT + "/companies/" + first + "/crm"
        assert alpha.get("/api/v1/companies").json()["total"] == 0
        review = {"request_id": str(uuid4()), "confirmation": True}
        response = alpha.post(crm_path, headers=WRITE, json=review)
        assert response.status_code == 200, response.text
        company = response.json()["company_id"]
        assert alpha.post(crm_path, headers=WRITE, json=review).json()["company_id"] == company
        assert alpha.get("/api/v1/companies/" + company).json()["name"] == "QA Manufacturing"
        assert beta.get("/api/v1/companies/" + company).status_code == 404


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
                                    "cmp_1,c_1,Fixture Liaison,Buyer,buyer@example.test,,src_1\n"},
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
            review = "/imports/" + job.json()["id"] + "/review"
            assert client.post(ROOT + review, json={"decision": "approve"}, headers=WRITE).status_code == 200
        item = client.get(ROOT + "/companies").json()["items"][0]
        related = client.get(ROOT + "/companies/" + item["id"]).json()["related_records"]
        assert {row["external_id"] for row in related} == {"c_1", "p_1"}
        assert all(row["source"]["sha256"] and row["line"] == 2 for row in related)
