import os

import pytest

if os.name != "posix":
    pytest.skip("Requires the Linux/POSIX Unix-domain Gateway transport", allow_module_level=True)

from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID, uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.fetch_models import FetchAuthorization, FetchJob, FetchRequestReservation
from app.fetch_state import handoff, lease, recover
from app.models import Organization
from app.search_state import database_now
from fetch_dispatcher import message, settle
from offline_channel_worker import ADDRESS, BundledConnection
from fetch_worker import execute_fixture
from test_search_jobs import clients  # noqa: F401
from test_website_evidence import prepare

BASE = "/api/v1"
AUTH = BASE + "/fetch-authorizations"
JOBS = BASE + "/fetch-jobs"


def approved_task(clients, engine, monkeypatch):
    monkeypatch.setenv("FETCH_APPROVED_TEST_ENABLED", "true")
    client = clients["alpha"]
    _, _, path = prepare(clients, engine)
    with Session(engine) as db:
        now = database_now(db)
    approval = client.post(AUTH, json={
        "candidate_id": path.rsplit("/", 1)[-1], "purpose": "Approved fixture", "basis": "QA",
        "fields": ["company_name_observed", "business_description_observed"],
        "expires_at": (now + timedelta(days=1)).isoformat(),
        "retain_until": (now + timedelta(days=2)).isoformat(),
    })
    assert approval.status_code == 201, approval.text
    auth_path = AUTH + "/" + approval.json()["id"]
    assert clients["beta"].get(auth_path).status_code == 404
    assert client.post(auth_path + "/review", json={"action": "approve", "reason": "Fixture"}).status_code == 200
    specification = {"authorization_id": approval.json()["id"], "operation_id": str(uuid4())}
    job = client.post(JOBS, json=specification)
    assert job.status_code == 202, job.text
    assert client.post(JOBS, json=specification).json()["id"] == job.json()["id"]
    assert client.post(JOBS, json={**specification, "operation_id": str(uuid4())}).status_code == 429
    return UUID(job.json()["id"]), auth_path, BASE + path if not path.startswith(BASE) else path


def test_fetch_handoff_and_unknown_are_different(clients, setup_database, monkeypatch):
    identity, _, _ = approved_task(clients, setup_database, monkeypatch)
    with Session(setup_database) as db, db.begin():
        job = lease(db)
        assert job.id == identity
        job.lease_until = database_now(db) - timedelta(seconds=1)
        recover(db)
        assert job.status == "queued"
        token = lease(db).lease_token
    with Session(setup_database) as db, db.begin():
        job, _ = handoff(db, identity, token)
        job.lease_until = database_now(db) - timedelta(seconds=1)
        recover(db)
        assert job.status == "outcome_unknown"
        assert lease(db) is None


def test_signed_fixture_settlement_and_revocation(clients, setup_database, monkeypatch):
    identity, auth_path, path = approved_task(clients, setup_database, monkeypatch)
    alpha = clients["alpha"]
    with Session(setup_database) as db, db.begin():
        token = lease(db).lease_token
    first, second = b"a" * 32, b"b" * 32
    with Session(setup_database) as db, db.begin():
        envelope = message(*handoff(db, identity, token), first)
    result, html = execute_fixture(envelope, first, second, resolver=lambda _host: [ADDRESS],
                                   connector=lambda *_args, **_kwargs: BundledConnection(),
                                   stopped=lambda: False, result_mode="approved_test")
    with Session(setup_database) as db, db.begin():
        settle(db, identity, token, envelope, result, html, first, second)
    assert alpha.get(f"{JOBS}/{identity}").json()["status"] == "completed"
    page = alpha.get(path + "/website-evidence").json()["pages"][0]
    assert page["source_type"] == "approved_test_html"
    assert page["evidence"]
    assert alpha.get(path + "/analysis").json()["analysis"]["source_mode"] == "approved_test"
    assert alpha.post(auth_path + "/review", json={"action": "revoke", "reason": "end QA"}).status_code == 200
    assert not alpha.get(path + "/website-evidence").json()["pages"]
    assert alpha.get(path + "/analysis").json()["status"] == "invalidated"


def test_revoking_running_job_prevents_settlement(clients, setup_database, monkeypatch):
    identity, auth_path, _ = approved_task(clients, setup_database, monkeypatch)
    with Session(setup_database) as db, db.begin():
        token = lease(db).lease_token
    with Session(setup_database) as db, db.begin():
        assert handoff(db, identity, token)
    assert clients["alpha"].post(auth_path + "/review", json={"action": "revoke", "reason": "stop"}).status_code == 200
    with Session(setup_database) as db:
        row = db.get(FetchJob, identity)
        assert (row.status, row.lease_token, row.snapshot_id) == ("outcome_unknown", None, None)


