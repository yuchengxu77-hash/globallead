from decimal import Decimal
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.search_models import STAGES, SearchCandidate
from app.search_query_models import SearchQuery, SearchQueryCandidate
from query_planner import RuleBasedQueryPlanner
from query_provider import MultiQueryFixtureProvider, ProviderFailure, SearchHit, SearchResponse, normalize_url
from query_runner import QuerySearchRunner
from test_search_jobs import PATH, clients, payload  # noqa: F401
from test_search_worker import due_now, expire_lease, message


@pytest.mark.parametrize(("keyword", "variant"), [
    (" Automotive  PARTS ", "auto spare parts"),
    ("Industrial Machinery", "machine tools"),
])
def test_planner(keyword, variant):
    args = (keyword, ("Germany",), ("Distributor",))
    planner = RuleBasedQueryPlanner()
    result = planner.plan(*args, synonyms=(keyword,), language="EN")
    assert result == planner.plan(*args, language="en")
    assert len(result) == len({row.normalized_query for row in result}) == 4
    assert any(row.query_text.startswith(variant) for row in result)
    assert all(row.query_text.endswith("distributors germany") and row.language == "en" for row in result)


@pytest.mark.parametrize("keyword", ["", "#", "part\0s"])
def test_invalid_keywords(keyword):
    with pytest.raises(ValueError):
        RuleBasedQueryPlanner().plan(keyword, ("Germany",), ("Distributor",))


def test_url_normalization():
    assert normalize_url("HTTPS://Example.INVALID:443/a?x=1#test") == (
        "https://example.invalid/a?x=1", "example.invalid",
    )
    for url in ("ftp://example.invalid", "https://user@example.invalid", "https://example.invalid:abc"):
        with pytest.raises(ValueError):
            normalize_url(url)


def test_partial_retry_loss_and_tenant_isolation(clients, app_with_accounts, setup_database):
    class Scenario(MultiQueryFixtureProvider):
        calls = {}

        def search_query(self, request):
            key = request.logical_call_id
            self.calls[key] = self.calls.get(key, 0) + 1
            if request.query_text.startswith("automotive parts") and self.calls[key] == 1:
                raise ProviderFailure("rate_limited", retry_after=2)
            if request.query_text.startswith("auto parts"):
                raise ProviderFailure("timeout")
            if request.query_text.startswith("auto spare parts"):
                return SearchResponse((SearchHit("file://bad.invalid"),))
            return SearchResponse(())

    alpha = clients["alpha"]
    job_id = UUID(alpha.post(PATH, json=payload()).json()["id"])
    path = f"{PATH}/{job_id}"
    assert clients["beta"].get(path + "/queries").status_code == 404
    with TestClient(app_with_accounts, base_url="https://testserver") as anonymous:
        assert anonymous.get(path + "/queries").status_code == 401
    from app.search_models import SearchJob
    with Session(setup_database) as db:
        identity = db.get(SearchJob, job_id).organization_id, job_id
    provider = Scenario()
    runner = QuerySearchRunner(setup_database, provider)
    planning = message(setup_database, identity)
    runner.run(*planning)
    runner.run(*planning)
    assert len(alpha.get(path + "/queries").json()) == 4
    pending = message(setup_database, identity)
    runner.run(*pending)
    assert alpha.get(path + "/queries").json()[0]["status"] == "retry_wait"
    due_now(setup_database, identity)
    work = runner.claim(*pending)
    assert work
    query_id = UUID(alpha.get(path + "/queries").json()[0]["id"])
    call = runner._reserve(work, query_id)
    assert call and call[0].logical_call_id == query_id
    expire_lease(setup_database, identity)
    runner.recover_expired()
    assert runner._record(work, query_id, call[1], None, [], None) is True
    due_now(setup_database, identity)
    for _ in STAGES[1:]:
        runner.run(*message(setup_database, identity))
    assert alpha.get(path).json()["status"] == "partial"
    rows = alpha.get(path + "/queries").json()
    assert [row["status"] for row in rows] == ["completed", "failed", "failed", "completed"]
    assert rows[1]["error_code"] == "timeout" and rows[2]["error_code"] == "invalid_response"
    assert rows[3]["result_count"] == 0
    assert alpha.get(path).json()["fixture_call_count"] == 5


def test_shared_hits_create_links_not_duplicate_candidates(clients, setup_database):
    from app.search_models import SearchJob
    job_id = UUID(clients["alpha"].post(PATH, json=payload()).json()["id"])
    with Session(setup_database) as db:
        identity = db.get(SearchJob, job_id).organization_id, job_id
    runner = QuerySearchRunner(setup_database, MultiQueryFixtureProvider())
    for _ in STAGES:
        delivery = message(setup_database, identity)
        runner.run(*delivery)
        runner.run(*delivery)
    with Session(setup_database) as db:
        assert len(db.scalars(select(SearchQuery)).all()) == 4
        assert len(db.scalars(select(SearchCandidate)).all()) == 2
        assert len(db.scalars(select(SearchQueryCandidate)).all()) == 8
        job = db.get(SearchJob, job_id)
        assert job.status == "completed" and job.fixture_call_count == 4 and job.actual_cost == 0


def test_live_provider_rejected(setup_database):
    class Live(MultiQueryFixtureProvider):
        name = "live"

    with pytest.raises(ValueError, match="disabled"):
        QuerySearchRunner(setup_database, Live())


def test_query_budget_and_database_uniqueness(clients, setup_database):
    from app.search_models import SearchJob

    class Expensive(MultiQueryFixtureProvider):
        def estimate_query(self, request):
            return Decimal("0.01")

        def search_query(self, request):
            pytest.fail("Budget must be checked before invoking the provider")

    alpha = clients["alpha"]
    job_id = UUID(alpha.post(PATH, json=payload()).json()["id"])
    with Session(setup_database) as db:
        identity = db.get(SearchJob, job_id).organization_id, job_id
    runner = QuerySearchRunner(setup_database, Expensive())
    for _ in STAGES:
        runner.run(*message(setup_database, identity))
    assert alpha.get(f"{PATH}/{job_id}").json()["status"] == "failed"
    rows = alpha.get(f"{PATH}/{job_id}/queries").json()
    assert all(q["error_code"] == "budget_exceeded" and q["attempt_count"] == 0 for q in rows)
    with Session(setup_database) as db, pytest.raises(IntegrityError):
        source = db.scalars(select(SearchQuery).order_by(SearchQuery.sequence)).first()
        db.add(SearchQuery(
            organization_id=identity[0], search_job_id=job_id, sequence=1, provider="fixture",
            query_text=source.query_text, normalized_query=source.normalized_query,
            target_country=source.target_country, language=source.language,
            customer_type=source.customer_type, generation_method="rules", generation_version="rules-1",
        ))
        db.flush()
