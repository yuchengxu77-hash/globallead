import os
from uuid import UUID

from celery import Celery

from app.db import engine
from app.mail_workflow import run_mock_send
from query_provider import MultiQueryFixtureProvider
from query_runner import QuerySearchRunner

app = Celery("globallead", broker=os.environ["CELERY_BROKER_URL"])
app.conf.update(
    task_default_queue="globallead", task_serializer="json", accept_content=["json"],
    worker_prefetch_multiplier=1, task_acks_late=True, task_ignore_result=True,
    broker_connection_timeout=3,
    broker_transport_options={"socket_connect_timeout": 3, "socket_timeout": 3},
)
live_search_enabled = False
runner = QuerySearchRunner(engine, MultiQueryFixtureProvider())


@app.task(name="globallead.search.run_stage", time_limit=40)
def run_search_stage(organization_id: str, job_id: str, stage_id: str):
    runner.run(UUID(organization_id), UUID(job_id), UUID(stage_id))


def publish_stage(organization_id: str, job_id: str, stage_id: str):
    run_search_stage.apply_async(args=(organization_id, job_id, stage_id), retry=False)


@app.task(name="globallead.email.run_mock_send", time_limit=40)
def run_email_job(organization_id: str, job_id: str):
    run_mock_send(engine, UUID(organization_id), UUID(job_id))


def publish_email(organization_id: str, job_id: str):
    run_email_job.apply_async(args=(organization_id, job_id), retry=False)
