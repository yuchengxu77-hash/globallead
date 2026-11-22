import os
from datetime import timedelta, timezone
from hashlib import sha256
from types import SimpleNamespace

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .contact_routes import contact_gate, endpoint_digest
from .mail_models import EmailAccount, EmailEvent, EmailSendJob, FollowUpRule
from .mail_provider import MockEmailProvider, Submission
from .models import Organization, User
from .outreach_routes import evidence_current
from .sales_common import activity, get_owned
from .sales_models import Contact, OutreachDraft, SalesFollowUpTask
from .search_state import database_now

PENDING = ("scheduled", "queued")
RESERVED = (*PENDING, "submitting", "provider_accepted", "outcome_unknown")
POLICY_VERSION = "mock-v1"


def _limit(name, default):
    try:
        return max(0, min(default, int(os.getenv(name, str(default)))))
    except ValueError:
        return 0


def lock_org(db, org):
    db.execute(select(Organization.id).where(Organization.id == org).with_for_update()).one()


def approved_digest(draft):
    return sha256((draft.subject + "\0" + draft.body_text).encode()).hexdigest()


def event(db, job, key, kind, *, source="system", when=None, details=None):
    existing = db.scalar(select(EmailEvent.id).where(
        EmailEvent.organization_id == job.organization_id, EmailEvent.job_id == job.id, EmailEvent.event_key == key,
    ))
    if existing is not None:
        return False
    db.add(EmailEvent(organization_id=job.organization_id, job_id=job.id, event_key=key, kind=kind,
                      source_type=source, event_at=when or database_now(db), metadata_json=details or {}))
    activity(db, SimpleNamespace(id=job.created_by, organization_id=job.organization_id), job.company_id,
             "mail_" + kind, "模拟邮件 · " + str(job.id), source=source,
             contact_id=job.contact_id, draft_id=job.draft_id, occurred=when)
    return True


def quota(db, org, account_id, contact_id, scheduled_at, job_id=None):
    day = scheduled_at.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    query = select(func.count()).select_from(EmailSendJob).where(
        EmailSendJob.organization_id == org, EmailSendJob.status.in_(RESERVED),
        EmailSendJob.scheduled_at >= day, EmailSendJob.scheduled_at < day + timedelta(days=1),
    )
    if job_id is not None:
        query = query.where(EmailSendJob.id != job_id)
    if db.scalar(query) >= _limit("MOCK_EMAIL_ORG_DAILY_LIMIT", 40):
        return "organization_daily_quota"
    if db.scalar(query.where(EmailSendJob.account_id == account_id)) >= _limit("MOCK_EMAIL_ACCOUNT_DAILY_LIMIT", 20):
        return "account_daily_quota"
    nearby = select(func.count()).select_from(EmailSendJob).where(
        EmailSendJob.organization_id == org, EmailSendJob.contact_id == contact_id,
        EmailSendJob.status.in_(RESERVED), EmailSendJob.scheduled_at > scheduled_at - timedelta(days=1),
        EmailSendJob.scheduled_at < scheduled_at + timedelta(days=1),
    )
    if job_id is not None:
        nearby = nearby.where(EmailSendJob.id != job_id)
    return "contact_frequency" if db.scalar(nearby) else None


def eligibility(db, user, account, contact, draft, schedule, job=None, *, lock=False):
    if os.environ.get("MOCK_EMAIL_PAUSED", "false").lower() == "true":
        return "emergency_pause"
    if user.role != "admin" or not user.active:
        return "permission_required"
    if account.provider != "mock" or account.connection_status != "mock" or not account.sending_enabled:
        return "account_unavailable"
    if draft.contact_id != contact.id or draft.company_id != contact.company_id:
        return "scope_mismatch"
    if draft.status != "approved" or not draft.approved_at or not draft.reviewed_by:
        return "draft_not_approved"
    if not draft.approved_recipient_digest or draft.approved_recipient_digest != endpoint_digest(contact, "email"):
        return "recipient_requires_reapproval"
    if job and (draft.version != job.draft_version or job.approved_digest != approved_digest(draft)
                or job.recipient_digest != endpoint_digest(contact, "email")):
        return "approval_or_recipient_changed"
    state = contact_gate(db, contact)
    if state != "allowed":
        return "contact_" + state
    if not evidence_current(db, user, draft, lock=lock):
        return "evidence_invalid"
    if db.scalar(select(EmailSendJob.id).where(
        EmailSendJob.organization_id == user.organization_id, EmailSendJob.draft_id == draft.id,
        EmailSendJob.status == "outcome_unknown",
    ).limit(1)):
        return "prior_outcome_unknown"
    return quota(db, user.organization_id, account.id, contact.id, schedule, job.id if job else None)


def finish_followup(db, job):
    if job.followup_task_id:
        task = db.scalar(select(SalesFollowUpTask).where(
            SalesFollowUpTask.id == job.followup_task_id, SalesFollowUpTask.organization_id == job.organization_id,
        ).with_for_update())
        if task and task.status in ("todo", "in_progress"):
            task.status = "cancelled"
            task.version += 1