def test_duplicate_dispatchers_share_the_domain_lease(clients, setup_database, monkeypatch):
    approved_task(clients, setup_database, monkeypatch)
    approved_task(clients, setup_database, monkeypatch)

    def claim(_):
        with Session(setup_database) as db, db.begin():
            row = lease(db)
            return row.id if row else None

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sum(value is not None for value in pool.map(claim, range(2))) == 1


def test_0010_incremental_upgrade_preserves_organization(setup_database):
    config = Config("alembic.ini")
    command.upgrade(config, "0010")
    with Session(setup_database) as db, db.begin():
        row = Organization(name="Data present on migration 0010")
        db.add(row)
        db.flush()
        identity = row.id
    command.upgrade(config, "0011")
    with Session(setup_database) as db:
        assert db.get(Organization, identity).name == "Data present on migration 0010"
        assert db.scalars(select(FetchJob)).all() == []


def test_0012_charges_legacy_handoffs_but_not_queued_jobs(clients, setup_database, monkeypatch):
    config = Config("alembic.ini")
    command.downgrade(config, "0011")
    handed_off, _, _ = approved_task(clients, setup_database, monkeypatch)
    queued, _, _ = approved_task(clients, setup_database, monkeypatch)
    with Session(setup_database) as db, db.begin():
        job = lease(db)
        assert job.id == handed_off
        assert handoff(db, job.id, job.lease_token)
    command.upgrade(config, "0012")
    command.check(config)
    with Session(setup_database) as db:
        rows = db.scalars(select(FetchRequestReservation)).all()
        assert sorted(row.url_digest for row in rows) == ["legacy:1", "legacy:2"]
        assert all(row.job_id == handed_off for row in rows)
        assert db.get(FetchJob, queued).status == "queued"


def test_domain_interval_survives_empty_redis(clients, setup_database, monkeypatch):
    import fetch_authority

    class EmptyRedis:
        def set(self, key, value, *, nx, px):
            assert nx and px == 100
            return True

    identity, _, _ = approved_task(clients, setup_database, monkeypatch)
    with Session(setup_database) as db, db.begin():
        job = db.get(FetchJob, identity)
        started = database_now(db)
        db.add(FetchRequestReservation(
            job_id=job.id, url_digest="0" * 64, organization_id=job.organization_id,
            authorization_id=job.authorization_id, reserved_at=started,
        ))
    with Session(setup_database) as db, db.begin():
        origin = "https://globallead-fixture.invalid"
        monkeypatch.setattr(fetch_authority, "database_now", lambda _db: started + timedelta(milliseconds=40))
        assert fetch_authority.reserve_domain_slot(db, EmptyRedis(), origin, "globallead-fixture.invalid") is None
        clock = started + timedelta(milliseconds=100)
        monkeypatch.setattr(fetch_authority, "database_now", lambda _db: clock)
        assert fetch_authority.reserve_domain_slot(db, EmptyRedis(), origin, "globallead-fixture.invalid") == clock


def test_global_leases_limit_competing_dispatchers_across_origins(clients, setup_database, monkeypatch):
    identity, _, _ = approved_task(clients, setup_database, monkeypatch)
    # Only the lease scheduler is under test. No gateway or socket is invoked.
    with Session(setup_database) as db, db.begin():
        job = db.get(FetchJob, identity)
        authorization = db.get(FetchAuthorization, job.authorization_id)
        grant_fields = {column.key: getattr(authorization, column.key)
                        for column in FetchAuthorization.__table__.columns
                        if column.key not in {"id", "origin"}}
        for index in range(2):
            grant = FetchAuthorization(origin=f"https://lease-{index}.invalid", **grant_fields)
            db.add(grant)
            db.flush()
            db.add(FetchJob(organization_id=job.organization_id, candidate_id=job.candidate_id,
                            authorization_id=grant.id, operation_id=uuid4(), url=grant.origin + "/",
                            status="queued", request_limit=job.request_limit, byte_limit=job.byte_limit))

    def claim(_):
        with Session(setup_database) as db, db.begin():
            row = lease(db)
            return row.id if row is not None else None

    with ThreadPoolExecutor(max_workers=3) as pool:
        claimed = list(pool.map(claim, range(3)))
    assert claimed.count(None) == 1
    assert len(set(claimed) - {None}) == 2
