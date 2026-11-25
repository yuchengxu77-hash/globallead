"""Authoritative approval and atomic request consumption for the isolated gateway profile."""
from datetime import timedelta
import json
from hashlib import sha256
from os import environ
import logging

from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import engine
from app.fetch_models import FetchAuthorization, FetchJob, FetchRequestReservation
from app.fetch_state import FIXTURE_ORIGIN, approval_valid, eligible_candidate, org_approval, public_collection_enabled
from app.saas import decision, lock_organization
from app.search_state import database_now
from channel import signing_keys
from contract import MAX_MESSAGE_BYTES, Task
from fetch_dispatcher import message
from gateway_rpc import serve
from secure_fetch import FetchError

logger = logging.getLogger(__name__)
DOMAIN_INTERVAL_MS = 100


def reserve_domain_slot(db, redis, origin, hostname):
    """Keep the short admission interval even if Redis loses its keys."""
    lock_id = int.from_bytes(sha256(("fetch-domain:" + hostname).encode()).digest()[:8],
                             "big", signed=True)
    db.execute(select(func.pg_advisory_xact_lock(lock_id)))
    now = database_now(db)
    ledger = FetchRequestReservation
    recent = select(ledger.job_id).join(
        FetchAuthorization, FetchAuthorization.id == ledger.authorization_id,
    ).where(
        FetchAuthorization.origin == origin,
        ledger.reserved_at > now - timedelta(milliseconds=DOMAIN_INTERVAL_MS),
    ).limit(1)
    if db.scalar(recent) is not None:
        return None
    if not redis.set(f"approved-test-fetch:qa:domain:{hostname}", "1",
                     nx=True, px=DOMAIN_INTERVAL_MS):
        return None
    return now


def permit(payload, key, redis):
    request = json.loads(payload)
    if not isinstance(request, dict) or request.get("action") not in ("reserve", "check"):
        return False
    envelope = request["envelope"].encode("ascii")
    task = Task.verify(envelope, key)
    reserving = request["action"] == "reserve"
    with Session(engine) as db, db.begin():
        if reserving:
            # Match the API's organization → approval → job lock order.
            lock_organization(db, task.organization_id)
        approval = org_approval(db, task.organization_id, task.authorization_id)
        row = db.get(FetchJob, task.task_id, with_for_update=True)
        now = database_now(db)
        if not approval_valid(approval, now):
            logger.warning("gateway request denied by approval")
            return False
        public = approval.origin != FIXTURE_ORIGIN
        enabled = public_collection_enabled() if public else environ.get("FETCH_GATEWAY_APPROVED_TEST") == "true"
        if not enabled:
            return False
        if (row is None or row.organization_id != task.organization_id
                or row.authorization_id != approval.id or row.candidate_id != approval.candidate_id
                or row.status != "running" or not row.lease_until or row.lease_until <= now
                or envelope != message(row, approval, key)):
            logger.warning("gateway request denied by task binding")
            return False
        if eligible_candidate(db, approval) is None or decision(db, task.organization_id, "search"):
            logger.warning("gateway request denied by candidate or SaaS entitlement")
            return False
        url = request["url"]
        if url not in {approval.origin + path for path in [*approval.paths, "/robots.txt"]}:
            return False
        if not reserving:
            return redis.ping() is True

        ledger = FetchRequestReservation
        digest = sha256(url.encode()).hexdigest()
        if db.get(ledger, (row.id, digest)) is not None:
            return False
        count = select(func.count()).select_from(ledger)
        qa = not public and environ.get("FETCH_GATEWAY_QA_SOCKET") == "true"
        if db.scalar(count.where(ledger.job_id == row.id)) >= row.request_limit:
            return False
        authorization_limit = min(approval.request_budget, 4) if qa else approval.request_budget
        if db.scalar(count.where(ledger.authorization_id == approval.id)) >= authorization_limit:
            return False
        window = timedelta(minutes=10) if qa else timedelta(days=1)
        org_count = db.scalar(count.where(ledger.organization_id == row.organization_id,
                                         ledger.reserved_at > now - window))
        if org_count >= (8 if qa else 20):
            return False
        if qa or public:
            now = reserve_domain_slot(db, redis, approval.origin, task.approved_host)
            if now is None:
                return "wait"
        elif redis.ping() is not True:
            return False
        db.add(ledger(job_id=row.id, url_digest=digest, organization_id=row.organization_id,
                      authorization_id=approval.id, reserved_at=now))
        # The transaction commits before permit returns to the RPC handler.
        return True


def main():
    task_key, _ = signing_keys()
    with Redis.from_url(environ["CELERY_BROKER_URL"], socket_timeout=.3, socket_connect_timeout=.3) as redis:
        def handle(payload):
            try:
                outcome = permit(payload, task_key, redis)
                if outcome == "wait":
                    return b"wait"
                return b"yes" if outcome else b"no"
            except (FetchError, RedisError, SQLAlchemyError, ValueError, KeyError, AttributeError, TypeError) as error:
                logger.warning("gateway authorization unavailable or invalid (%s)", type(error).__name__)
                return b"no"

        serve(environ["FETCH_AUTHORITY_SOCKET"], 10002, handle, limit=2 * MAX_MESSAGE_BYTES)


if __name__ == "__main__":
    main()
