from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Company, User
from app.search_models import (
    STAGES, AssessmentEvidence, CompanyEvidence, FetchSnapshot, LeadAssessment,
    SearchCandidate, SearchJob, SearchOutbox, SearchStageRun,
)
from app.search_state import database_now

PATH = "/api/v1/search-jobs"
WRITE = {"X-GlobalLead-Request": "1"}


def payload(**values):
    return {
        "request_id": str(uuid4()), "product_keyword": "Automotive Parts",
        "target_countries": ["Germany"], "target_customer_types": ["Distributor"], **values,
    }


def login(client, label):
    response = client.post("/api/v1/auth/login", headers=WRITE, json={
        "email": f"{label}@example.com", "password": "integration-test-password",
    })
    assert response.status_code == 200


@pytest.fixture
def clients(app_with_accounts):
    with ExitStack() as stack:
        result = {}
        for label in ("alpha", "beta"):
            client = stack.enter_context(TestClient(app_with_accounts, base_url="https://testserver", headers=WRITE))
            login(client, label)
            result[label] = client
        yield result


def test_create_idempotency_and_isolation(clients, setup_database):
    alpha, beta = clients["alpha"], clients["beta"]
    data = payload(target_countries=["France", "Germany"])
    created = alpha.post(PATH, json=data)
    assert created.status_code == 202, created.text
    job = created.json()
    assert (job["status"], job["progress"], job["execution_mode"]) == ("queued", 0, "fixture")
    assert alpha.post(PATH, json={**data, "target_countries": ["Germany", "France", "Germany"]}).json()["id"] == job["id"]
    assert alpha.post(PATH, json={**data, "product_keyword": "Different product"}).status_code == 409
    path = f"{PATH}/{job['id']}"
    assert beta.get(path).status_code == 404
    assert beta.post(path + "/cancel").status_code == 404
    assert beta.post(PATH, json=data).json()["id"] != job["id"]
    with Session(setup_database) as db:
        job_id = UUID(job["id"])
        assert db.scalar(select(func.count()).select_from(SearchStageRun).where(SearchStageRun.job_id == job_id)) == 6
        assert db.scalar(select(func.count()).select_from(SearchOutbox).where(SearchOutbox.job_id == job_id)) == 1


def test_auth_header_and_validation(app_with_accounts, clients):
    with TestClient(app_with_accounts, base_url="https://testserver") as anonymous:
        assert anonymous.post(PATH, headers=WRITE, json=payload()).status_code == 401
    alpha = clients["alpha"]
    for data in (
        payload(request_id="bad"), payload(product_keyword=" "), payload(target_countries=[]),
        payload(target_customer_types=["a\0b"]), payload(budget_limit="NaN"),
        payload(budget_limit="0.00001"), payload(organization_id=str(uuid4())),
    ):
        response = alpha.post(PATH, json=data)
        assert response.status_code == 422, response.text
        assert response.json()["detail"] == "输入校验失败"
    client = TestClient(app_with_accounts, base_url="https://testserver", cookies=alpha.cookies)
    with client:
        assert client.post(PATH, json=payload()).status_code == 403


def test_filters_pagination_and_cancel(clients):
    alpha = clients["alpha"]
    first = alpha.post(PATH, json=payload()).json()
    second = alpha.post(PATH, json=payload()).json()
    assert alpha.get(PATH, params={"page_size": 1}).json()["items"][0]["id"] == second["id"]
    assert alpha.get(PATH, params={"page_size": 1, "page": 2}).json()["items"][0]["id"] == first["id"]
    assert alpha.get(PATH, params={"sort": "oldest", "page_size": 1}).json()["items"][0]["id"] == first["id"]
    path = f"{PATH}/{first['id']}"
    assert alpha.get(path).json()["status"] == "queued"
    cancelled = alpha.post(path + "/cancel").json()
    assert cancelled["status"] == "cancelled"
    assert cancelled["completed_at"]
    assert alpha.post(path + "/cancel").json() == cancelled
    assert alpha.get(PATH, params={"status": "cancelled"}).json()["total"] == 1
    assert clients["beta"].get(PATH).json()["total"] == 0


def test_concurrent_create_is_idempotent_and_quota_serialized(app_with_accounts, clients, monkeypatch):
    monkeypatch.setattr("app.search_jobs.OPEN_LIMIT", 1)
    cookie = dict(clients["alpha"].cookies)
    first, second = payload(), payload()

    def submit(data):
        with TestClient(app_with_accounts, base_url="https://testserver", cookies=cookie, headers=WRITE) as client:
            return client.post(PATH, json=data)

    with ThreadPoolExecutor(4) as pool:
        one, two, three, four = list(pool.map(submit, [first, second, first, second]))
    assert sorted(r.status_code for r in (one, two, three, four)) == [202, 202, 429, 429]
    assert len({r.json()["id"] for r in (one, two, three, four) if r.status_code == 202}) == 1


