from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy.orm import Session

from app.mail_models import EmailSendJob
from app.mail_provider import GmailEmailProvider, MicrosoftGraphEmailProvider, Submission
from app.mail_workflow import recover_and_dispatch, run_mock_send
from app.search_state import database_now
from test_sales_workflow import API, company, contact, draft_input, template
from test_search_jobs import clients  # noqa: F401

QUEUE = API + "/email-send-jobs"


@pytest.fixture
def prepared(clients):
    alpha = clients["alpha"]
    company_id = company(alpha)
    recipient = contact(alpha, company_id)
    path = API + "/contacts/" + recipient["id"]
    assert alpha.post(path + "/preference", json={
        "version": 1, "channel": "email", "status": "allowed", "reason": "QA", "basis": "QA permission",
    }).status_code == 200
    assert alpha.post(path + "/verification", json={
        "version": 2, "status": "verified", "reference": "QA verification",
    }).status_code == 200
    account = alpha.post(API + "/email-accounts/mock", json={"address": "qa@mock.invalid", "display_name": "QA mock"})
    assert account.status_code == 201, account.text
    data = draft_input(company_id, template(alpha)["id"], recipient["id"])
    draft = alpha.post(API + "/outreach-drafts/generate", json=data).json()
    draft_path = API + "/outreach-drafts/" + draft["id"]
    assert alpha.post(draft_path + "/submit-review", json={"version": 1}).status_code == 200
    approved = alpha.post(draft_path + "/approve", json={"version": 2})
    assert approved.status_code == 200
    assert "approved_recipient_digest" not in approved.json()
    return alpha, path, draft_path, {
        "account_id": account.json()["id"], "draft_id": draft["id"], "draft_version": 3, "operation_id": str(uuid4()),
    }


def create(alpha, plan):
    response = alpha.post(QUEUE, json=plan)
    assert response.status_code == 200, response.text
    return response.json()


def dispatch(engine):
    recover_and_dispatch(engine, lambda org, job: run_mock_send(engine, UUID(org), UUID(job)))


def test_providers_build_offline_and_cannot_send():
    message = Submission(uuid4(), "sender@mock.invalid", "recipient@example.com", "QA", "Plain text")
    assert GmailEmailProvider.build_request(message)["raw"]
    assert MicrosoftGraphEmailProvider.build_request(message)["message"]["body"]["contentType"] == "Text"
    for provider in (GmailEmailProvider(), MicrosoftGraphEmailProvider()):
        assert provider.submit(message).error == "live_provider_disabled"


def test_repeat_dispatch_and_mock_events(prepared, clients, setup_database, monkeypatch):
    alpha, _, _, plan = prepared
    assert alpha.post(QUEUE + "/preview", json=plan).json()["eligible"]
    with ThreadPoolExecutor(max_workers=2) as executor:
        first, second = list(executor.map(lambda _: create(alpha, plan), range(2)))
    assert first["id"] == second["id"]
    assert alpha.post(QUEUE, json={**plan, "operation_id": str(uuid4())}).status_code == 409
    job = QUEUE + "/" + first["id"]
    assert clients["beta"].get(job).status_code == 404
    dispatch(setup_database)
    dispatch(setup_database)
    result = alpha.get(job).json()
    assert result["status"] == "provider_accepted" and result["attempt_count"] == 1
    assert result["delivery_status"] == "not_confirmed"
    assert alpha.post(job + "/mock-events", json={"kind": "replied", "message_id": result["message_id"]}).status_code == 404
    monkeypatch.setattr("app.mail_routes.TEST_EVENTS", True)
    data = {"message_id": result["message_id"], "kind": "bounced"}
    assert alpha.post(job + "/mock-events", json={**data, "message_id": "wrong"}).status_code == 409
    assert alpha.post(job + "/mock-events", json=data).json()["event_applied"]
    assert not alpha.post(job + "/mock-events", json=data).json()["event_applied"]
    assert alpha.post(job + "/mock-events", json={**data, "kind": "delivered"}).json()["delivery_status"] == "bounced"
    reply = alpha.post(job + "/mock-events", json={**data, "kind": "replied"}).json()
    assert reply["reply_status"] == "replied"
    assert alpha.get(API + "/follow-up-tasks/" + reply["followup_task_id"]).json()["status"] == "cancelled"
    assert all(item["source_type"] in ("mock", "system") for item in alpha.get(job + "/events").json()["items"])
    assert alpha.get(API + "/email-activity-summary").json()["live_submissions"] == 0


