import os
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from time import monotonic, sleep
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.search_budget import close_reservation
from app.search_models import (
    STAGES, SearchCandidate, SearchJob, SearchOutbox, SearchStageAttempt, SearchStageRun, SearchUsage,
)
from app.search_state import current_stage, database_now, lock_job
from dispatcher import dispatch_due
from search_provider import FixtureProvider, TemporarySearchError
from search_runner import MAX_ATTEMPTS, SearchRunner
from test_search_jobs import PATH, clients, payload  # noqa: F401 - reuse authenticated test clients


def create_job(client, engine, **values):
    response = client.post(PATH, json=payload(**values))
    assert response.status_code == 202, response.text
    with Session(engine) as db:
        job = db.get(SearchJob, UUID(response.json()["id"]))
        return job.organization_id, job.id


def message(engine, identity):
    with Session(engine) as db:
        job = db.get(SearchJob, identity[1])
        return *identity, current_stage(db, job).id


def due_now(engine, identity):
    with Session(engine) as db, db.begin():
        now = database_now(db) - timedelta(seconds=1)
        db.execute(update(SearchOutbox).where(SearchOutbox.job_id == identity[1]).values(next_dispatch_at=now))
        db.execute(update(SearchStageRun).where(SearchStageRun.job_id == identity[1],
            SearchStageRun.status == "retry_wait").values(next_retry_at=now))


def expire_lease(engine, identity):
    with Session(engine) as db, db.begin():
        stage = current_stage(db, db.get(SearchJob, identity[1]))
        stage.lease_expires_at = database_now(db) - timedelta(seconds=1)


def test_full_flow_duplicate_message_and_terminal_cancellation(clients, setup_database):
    alpha = clients["alpha"]
    identity = create_job(alpha, setup_database)
    runner = SearchRunner(setup_database, FixtureProvider())
    seen_progress = []
    for _ in STAGES:
        expected = message(setup_database, identity)
        runner.run(uuid4(), *expected[1:])  # spoofed tenant is ignored
        runner.run(*expected)
        runner.run(*expected)
        seen_progress.append(alpha.get(f"{PATH}/{identity[1]}").json()["progress"])
    assert seen_progress == [16, 33, 50, 66, 83, 100]
    result = alpha.post(f"{PATH}/{identity[1]}/cancel").json()
    assert (result["status"], result["cancel_requested"]) == ("completed", False)
    assert result["fixture_call_count"] == 1 and result["external_call_count"] == 0
    assert Decimal(result["actual_cost"]) == 0
    with Session(setup_database) as db:
        assert db.scalar(select(func.count()).select_from(SearchStageAttempt)) == 6
        candidate = db.scalars(select(SearchCandidate)).one()
        assert candidate.source_type == "fixture" and candidate.company_id is None
        assert candidate.website_url.endswith(".invalid/")
        assert db.scalars(select(SearchUsage)).one().status == "settled"


def test_outbox_failure_and_published_message_loss(clients, setup_database):
    identity = create_job(clients["alpha"], setup_database)

    def offline(*args):
        raise ConnectionError("broker offline")

    assert dispatch_due(setup_database, offline) == 0
    with Session(setup_database) as db:
        row = db.scalars(select(SearchOutbox)).one()
        assert row.active and row.last_error == "ConnectionError" and row.dispatch_count == 1
    due_now(setup_database, identity)
    broker_messages = []
    publish = lambda *args: broker_messages.append(args)
    assert dispatch_due(setup_database, publish) == 1
    assert dispatch_due(setup_database, publish) == 0
    due_now(setup_database, identity)
    assert dispatch_due(setup_database, publish) == 1
    assert broker_messages[0] == broker_messages[1]
    runner = SearchRunner(setup_database, FixtureProvider())
    for delivery in broker_messages:
        runner.run(*(UUID(value) for value in delivery))
    with Session(setup_database) as db:
        assert db.get(SearchJob, identity[1]).progress == 16
        assert db.scalar(select(func.count()).select_from(SearchStageAttempt)) == 1