def test_daily_quota_counts_cancelled_jobs(clients, monkeypatch):
    monkeypatch.setattr("app.search_jobs.DAILY_LIMIT", 1)
    alpha = clients["alpha"]
    data = payload()
    job_id = alpha.post(PATH, json=data).json()["id"]
    assert alpha.post(f"{PATH}/{job_id}/cancel").status_code == 200
    assert alpha.post(PATH, json=payload()).status_code == 429
    assert alpha.post(PATH, json=data).json()["id"] == job_id


def test_job_and_stages_roll_back_if_outbox_cannot_be_created(clients, setup_database, monkeypatch):
    def fail(*args):
        raise RuntimeError("failed to create outbox")

    monkeypatch.setattr("app.search_jobs.queue_stage", fail)
    with pytest.raises(RuntimeError, match="failed to create outbox"):
        clients["alpha"].post(PATH, json=payload())
    with Session(setup_database) as db:
        for model in (SearchJob, SearchStageRun, SearchOutbox):
            assert db.scalar(select(func.count()).select_from(model)) == 0


def test_composite_links_state_and_company_delete(clients, setup_database):
    alpha, beta = clients["alpha"], clients["beta"]
    job_id = UUID(alpha.post(PATH, json=payload()).json()["id"])
    company_data = {"name": "QA company", "domain": "example.invalid"}
    alpha_company = UUID(alpha.post("/api/v1/companies", json=company_data).json()["id"])
    beta_company = UUID(beta.post("/api/v1/companies", json=company_data).json()["id"])
    with Session(setup_database) as db:
        job = db.get(SearchJob, job_id)
        org_id = job.organization_id
        beta_user = db.scalar(select(User).where(User.email == "beta@example.com"))
        beta_org = beta_user.organization_id
        beta_user_id = beta_user.id

    fields = {
        "job_id": job_id, "website_url": "https://example.invalid/", "normalized_host": "example.invalid",
        "candidate_type": "unknown", "source_type": "test",
    }
    for candidate in (
        SearchCandidate(organization_id=beta_org, **fields),
        SearchCandidate(organization_id=org_id, company_id=beta_company, **fields),
        SearchCandidate(organization_id=org_id, company_id=alpha_company, **{**fields, "source_type": "fixture"}),
        SearchJob(organization_id=org_id, created_by=beta_user_id, budget_limit=0,
                  **{**payload(), "request_id": uuid4()}),
    ):
        with Session(setup_database) as db, pytest.raises(IntegrityError):
            db.add(candidate)
            db.flush()

    with Session(setup_database) as db, pytest.raises(IntegrityError):
        stage = db.scalar(select(SearchStageRun).where(
            SearchStageRun.job_id == job_id, SearchStageRun.stage_name == STAGES[0],
        ))
        stage.status = "bogus"
        db.flush()

    with Session(setup_database) as db, db.begin():
        candidate = SearchCandidate(organization_id=org_id, company_id=alpha_company, **fields)
        db.add(candidate)
        db.flush()
        candidate_id = candidate.id
    assert alpha.delete(f"/api/v1/companies/{alpha_company}").status_code == 204
    with Session(setup_database) as db:
        assert db.get(Company, alpha_company) is None
        candidate = db.get(SearchCandidate, candidate_id)
        assert candidate.company_id is None
        assert candidate.organization_id == org_id


def test_assessment_can_only_cite_evidence_for_its_own_candidate(clients, setup_database):
    job_id = UUID(clients["alpha"].post(PATH, json=payload()).json()["id"])
    with Session(setup_database) as db, db.begin():
        org = db.get(SearchJob, job_id).organization_id
        candidates = []
        for host in ("one.invalid", "two.invalid"):
            candidate = SearchCandidate(
                organization_id=org, job_id=job_id, website_url=f"https://{host}/",
                normalized_host=host, candidate_type="unknown", source_type="fixture",
            )
            db.add(candidate)
            candidates.append(candidate)
        db.flush()
        one, two = candidates
        now = database_now(db)
        snapshot = FetchSnapshot(
            organization_id=org, candidate_id=one.id, source_type="fixture",
            source_url=one.website_url, permission_basis="QA fixture", fetched_at=now,
            retain_until=now + timedelta(days=1), content_sha256="a" * 64, extractor_version="test",
        )
        db.add(snapshot)
        db.flush()
        evidence = CompanyEvidence(
            organization_id=org, candidate_id=one.id, snapshot_id=snapshot.id,
            field_name="name", source_locator="title", excerpt="test",
        )
        assessment = LeadAssessment(
            organization_id=org, candidate_id=two.id, inference={}, model_version="test", rules_version="test",
        )
        db.add_all([evidence, assessment])
        db.flush()
        evidence_id, assessment_id, other_candidate_id = evidence.id, assessment.id, two.id

    with Session(setup_database) as db, pytest.raises(IntegrityError):
        db.add(AssessmentEvidence(
            organization_id=org, candidate_id=other_candidate_id,
            assessment_id=assessment_id, evidence_id=evidence_id,
        ))
        db.flush()