@pytest.mark.parametrize(("cause", "state"), [
    ("optout", "cancelled"), ("edit", "blocked"), ("disconnect", "cancelled"),
    ("timeout", "outcome_unknown"), ("rejected", "submission_failed"), ("server_error", "outcome_unknown"),
])
def test_rechecks_and_terminal_results(prepared, setup_database, monkeypatch, cause, state):
    alpha, contact_path, draft_path, plan = prepared
    if cause in {"timeout", "rejected", "server_error"}:
        monkeypatch.setattr("app.mail_routes.TEST_EVENTS", True)
        plan["scenario"] = cause
    job = QUEUE + "/" + create(alpha, plan)["id"]
    if cause == "optout":
        assert alpha.post(contact_path + "/preference", json={
            "version": 3, "channel": "email", "status": "opted_out", "reason": "QA", "basis": "QA",
        }).status_code == 200
    if cause == "edit":
        assert alpha.patch(draft_path, json={"version": 3, "subject": "Changed", "body_text": "New"}).status_code == 200
    if cause == "disconnect":
        assert alpha.post(API + "/email-accounts/" + plan["account_id"] + "/disconnect").status_code == 200
    dispatch(setup_database)
    old = alpha.get(job).json()
    assert old["status"] == state
    dispatch(setup_database)
    assert alpha.get(job).json()["attempt_count"] == old["attempt_count"]
    if state == "outcome_unknown":
        assert alpha.post(job + "/acknowledge-unknown").json()["status"] == "outcome_unknown"


def test_restart_and_lease_expiry(prepared, setup_database):
    alpha, _, _, plan = prepared
    row = create(alpha, plan)
    path = QUEUE + "/" + row["id"]

    def unavailable(*_):
        raise ConnectionError("mock Redis outage")

    recover_and_dispatch(setup_database, unavailable)
    assert alpha.get(path).json()["status"] == "queued"
    with Session(setup_database) as db, db.begin():
        job = db.get(EmailSendJob, UUID(row["id"]))
        job.dispatch_at = database_now(db) - timedelta(seconds=1)
    dispatch(setup_database)
    assert alpha.get(path).json()["status"] == "provider_accepted"


def test_anonymization_preserves_explicit_text_review(prepared, setup_database):
    alpha, path, _, plan = prepared
    row = create(alpha, plan)
    assert alpha.post(path + "/anonymize", json={"version": 3}).status_code == 200
    dispatch(setup_database)
    result = alpha.get(QUEUE + "/" + row["id"]).json()
    assert result["status"] == "cancelled" and result["privacy_review"]
    review = alpha.get(path + "/privacy-review").json()
    assert review["contact_anonymized"] and review["status"] == "manual_review_required"
    assert review["retained_records"]["drafts"] == 1


def test_rate_limit_retries_only_after_due(prepared, setup_database, monkeypatch):
    alpha, _, _, plan = prepared
    monkeypatch.setattr("app.mail_routes.TEST_EVENTS", True)
    row = create(alpha, {**plan, "scenario": "rate_limited"})
    path = QUEUE + "/" + row["id"]
    dispatch(setup_database)
    assert alpha.get(path).json()["status"] == "scheduled"
    run_mock_send(setup_database, UUID(row["organization_id"]), UUID(row["id"]))
    assert alpha.get(path).json()["attempt_count"] == 1
    with Session(setup_database) as db, db.begin():
        db.get(EmailSendJob, UUID(row["id"])).dispatch_at = database_now(db) - timedelta(seconds=1)
    dispatch(setup_database)
    result = alpha.get(path).json()
    assert result["status"] == "submission_failed" and result["attempt_count"] == 2


def test_orphaned_submitting_result_is_never_retried(prepared, setup_database):
    alpha, _, _, plan = prepared
    row = create(alpha, plan)
    with Session(setup_database) as db, db.begin():
        job = db.get(EmailSendJob, UUID(row["id"]))
        job.status = "submitting"
        job.attempt_count = 1
        job.lease_until = database_now(db) - timedelta(seconds=1)
    dispatch(setup_database)
    result = alpha.get(QUEUE + "/" + row["id"]).json()
    assert result["status"] == "outcome_unknown" and result["attempt_count"] == 1


def test_quota_and_emergency_pause(prepared, setup_database, monkeypatch):
    alpha, _, _, plan = prepared
    with monkeypatch.context() as patch:
        patch.setenv("MOCK_EMAIL_ORG_DAILY_LIMIT", "0")
        assert alpha.post(QUEUE, json=plan).json()["detail"] == "organization_daily_quota"
    job = create(alpha, plan)
    monkeypatch.setenv("MOCK_EMAIL_PAUSED", "true")
    dispatch(setup_database)
    result = alpha.get(QUEUE + "/" + job["id"]).json()
    assert result["status"] == "blocked" and result["error_code"] == "emergency_pause"