def test_recovery_fences_stale_worker_and_retries(clients, setup_database):
    identity = create_job(clients["alpha"], setup_database)
    first = SearchRunner(setup_database, FixtureProvider())
    delivery = message(setup_database, identity)
    stale = first.claim(*delivery)
    assert stale and first.claim(*delivery) is None
    expire_lease(setup_database, identity)
    replacement = SearchRunner(setup_database, FixtureProvider())
    replacement.recover_expired()
    assert replacement.claim(*delivery) is None  # backoff
    due_now(setup_database, identity)
    new = replacement.claim(*delivery)
    assert new and new.number == 2
    first.complete(stale)
    assert clients["alpha"].get(f"{PATH}/{identity[1]}").json()["progress"] == 0
    replacement.complete(new)
    with Session(setup_database) as db:
        attempts = db.scalars(select(SearchStageAttempt).order_by(SearchStageAttempt.number)).all()
        assert [(a.status, a.error_code) for a in attempts] == [("expired", "lease_expired"), ("completed", None)]


@pytest.mark.parametrize(("failure", "expected_attempts"), [
    (TemporarySearchError, MAX_ATTEMPTS), (ValueError, 1),
])
def test_provider_errors_finish_after_bounded_attempts(clients, setup_database, failure, expected_attempts):
    class FailingProvider(FixtureProvider):
        def search(self, request, operation_id):
            raise failure("fixture problem")

    identity = create_job(clients["alpha"], setup_database)
    runner = SearchRunner(setup_database, FailingProvider())
    runner.run(*message(setup_database, identity))
    provider_message = message(setup_database, identity)
    for _ in range(MAX_ATTEMPTS + 1):
        due_now(setup_database, identity)
        runner.run(*provider_message)
    result = clients["alpha"].get(f"{PATH}/{identity[1]}").json()
    assert result["status"] == "failed" and result["progress"] == 16
    assert result["fixture_call_count"] == expected_attempts
    assert result["error_summary"] in ("stage_failed", "temporary_provider_failure")
    with Session(setup_database) as db:
        assert current_stage(db, db.get(SearchJob, identity[1])).attempt_count == expected_attempts


@pytest.mark.parametrize("invoke", [True, False])
def test_running_cancel_releases_reservation_and_preserves_usage(clients, setup_database, invoke):
    class EstimateProvider(FixtureProvider):
        def estimate(self, request):
            return Decimal("0.20")

    alpha = clients["alpha"]
    identity = create_job(alpha, setup_database, budget_limit="0.25")
    runner = SearchRunner(setup_database, EstimateProvider())
    runner.run(*message(setup_database, identity))
    provider_message = message(setup_database, identity)
    work = runner.claim(*provider_message)
    assert work
    path = f"{PATH}/{identity[1]}"
    assert Decimal(alpha.get(path).json()["reserved_cost"]) == Decimal("0.2")
    pending = alpha.post(path + "/cancel").json()
    assert pending["status"] == "running" and pending["cancel_requested"]
    assert not runner.checkpoint(work)
    runner.complete(work, invoked=invoke)
    runner.run(*provider_message)
    result = alpha.get(path).json()
    assert result["status"] == "cancelled" and result["progress"] == 16
    assert Decimal(result["reserved_cost"]) == 0 and result["fixture_call_count"] == int(invoke)


def test_budget_rejects_before_provider_call(clients, setup_database):
    class ExpensiveProvider(FixtureProvider):
        def estimate(self, request):
            return Decimal("1")

        def search(self, request, operation_id):
            pytest.fail("Budget rejected stage must not call provider")

    alpha = clients["alpha"]
    identity = create_job(alpha, setup_database, budget_limit="0.2")
    runner = SearchRunner(setup_database, ExpensiveProvider())
    runner.run(*message(setup_database, identity))
    runner.run(*message(setup_database, identity))
    result = alpha.get(f"{PATH}/{identity[1]}").json()
    assert result["status"] == "failed" and result["error_summary"] == "budget_exceeded"
    assert result["fixture_call_count"] == 0 and Decimal(result["reserved_cost"]) == 0


