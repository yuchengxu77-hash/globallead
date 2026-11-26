from uuid import uuid4

from fastapi.testclient import TestClient

from app.trade_import import run_trade_import

from test_company_catalog import WRITE, login

ROOT = "/api/v1/trade"
HEADER = "record_id,hs_code,hs_version,product,origin,destination,direction,trade_date,importer,exporter,quantity,quantity_unit,amount,currency\n"
FIRST = "one,870829,HS2022,Synthetic stamped seat frame,CN,DE,import,2025-01-02,Synthetic Buyer,Synthetic Maker,10,PCS,1500,EUR\n"
SECOND = "two,870829,HS2022,Synthetic stamped seat frame,CN,DE,import,2025-02-03,Synthetic Buyer,Synthetic Maker,15,PCS,2000,EUR\n"


def test_trade_workflow_and_isolation(app_with_accounts, setup_database, monkeypatch):
    from app import trade_official

    def public_sample(base, params):
        assert base == trade_official.COMTRADE
        assert params["cmdCode"] == "8708"
        return {"data": [{"period": "2023", "reporterCode": 36, "partnerCode": 0, "cmdCode": "8708",
                          "classificationCode": "H6", "primaryValue": 1234, "netWgt": 500}]}

    monkeypatch.setattr(trade_official, "load_json", public_sample)
    with TestClient(app_with_accounts, base_url="https://testserver") as alpha, TestClient(
            app_with_accounts, base_url="https://testserver") as beta:
        login(alpha, "alpha")
        login(beta, "beta")
        aggregate = alpha.get(ROOT + "/official?provider=comtrade&hs_code=8708&period=2023&reporter=36&partner=0")
        assert aggregate.status_code == 200, aggregate.text
        assert aggregate.json()["scope"] == "aggregate"
        assert aggregate.json()["items"][0]["amount"] == 1234
        assert "importer" not in aggregate.json()["items"][0]
        filters = {"scope": "synthetic", "hs_code": "8708", "keyword": "seat frame", "country": "DE",
                   "direction": "import", "start": "2025-01-01", "end": "2025-02-28"}
        sub = alpha.post(ROOT + "/subscriptions", json=filters, headers=WRITE)
        assert sub.status_code == 201, sub.text
        body = {"request_id": str(uuid4()), "source_type": "synthetic", "source_label": "SYNTHETIC QA",
                "source_namespace": "synthetic-qa", "usage_authorized": True, "content": HEADER + FIRST}
        response = alpha.post(ROOT + "/imports/preview", json=body, headers=WRITE)
        assert response.status_code == 200, response.text
        response = alpha.post(ROOT + "/imports", json=body, headers=WRITE)
        assert response.status_code == 202, response.text
        assert alpha.post(ROOT + "/imports", json=body, headers=WRITE).json()["id"] == response.json()["id"]
        assert run_trade_import(setup_database)

        body.update(request_id=str(uuid4()), content=HEADER + FIRST + SECOND)
        response = alpha.post(ROOT + "/imports", json=body, headers=WRITE)
        assert response.status_code == 202, response.text
        assert run_trade_import(setup_database)
        assert alpha.get(ROOT + "/imports").json()[0]["summary"] == {"added": 1, "duplicates": 1}
        assert beta.get(ROOT + "/imports").json() == []
        assert not run_trade_import(setup_database)

        filtered = alpha.get(ROOT + "/records", params={**filters, "page": 1})
        assert filtered.status_code == 200, filtered.text
        items = filtered.json()["items"]
        assert len(items) == 2
        assert alpha.get(ROOT + "/records", params={**filters, "page": 2}).json() == {"items": [], "has_more": False}
        assert alpha.get(ROOT + "/records", params={**filters, "page": 0}).status_code == 422
        assert alpha.get(ROOT + "/records").json()["items"] == []
        assert beta.get(ROOT + "/records", params=filters).json()["items"] == []
        assert alpha.get(ROOT + "/records", params={**filters, "direction": "export"}).json()["items"] == []
        item_path = ROOT + "/records/" + items[-1]["id"]
        sources = alpha.get(item_path + "/evidence").json()
        assert {source["locator"] for source in sources} == {"one"}
        assert len({source["source"]["sha256"] for source in sources}) == 2
        assert beta.get(item_path + "/evidence").status_code == 404
        response = alpha.get(ROOT + "/relationships", params={**filters, "party": items[0]["importer_key"]})
        assert response.status_code == 200, response.text
        assert response.json()["edges"][0]["records"] == 2
        response = alpha.get(ROOT + "/trends", params=filters)
        assert response.status_code == 200, response.text
        assert response.json()[1]["change"] == {"records": 0, "quantity": {"PCS": 5}, "amount": {"EUR": 500}}
        alerts = alpha.get(ROOT + "/alerts").json()
        assert len(alerts) == 2
        path = ROOT + "/alerts/" + alerts[0]["id"] + "/read"
        assert beta.post(path, headers=WRITE).status_code == 404
        assert alpha.post(path, headers=WRITE).status_code == 204
        assert alpha.get(ROOT + "/alerts").json()[0]["read_at"]
        assert beta.get(ROOT + "/alerts").json() == []
        assert alpha.delete(ROOT + "/subscriptions/" + sub.json()["id"], headers=WRITE).status_code == 204
        assert alpha.get(ROOT + "/alerts").json() == []

        response = alpha.post(item_path + "/score", json={"role": "importer", "product": "seat frame"}, headers=WRITE)
        assert response.status_code == 200, response.text
        assert 0 <= response.json()["scores"]["priority"] <= 100
        assert response.json()["catalog_id"] is None
        assert alpha.post(item_path + "/identity/importer", json={
            "catalog_id": str(uuid4()), "evidence": "Synthetic evidence must never link",
        }, headers=WRITE).status_code == 422


