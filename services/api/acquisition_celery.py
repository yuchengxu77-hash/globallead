import logging
import os
import time

from celery import Celery

app = Celery("acquisition", broker=os.environ["CELERY_BROKER_URL"])
logger = logging.getLogger(__name__)
app.conf.update(
    task_default_queue="acquisition",
    task_serializer="json", accept_content=["json"],
    worker_prefetch_multiplier=1, task_ignore_result=True,
)


@app.task(name="acquisition.next", acks_late=False)
def run_query():
    from app.acquisition_runner import run_next
    from app.db import engine

    from app.catalog_import import run_catalog_import

    imported = run_catalog_import(engine)
    acquired = run_next(engine)
    return acquired or imported


if __name__ == "__main__":
    while True:
        try:
            run_query.apply_async(retry=False, expires=3)
        except Exception as error:
            logger.warning("Acquisition dispatch unavailable (%s)", type(error).__name__)
        time.sleep(3)
