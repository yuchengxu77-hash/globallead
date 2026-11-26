import logging
import os
import time
from pathlib import Path

from celery import Celery

app = Celery("acquisition", broker=os.environ["CELERY_BROKER_URL"])
logger = logging.getLogger(__name__)
app.conf.update(
    task_default_queue="acquisition",
    task_serializer="json", accept_content=["json"],
    worker_prefetch_multiplier=1, task_ignore_result=True,
)


def dispatch_interval():
    """Reduce dispatch pressure while the QA host has limited headroom."""
    try:
        meminfo = dict(line.split(":", 1) for line in Path("/proc/meminfo").read_text().splitlines())
        available = int(meminfo["MemAvailable"].split()[0])
        cpu_load = os.getloadavg()[0]
        if available < 512 * 1024 or cpu_load > (os.cpu_count() or 1) * 1.5:
            return 12
    except (OSError, KeyError, ValueError, AttributeError):
        pass
    return 3


@app.task(name="acquisition.next", acks_late=False)
def run_query():
    from app.acquisition_runner import run_next
    from app.db import engine

    from app.catalog_import import run_catalog_import

    from app.trade_import import run_trade_import
    from app.opportunity_routes import run_watch

    trade_imported = run_trade_import(engine)
    imported = run_catalog_import(engine)
    acquired = run_next(engine)
    alerted = run_watch(engine, refresh_remote=True)
    return acquired or imported or trade_imported or alerted


if __name__ == "__main__":
    previous_interval = None
    while True:
        interval = dispatch_interval()
        if interval != previous_interval:
            logger.warning("Acquisition dispatch interval: %ss", interval)
            previous_interval = interval
        try:
            run_query.apply_async(retry=False, expires=3)
        except Exception as error:
            logger.warning("Acquisition dispatch unavailable (%s)", type(error).__name__)
        time.sleep(interval)
