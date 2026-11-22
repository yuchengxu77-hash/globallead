from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import User
from app.search_models import STAGES, SearchCandidate, SearchJob
from query_provider import MultiQueryFixtureProvider, SearchHit, SearchResponse, normalize_url
from query_runner import QuerySearchRunner
from test_search_jobs import PATH, clients, payload  # noqa: F401
from test_search_worker import due_now, expire_lease, message
from website_identity import WebsiteClassifier, parse_domain


@pytest.mark.parametrize(("host", "suffix", "registered"), [
    ("shop.example.co.uk", "co.uk", "example.co.uk"),
    ("www.example.com.au", "com.au", "example.com.au"),
    ("example.de", "de", "example.de"),
    ("xn--bcher-kva.de", "de", "xn--bcher-kva.de"),
    ("store.blogspot.com", "blogspot.com", "store.blogspot.com"),
    ("fixture.invalid", "", None),
])
def test_bundled_domain_parser(host, suffix, registered):
    parsed = parse_domain(host)
    assert (parsed.suffix, parsed.registrable_domain) == (suffix, registered)
    assert "5.4.0-bundled" in parsed.version


def test_normalization_keeps_business_parameters():
    left = normalize_url("HTTPS://BÜCHER.DE.:443/shop?utm_source=test&brand=2&brand=7#page")
    right = normalize_url("https://xn--bcher-kva.de/shop?brand=2&brand=7")
    assert left == right == ("https://xn--bcher-kva.de/shop?brand=2&brand=7", "xn--bcher-kva.de")
    assert normalize_url("https://test.invalid/?utm_source=x", tracking_params=frozenset())[0].endswith("utm_source=x")
    for bad in ("https://a:b@example.de", "https://", "https://example.de:abc", "ftp://example.de"):
        with pytest.raises(ValueError):
            normalize_url(bad)


@pytest.mark.parametrize(("url", "name", "kind", "score"), [
    ("https://www.example.de", "Example", "official_candidate", 60),
    ("https://directory.fixture.invalid/company", "Source Name", "business_directory", 0),
    ("https://marketplace.fixture.invalid/item", None, "marketplace", 0),
    ("https://social.fixture.invalid/brand", None, "social_platform", 0),
    ("https://news.fixture.invalid/article", None, "news_media", 0),
    ("https://government.fixture.invalid", None, "government", 0),
    ("https://wikipedia.org", None, "other", 0),
    ("https://automotive-industrial.de", None, "unknown", 0),
    ("https://linkedin.com.example.de", None, "unknown", 0),
])
def test_classification_does_not_verify_identity(url, name, kind, score):
    classified, _, assessment = WebsiteClassifier().classify(url, name)
    assert classified == kind and assessment["confidence_score"] == score
    assert assessment["review_required"] and not assessment["identity_verified"]


def start_job(client, engine):
    job_id = UUID(client.post(PATH, json=payload()).json()["id"])
    with Session(engine) as db:
        return db.get(SearchJob, job_id).organization_id, job_id


