from app import open_reference


def test_wikidata_filters_and_deduplicates(monkeypatch):
    def hit(qid, url):
        return {"item": {"value": "http://www.wikidata.org/entity/" + qid},
                "name": {"value": "Parts Group"}, "site": {"value": url}}

    monkeypatch.setattr(open_reference, "load_json", lambda *_: {"results": {"bindings": [
        hit("Q1", "https://www.parts.example.com/catalog"),
        hit("Q1", "https://other.example.com/"),
        hit("Q2", "https://parts.example.com/"),
        hit("Q3", "https://127.0.0.1/"),
    ]}})
    result = open_reference.WikidataProvider().discover()
    assert len(result) == 1
    assert result[0]["source"] == "https://www.wikidata.org/wiki/Q1"
    assert result[0]["website"] == "https://www.parts.example.com/catalog"


def test_gleif_requires_unique_exact_legal_name_and_country(monkeypatch):
    def hit(name, country):
        return {"attributes": {"lei": "529900CAYOWB8YIG7X25",
                               "entity": {"legalName": {"name": name}, "status": "ACTIVE",
                                          "legalAddress": {"country": country, "city": "Demo"}}}}
    records = [hit("Parts Group", "DE"), hit("Parts Group Foundation", "DE"), hit("Parts Group", "AT")]
    monkeypatch.setattr(open_reference, "load_json", lambda *_: {"data": records})
    provider = open_reference.GleifProvider()
    assert provider.verify("Parts Group")["registered_address"] == "Demo"
    records.append(records[0])
    assert provider.verify("Parts Group") is None