def test_trade_review_gate(app_with_accounts, setup_database):
    with TestClient(app_with_accounts, base_url="https://testserver") as alpha, TestClient(
            app_with_accounts, base_url="https://testserver") as beta:
        login(alpha, "alpha")
        login(beta, "beta")
        body = {"request_id": str(uuid4()), "source_type": "synthetic", "source_label": "SYNTHETIC QA",
                "source_namespace": "synthetic-review", "usage_authorized": True, "require_review": True,
                "content": HEADER + FIRST + FIRST}
        response = alpha.post(ROOT + "/imports", json=body, headers=WRITE)
        assert response.status_code == 202, response.text
        assert response.json()["status"] == "review"
        endpoint = ROOT + "/imports/" + response.json()["id"]
        assert len(alpha.get(endpoint).json()["sample"]) == 2
        assert beta.get(endpoint).status_code == 404
        decision = {"decision": "approve"}
        assert beta.post(endpoint + "/review", json=decision, headers=WRITE).status_code == 404
        assert not run_trade_import(setup_database)
        assert alpha.post(endpoint + "/review", json=decision, headers=WRITE).json()["status"] == "queued"
        assert run_trade_import(setup_database)
        result = alpha.get(endpoint).json()
        assert result["status"] == "completed"
        assert result["summary"]["added"] == result["summary"]["duplicates"] == 1
        assert result["summary"]["reviewer_id"]
        assert alpha.get("/api/v1/catalog/overview").json()["trades"] == {"synthetic": 1}
        assert beta.get("/api/v1/catalog/overview").json()["trades"] == {}


def test_cleaner_trade_contract_and_official_shapes(monkeypatch):
    from app import trade_official
    from app.trade_import import read_rows

    raw = ("trade_id,company_id,company_name,product_raw,supplier,origin_country,destination_country,"
           "departure_port,arrival_port,quantity,amount,currency,bill_no,trade_date,source_record_id\n"
           "tr_1,cmp_1,Synthetic Buyer,Seat frame,Synthetic Maker,China,Germany,Shanghai,Hamburg,10,1500,EUR,"
           "bill_1,2025-01-13,rec_1\n")
    _, (record_id, locator, fields) = next(read_rows(raw, {
        "format": "cleaning_engine", "hs_code": "870829", "hs_version": "HS2022", "direction": "import",
    }))
    assert (record_id, locator, fields["origin"], fields["destination"]) == ("tr_1", "rec_1", "CN", "DE")
    assert fields["details"]["quantity_unit"] is None
    assert fields["details"]["currency"] == "EUR"

    monkeypatch.setenv("CENSUS_API_KEY", "fixture-key")
    monkeypatch.setattr(trade_official, "load_json", lambda base, params: [
        ["E_COMMODITY_SDESC", "ALL_VAL_MO", "E_COMMODITY"], ["Parts", "100", "8708"],
    ])
    _, source, rows, truncated = trade_official.census(trade_official.OfficialQuery(
        provider="census", direction="export", hs_code="8708", period="2023-01", reporter="US", partner="5700"))
    assert "key" not in source and rows[0]["amount"] == 100 and not truncated

    monkeypatch.setattr(trade_official, "load_json", lambda base, params: {
        "size": [1] * 7, "value": {"0": 4413886},
    })
    _, _, rows, truncated = trade_official.eurostat(trade_official.OfficialQuery(
        provider="eurostat", hs_code="8708", period="2023", reporter="DK", partner="US"))
    assert rows[0]["currency"] == "EUR" and rows[0]["amount"] == 4413886 and not truncated
