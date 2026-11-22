import logging
import time
from datetime import timedelta

from sqlalchemy import Engine, func, select, update
from sqlalchemy.orm import Session

from app.search_models import SearchOutbox
from app.search_state import database_now
from app.website_retention import purge_expired_fixture_pages
from app.mail_workflow import recover_and_dispatch

logger = logging.getLogger(__name__)
REDELIVERY_DELAY = timedelta(seconds=15)


def dispatch_due(engine: Engine, publish, limit: int = 20) -> int:
    """Lease a dispatch in PostgreSQL before attempting broker I/O."""
    sent = 0
    for _ in range(limit):
        with Session(engine) as db, db.begin():
            row = db.scalar(select(SearchOutbox).where(
                SearchOutbox.active.is_(True), SearchOutbox.next_dispatch_at <= func.clock_timestamp(),
            ).order_by(SearchOutbox.next_dispatch_at, SearchOutbox.id).limit(1).with_for_update(skip_locked=True))
            if row is None:
                break
            row.next_dispatch_at = database_now(db) + REDELIVERY_DELAY
            row.dispatch_count += 1
            row_id, generation, failures = row.id, row.dispatch_count, row.failure_count
            message = tuple(map(str, (row.organization_id, row.job_id, row.stage_id)))

        try:
            publish(*message)
        except Exception as error:
            logger.warning("Search dispatch %s failed: %s", row_id, type(error).__name__)
            with Session(engine) as db, db.begin():
                backoff = min(60, 2 ** min(failures + 1, 6))
                db.execute(update(SearchOutbox).where(
                    SearchOutbox.id == row_id, SearchOutbox.dispatch_count == generation,
                    SearchOutbox.active.is_(True),
                ).values(last_error=type(error).__name__, failure_count=failures + 1,
                         next_dispatch_at=database_now(db) + timedelta(seconds=backoff)))
        else:
            sent += 1
            with Session(engine) as db, db.begin():
                db.execute(update(SearchOutbox).where(
                    SearchOutbox.id == row_id, SearchOutbox.dispatch_count == generation,
                ).values(last_error=None, failure_count=0, last_published_at=database_now(db)))
            # Until the worker actually claims the stage, it stays eligible for redelivery.
    return sent


def main():
    from app.db import engine
    from worker import publish_email, publish_stage, runner

    logging.basicConfig(level=logging.INFO)
    next_cleanup = 0.0
    while True:
        try:
            runner.recover_expired()
            dispatch_due(engine, publish_stage)
            recover_and_dispatch(engine, publish_email)
            if time.monotonic() >= next_cleanup:
                with Session(engine) as db, db.begin():
                    purge_expired_fixture_pages(db)
                next_cleanup = time.monotonic() + 60
        except Exception:
            logger.exception("Search dispatcher tick failed")
        time.sleep(1)


if __name__ == "__main__":
    main()