def followup(db, job, *, bounce=False):
    from .saas import decision
    if decision(db, job.organization_id, "followup"):
        return
    rule = db.scalar(select(FollowUpRule).where(FollowUpRule.organization_id == job.organization_id))
    if rule and (not rule.enabled or bounce and not rule.review_bounce):
        return
    task = SalesFollowUpTask(
        organization_id=job.organization_id, company_id=job.company_id, contact_id=job.contact_id,
        outreach_draft_id=job.draft_id, created_by=job.created_by, assigned_to=job.created_by,
        title="模拟退信核查" if bounce else "核查模拟邮件跟进", description="人工处理，仅限模拟邮件流程",
        task_type="customer_research" if bounce else "follow_up", priority="normal", status="todo",
        due_at=database_now(db) + timedelta(days=0 if bounce else rule.interval_days if rule else 5),
    )
    db.add(task)
    db.flush()
    job.followup_task_id = task.id


def cancel_pending(db, org, *, contact_id=None, account_id=None, recipient_digest=None, code):
    query = select(EmailSendJob).where(EmailSendJob.organization_id == org)
    if contact_id is not None:
        query = query.where(EmailSendJob.contact_id == contact_id)
    elif account_id is not None:
        query = query.where(EmailSendJob.account_id == account_id)
    elif recipient_digest is not None:
        query = query.where(EmailSendJob.recipient_digest == recipient_digest)
    else:
        raise ValueError("Scoped cancellation required")
    rows = db.scalars(query.where(EmailSendJob.status.in_((*PENDING, "provider_accepted")))
                      .order_by(EmailSendJob.id).with_for_update()).all()
    for row in rows:
        if row.status in PENDING:
            row.status, row.error_code = "cancelled", code
            event(db, row, "cancelled", "cancelled", details={"code": code})
        elif contact_id or recipient_digest:
            finish_followup(db, row)


def get_locked_job(db, org, job_id):
    return db.scalar(select(EmailSendJob).where(EmailSendJob.organization_id == org, EmailSendJob.id == job_id)
                     .with_for_update())


def run_mock_send(engine, org, job_id):
    with Session(engine) as db, db.begin():
        lock_org(db, org)
        row = get_locked_job(db, org, job_id)
        now = database_now(db)
        if not row or row.status != "queued" or row.scheduled_at > now:
            return
        if row.scheduled_at.astimezone(timezone.utc).date() != now.astimezone(timezone.utc).date():
            row.status, row.error_code = "blocked", "schedule_window_expired"
            event(db, row, "blocked", "blocked", details={"code": row.error_code})
            return
        row.status, row.lease_until = "submitting", now + timedelta(seconds=60)
        row.attempt_count += 1
        attempt = row.attempt_count
        event(db, row, f"attempt:{attempt}", "validating")

    with Session(engine) as db, db.begin():
        lock_org(db, org)
        job = db.scalar(select(EmailSendJob).where(EmailSendJob.organization_id == org, EmailSendJob.id == job_id))
        if not job or job.status != "submitting" or job.attempt_count != attempt:
            return
        user = get_owned(db, job, User, job.created_by, lock=True)
        account = get_owned(db, user, EmailAccount, job.account_id, lock=True)
        contact = get_owned(db, user, Contact, job.contact_id, lock=True)
        draft = get_owned(db, user, OutreachDraft, job.draft_id, lock=True)
        job = get_locked_job(db, org, job_id)
        if not job or job.status != "submitting" or job.attempt_count != attempt:
            return
        now = database_now(db)
        from .saas import decision
        code = decision(db, org, "mock_mail") or eligibility(db, user, account, contact, draft, now, job, lock=True)
        if code:
            job.status, job.error_code, job.lease_until = "blocked", code, None
            event(db, job, "blocked", "blocked", details={"code": code})
            return
        message = Submission(job.operation_id, account.address, contact.business_email, draft.subject, draft.body_text)
        event(db, job, f"submission:{attempt}", "submitting", source="mock")
        receipt = MockEmailProvider(job.scenario).submit(message)
        job.status, job.error_code, job.message_id = receipt.status, receipt.error, receipt.message_id
        job.lease_until = None
        event(db, job, f"receipt:{attempt}", receipt.status, source="mock", details={"code": receipt.error})
        if receipt.status == "provider_accepted":
            job.accepted_at = now
            followup(db, job)
        elif receipt.status == "rate_limited":
            job.status = "scheduled" if attempt < 2 else "submission_failed"
            job.dispatch_at = now + timedelta(seconds=receipt.retry_after)


def recover_and_dispatch(engine, publish, limit=20):
    with Session(engine) as db, db.begin():
        expired = db.scalars(select(EmailSendJob).where(
            EmailSendJob.status == "submitting", EmailSendJob.lease_until <= func.clock_timestamp(),
        ).limit(limit).with_for_update(skip_locked=True)).all()
        for job in expired:
            job.status, job.error_code, job.lease_until = "outcome_unknown", "worker_lease_expired", None
            event(db, job, "recovery", "outcome_unknown", details={"code": job.error_code})
    for _ in range(limit):
        with Session(engine) as db, db.begin():
            job = db.scalar(select(EmailSendJob).where(
                EmailSendJob.status.in_(PENDING), EmailSendJob.dispatch_at <= func.clock_timestamp(),
            ).order_by(EmailSendJob.dispatch_at, EmailSendJob.id).limit(1).with_for_update(skip_locked=True))
            if not job:
                break
            job.status = "queued"
            event(db, job, "queued", "queued")
            job.dispatch_count += 1
            job.dispatch_at = database_now(db) + timedelta(seconds=15)
            org, identity = job.organization_id, job.id
        try:
            publish(str(org), str(identity))
        except Exception:
            # The persisted lease becomes due again without relying on broker acknowledgments.
            continue
