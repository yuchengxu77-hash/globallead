from datetime import timedelta
from uuid import UUID

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.search_models import AssessmentEvidence, CompanyEvidence, FetchSnapshot, LeadAssessment, STAGES
from app.search_state import database_now
from app.website_retention import purge_expired_fixture_pages
from fixture_html import PAGES
from query_provider import MultiQueryFixtureProvider
from query_runner import QuerySearchRunner
from test_search_jobs import PATH, clients  # noqa: F401
from test_search_worker import due_now, expire_lease, message
from test_website_identity import start_job


def prepare(clients, engine):
    identity = start_job(clients["alpha"], engine)
    runner = QuerySearchRunner(engine, MultiQueryFixtureProvider())
    for _ in STAGES[:3]:
        runner.run(*message(engine, identity))
    path = f"{PATH}/{identity[1]}/candidates"
    candidates = clients["alpha"].get(path).json()
    candidate = next(row for row in candidates if row["website_type"] == "official_candidate")
    return identity, runner, path + "/" + candidate["id"]


def test_evidence_recovery_trace_scope_and_expiry(clients, setup_database):
    alpha = clients["alpha"]
    identity, runner, path = prepare(clients, setup_database)
    delivery = message(setup_database, identity)
    old = runner.claim(*delivery)
    expire_lease(setup_database, identity)
    runner.recover_expired()
    runner._extract(old)
    with Session(setup_database) as db:
        assert db.scalar(select(func.count()).select_from(FetchSnapshot)) == 0
    due_now(setup_database, identity)
    restarted = QuerySearchRunner(setup_database, MultiQueryFixtureProvider())
    for _ in STAGES[3:]:
        msg = message(setup_database, identity)
        restarted.run(*msg)
        restarted.run(*msg)
    endpoint = path + "/website-evidence"
    data = alpha.get(endpoint).json()
    assert clients["beta"].get(endpoint).status_code == 404
    assert data["status"] in ("success", "partial")
    assert {p["details"]["page_type"] for p in data["pages"]} == {"homepage", "about", "products", "contact"}
    products = next(p for p in data["pages"] if p["details"]["page_type"] == "products")
    from hashlib import sha256
    assert products["content_sha256"] == sha256(PAGES["/products"].encode()).hexdigest()
    observation = next(item for item in products["evidence"] if item["observed_value"] == "Brake components")
    assert observation["verification_status"] == "observed"
    assert observation["source_excerpt"] in PAGES["/products"]
    assert observation["source_locator"] == "visible_product_block_exact"
    assert "html" not in products and all("@" not in item["source_excerpt"] for p in data["pages"] for item in p["evidence"])

    assert alpha.post(path + "/review", json={"decision": "rejected"}).status_code == 201
    assert alpha.get(endpoint).json() == {"status": "withheld", "reason": "review_rejected", "pages": []}
    assert alpha.post(path + "/review", json={"decision": "confirmed"}).status_code == 201
    with Session(setup_database) as db, db.begin():
        snap = db.get(FetchSnapshot, UUID(products["id"]))
        now = database_now(db)
        for item in db.scalars(select(FetchSnapshot)):
            item.retain_until = now - timedelta(seconds=1)
        derived = LeadAssessment(
            organization_id=snap.organization_id, candidate_id=snap.candidate_id,
            model_version="test", rules_version="test", inference={"synthetic": True},
        )
        db.add(derived)
        db.flush()
        derived_id = derived.id
        db.add(AssessmentEvidence(
            organization_id=snap.organization_id, candidate_id=snap.candidate_id, assessment_id=derived_id,
            evidence_id=UUID(observation["id"]),
        ))
    assert alpha.get(endpoint).json()["status"] == "expired_or_removed"
    with Session(setup_database) as db, db.begin():
        assert purge_expired_fixture_pages(db) == 4
    with Session(setup_database) as db:
        assert db.get(LeadAssessment, derived_id).invalidated_at
        assert db.get(CompanyEvidence, UUID(observation["id"])) is None
        assert purge_expired_fixture_pages(db) == 0


def test_cancel_and_failed_page(clients, setup_database, monkeypatch):
    alpha = clients["alpha"]
    identity, runner, path = prepare(clients, setup_database)
    work = runner.claim(*message(setup_database, identity))
    assert alpha.post(f"{PATH}/{identity[1]}/cancel").status_code == 200
    runner._extract(work)
    runner.complete(work)
    assert alpha.get(path + "/website-evidence").json()["pages"] == []

    identity, runner, path = prepare(clients, setup_database)
    monkeypatch.delitem(PAGES, "/about")
    for _ in STAGES[3:]:
        runner.run(*message(setup_database, identity))
    result = alpha.get(path + "/website-evidence").json()
    assert result["status"] == "partial" and result["missing"]["about"] == "not_found"
    assert alpha.get(f"{PATH}/{identity[1]}").json()["status"] == "partial"


def test_snapshot_and_evidence_composite_scope(clients, setup_database):
    identity, runner, path = prepare(clients, setup_database)
    runner.run(*message(setup_database, identity))
    beta_org, _ = start_job(clients["beta"], setup_database)
    with Session(setup_database) as db, pytest.raises(IntegrityError):
        snapshot = db.scalars(select(FetchSnapshot)).first()
        db.add(CompanyEvidence(
            organization_id=beta_org, candidate_id=snapshot.candidate_id, snapshot_id=snapshot.id,
            field_name="test", source_locator="test", excerpt="test",
        ))
        db.flush()