def test_per_org_running_limit_with_concurrent_claims(clients, setup_database, monkeypatch):
    monkeypatch.setattr("search_runner.RUNNING_LIMIT", 1)
    first = create_job(clients["alpha"], setup_database)
    second = create_job(clients["alpha"], setup_database)
    other = create_job(clients["beta"], setup_database)
    runner = SearchRunner(setup_database, FixtureProvider())
    first_messages = [message(setup_database, identity) for identity in (first, second)]
    with ThreadPoolExecutor(2) as pool:
        work = list(pool.map(lambda args: runner.claim(*args), first_messages))
    assert sum(item is not None for item in work) == 1
    assert runner.claim(*message(setup_database, other)) is not None
    winner = next(item for item in work if item is not None)
    clients["alpha"].post(f"{PATH}/{winner.job_id}/cancel")
    runner.complete(winner)
    denied = next(msg for msg in first_messages if msg[1] != winner.job_id)
    assert runner.claim(*denied) is not None


def test_budget_settlement_idempotently_records_confirmed_external_amount(clients, setup_database):
    identity = create_job(clients["alpha"], setup_database, budget_limit="0.25")
    runner = SearchRunner(setup_database, FixtureProvider())
    work = runner.claim(*message(setup_database, identity))
    assert work
    # A ledger-only test, with no external call. 02B-1 executes only FixtureProvider.
    with Session(setup_database) as db, db.begin():
        job = lock_job(db, *identity)
        job.reserved_cost = Decimal("0.2")
        usage = SearchUsage(
            organization_id=work.organization_id, job_id=work.job_id, stage_id=work.stage_id,
            attempt_number=work.number, operation_key="future_provider", kind="external",
            status="reserved", reserved_amount=Decimal("0.2"), actual_amount=Decimal("0"),
        )
        db.add(usage)
        close_reservation(job, usage, Decimal("0.15"))
        close_reservation(job, usage, Decimal("0.15"))
    result = clients["alpha"].get(f"{PATH}/{identity[1]}").json()
    assert result["external_call_count"] == 1
    assert Decimal(result["actual_cost"]) == Decimal("0.15")
    assert Decimal(result["reserved_cost"]) == 0


def test_real_celery_worker_and_redis(clients, setup_database, monkeypatch):
    broker = os.getenv("TEST_CELERY_BROKER_URL")
    if not broker:
        pytest.skip("Set TEST_CELERY_BROKER_URL to run the real Redis integration test")
    from celery.contrib.testing.worker import start_worker
    from redis import Redis

    redis = Redis.from_url(broker)
    assert redis.ping()
    redis.close()
    monkeypatch.setenv("CELERY_BROKER_URL", broker)
    import worker

    monkeypatch.setattr(worker, "runner", SearchRunner(setup_database, FixtureProvider()))
    queue = f"globallead-test-{uuid4().hex}"
    alpha = clients["alpha"]
    identity = create_job(alpha, setup_database)

    def publish(*values):
        worker.run_search_stage.apply_async(args=values, queue=queue, retry=False)

    with start_worker(worker.app, pool="solo", queues=[queue], perform_ping_check=False, shutdown_timeout=15):
        deadline = monotonic() + 15
        while monotonic() < deadline:
            dispatch_due(setup_database, publish)
            result = alpha.get(f"{PATH}/{identity[1]}").json()
            if result["status"] == "completed":
                assert result["progress"] == 100 and result["fixture_call_count"] == 1
                break
            sleep(0.10)
        else:
            pytest.fail(f"Celery did not complete the task: {result}")