def test_source_trace_shared_sites_and_permission(clients, app_with_accounts, setup_database):
    class Fixture(MultiQueryFixtureProvider):
        def search_query(self, request):
            return SearchResponse((
                SearchHit("https://shop.shared.invalid/?utm_source=one", "First Brand"),
                SearchHit("https://shop.shared.invalid/second", "Second Brand"),
                SearchHit("https://shop.shared.invalid/", "Second Brand"),
                SearchHit("https://region.shared.invalid/", "Regional Brand"),
                SearchHit("https://distinct.invalid/", "First Brand"),
            ))

    alpha = clients["alpha"]
    identity = start_job(alpha, setup_database)
    runner = QuerySearchRunner(setup_database, Fixture())
    for _ in STAGES:
        delivery = message(setup_database, identity)
        runner.run(*delivery)
        runner.run(*delivery)
    path = f"{PATH}/{identity[1]}/candidates"
    rows = alpha.get(path).json()
    assert len(rows) == 4 and len({row["website_url"] for row in rows}) == 4
    root = next(row for row in rows if row["normalized_host"] == "shop.shared.invalid" and row["website_url"].endswith("/"))
    assert len(root["sources"]) == 4
    assert root["sources"][0]["hits"][0]["original_url"].endswith("utm_source=one")
    assert [hit["rank"] for hit in root["sources"][0]["hits"]] == [1, 3]
    assert {"same_host", "possible_same_company"} <= {edge["kind"] for edge in root["relationships"]}
    assert {"shared_site_conflicting_names", "conflicting_source_names"} <= set(root["assessment"]["conflicting_signals"])
    assert alpha.get(path, params={"website_type": "unknown"}).json()
    detail = path + "/" + root["id"]
    assert clients["beta"].get(detail).status_code == 404
    assert clients["beta"].post(detail + "/review", json={"decision": "confirmed"}).status_code == 404
    with TestClient(app_with_accounts, base_url="https://testserver") as anonymous:
        assert anonymous.get(path).status_code == 401
    assert alpha.post(detail + "/review", json={"decision": "verified"}).status_code == 422
    for decision in ("needs_review", "confirmed"):
        assert alpha.post(detail + "/review", json={"decision": decision}).status_code == 201
    reviewed = alpha.get(detail).json()
    assert reviewed["review"]["fixture"] and reviewed["review"]["reviewer_id"]
    assert reviewed["review"]["reviewed_at"] and len(reviewed["review_history"]) == 2
    assert reviewed["review"]["decision"] == "confirmed" and not reviewed["identity_verified"]
    assert reviewed["assessment"] == root["assessment"]

    with setup_database.begin() as db:
        db.execute(User.__table__.update().where(User.email == "alpha@example.com").values(role="member"))
    assert alpha.post(detail + "/review", json={"decision": "rejected"}).status_code == 403


def add_candidate(db, identity, url, host, name):
    row = SearchCandidate(organization_id=identity[0], job_id=identity[1], website_url=url,
                          normalized_host=host, candidate_type="unknown", source_type="fixture", company_name=name)
    db.add(row)
    db.flush()
    return row.id


def test_offline_grouping_partial_failure_and_stale_lease(clients, setup_database):
    identity = start_job(clients["alpha"], setup_database)
    runner = QuerySearchRunner(setup_database, MultiQueryFixtureProvider())
    for _ in STAGES[:2]:
        runner.run(*message(setup_database, identity))
    with Session(setup_database) as db, db.begin():
        one = add_candidate(db, identity, "https://shop.example.co.uk/", "shop.example.co.uk", "Brand A")
        two = add_candidate(db, identity, "https://www.example.co.uk/", "www.example.co.uk", "Brand B")
        bad = add_candidate(db, identity, "invalid", "bad.invalid", None)
    delivery = message(setup_database, identity)
    stale = runner.claim(*delivery)
    expire_lease(setup_database, identity)
    runner.recover_expired()
    runner._identify(stale)
    with Session(setup_database) as db:
        assert db.get(SearchCandidate, one).evaluated_at is None
    due_now(setup_database, identity)
    restarted = QuerySearchRunner(setup_database, MultiQueryFixtureProvider())
    for _ in STAGES[2:]:
        restarted.run(*message(setup_database, identity))
    api = clients["alpha"]
    path = f"{PATH}/{identity[1]}"
    assert api.get(path).json()["status"] == "partial"
    root = api.get(f"{path}/candidates/{one}").json()
    assert root["relationships"] == [{"candidate_id": str(two), "kind": "same_registrable_domain"}]
    assert api.get(f"{path}/candidates/{bad}").json()["assessment"]["status"] == "failed"


def test_concurrent_url_uniqueness_is_scoped_to_organization(clients, setup_database):
    alpha = start_job(clients["alpha"], setup_database)
    beta = start_job(clients["beta"], setup_database)

    def insert(identity):
        try:
            with Session(setup_database) as db, db.begin():
                add_candidate(db, identity, "https://same.invalid/", "same.invalid", None)
            return True
        except IntegrityError:
            return False

    with ThreadPoolExecutor() as pool:
        assert sorted(pool.map(insert, (alpha, alpha, beta))) == [False, True, True]
    assert len(clients["alpha"].get(f"{PATH}/{alpha[1]}/candidates").json()) == 1
    assert clients["alpha"].get(f"{PATH}/{beta[1]}/candidates").status_code == 404


def test_0003_upgrade_retains_url_and_source_link(setup_database):
    config = Config("alembic.ini")
    command.upgrade(config, "0003")
    with setup_database.begin() as db:
        org = db.scalar(text("INSERT INTO organizations (id,name) VALUES (gen_random_uuid(),'QA') RETURNING id"))
        user = db.scalar(text(
            "INSERT INTO users (id,organization_id,email,password_hash,role) "
            "VALUES (gen_random_uuid(),:org,'upgrade@example.com','placeholder','admin') RETURNING id"
        ), {"org": org})
        job = db.scalar(text("""
            INSERT INTO search_jobs (id,organization_id,created_by,request_id,product_keyword,
            target_countries,target_customer_types,status,current_stage,progress,budget_limit,
            estimated_cost,reserved_cost,actual_cost,external_call_count,fixture_call_count,cancel_requested)
            VALUES (gen_random_uuid(),:org,:user,gen_random_uuid(),'QA','[]','[]','completed',
            'result_processing',100,0,0,0,0,0,1,false) RETURNING id
        """), {"org": org, "user": user})
        scope = {"org": org, "job": job}
        candidate = db.scalar(text("""
            INSERT INTO search_candidates (id,organization_id,job_id,website_url,normalized_host,
            candidate_type,source_type,review_status)
            VALUES (gen_random_uuid(),:org,:job,'https://legacy.invalid/','legacy.invalid','unknown',
            'fixture','pending') RETURNING id
        """), scope)
        query = db.scalar(text("""
            INSERT INTO search_queries (id,organization_id,search_job_id,query_text,normalized_query,
            target_country,language,customer_type,generation_method,generation_version,
            sequence,provider,status,attempt_count,result_count,estimated_cost,actual_cost)
            VALUES (gen_random_uuid(),:org,:job,'legacy','legacy','Germany','en','Distributor',
            'rules','rules-1',1,'fixture','completed',1,1,0,0) RETURNING id
        """), scope)
        db.execute(text("""
            INSERT INTO search_query_candidates (organization_id,job_id,query_id,candidate_id,rank,normalized_url)
            VALUES (:org,:job,:query,:candidate,4,'https://legacy.invalid/record')
        """), {**scope, "query": query, "candidate": candidate})
    command.upgrade(config, "head")
    command.check(config)
    with setup_database.connect() as db:
        row = db.execute(text("SELECT * FROM search_candidates WHERE id=:id"), {"id": candidate}).mappings().one()
        assert row["website_url"] == "https://legacy.invalid/"
        assert row["identity_assessment"]["url_version"] == "legacy-0003"
        link = db.execute(text("SELECT * FROM search_query_candidates WHERE query_id=:id"),
                          {"id": query}).mappings().one()
        assert (link["candidate_id"], link["rank"], link["normalized_url"], link["source_hits"]) == (
            candidate, 4, "https://legacy.invalid/record", None,
        )
        assert db.scalar(text("SELECT id FROM search_jobs WHERE id=:id"), {"id": job}) == job


def test_cancel_prevents_identification(clients, setup_database):
    identity = start_job(clients["alpha"], setup_database)
    runner = QuerySearchRunner(setup_database, MultiQueryFixtureProvider())
    for _ in STAGES[:2]:
        runner.run(*message(setup_database, identity))
    delivery = message(setup_database, identity)
    work = runner.claim(*delivery)
    assert clients["alpha"].post(f"{PATH}/{identity[1]}/cancel").status_code == 200
    runner._identify(work)
    runner.complete(work)
    rows = clients["alpha"].get(f"{PATH}/{identity[1]}/candidates").json()
    assert rows and all(row["evaluated_at"] is None for row in rows)
    assert clients["alpha"].get(f"{PATH}/{identity[1]}").json()["status"] == "cancelled"
