import os
from datetime import timedelta, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import AwareDatetime, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from .auth import CurrentUser, Db
from .companies import owned_company
from .contact_routes import contact_gate, endpoint_digest, permission_digest
from .mail_models import EmailAccount, EmailEvent, EmailSendJob, FollowUpRule
from .mail_workflow import (PENDING, POLICY_VERSION, approved_digest, cancel_pending, eligibility, event,
                            finish_followup, followup, get_locked_job, lock_org)
from .sales_common import WRITE, Page, PageSize, Short, Strict, admin, get_owned, page_of
from .sales_models import Contact, ContactPreference, ContactSuppression, CustomerActivity, OutreachDraft, SalesFollowUpTask
from .search_state import database_now

router = APIRouter(tags=["Mock mail"])
TEST_EVENTS = os.environ.get("MOCK_EMAIL_TEST_EVENTS", "false").lower() == "true"


class AccountInput(Strict):
    display_name: Short
    address: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,63}@mock\.invalid$")


class Plan(Strict):
    operation_id: UUID
    account_id: UUID
    draft_id: UUID
    draft_version: int = Field(ge=1)
    scheduled_at: AwareDatetime | None = None
    scenario: Literal["accept", "rate_limited", "rejected", "timeout", "server_error"] = "accept"

    @field_validator("scheduled_at")
    @classmethod
    def utc(cls, value):
        return value.astimezone(timezone.utc) if value else None


class RuleInput(Strict):
    enabled: bool = True
    interval_days: int = Field(5, ge=1, le=90)
    pause_on_reply: bool = True
    review_bounce: bool = True


class MockEventInput(Strict):
    event_id: UUID | None = None
    message_id: str = Field(max_length=120)
    kind: Literal["delivered", "bounced", "temporary_failure", "replied", "opted_out"]
    event_at: AwareDatetime | None = None


@router.get("/contacts/{identity}/privacy-review")
def privacy_review(identity: UUID, user: CurrentUser, db: Db):
    admin(user)
    contact = get_owned(db, user, Contact, identity)
    org = user.organization_id
    retained = {}
    for label, model in (("drafts", OutreachDraft), ("activity_and_revisions", CustomerActivity),
                         ("tasks", SalesFollowUpTask), ("preferences", ContactPreference)):
        retained[label] = db.scalar(select(func.count()).select_from(model).where(
            model.organization_id == org, model.contact_id == contact.id,
        ))
    return {"contact_anonymized": contact.anonymized, "retained_records": retained,
            "status": "manual_review_required" if any(retained.values()) else "no_linked_text"}


def public_job(row):
    excluded = {"approved_digest", "recipient_digest", "dispatch_at", "lease_until"}
    return {column.name: getattr(row, column.name) for column in EmailSendJob.__table__.columns
            if column.name not in excluded} | {"source_type": "mock", "policy_version": POLICY_VERSION}


@router.get("/email-accounts")
def accounts(user: CurrentUser, db: Db, page: Page = 1, page_size: PageSize = 20):
    return page_of(db, select(EmailAccount).where(EmailAccount.organization_id == user.organization_id)
                   .order_by(EmailAccount.created_at.desc(), EmailAccount.id), page, page_size)


@router.post("/email-accounts/mock", dependencies=WRITE, status_code=201)
def create_mock_account(body: AccountInput, user: CurrentUser, db: Db):
    admin(user)
    lock_org(db, user.organization_id)
    if db.scalar(select(EmailAccount.id).where(EmailAccount.organization_id == user.organization_id,
                                               EmailAccount.address == body.address)):
        raise HTTPException(409, "测试账户已存在")
    row = EmailAccount(organization_id=user.organization_id, created_by=user.id, provider="mock",
                       connection_status="mock", **body.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("/email-accounts/{identity}")
def account_detail(identity: UUID, user: CurrentUser, db: Db):
    return get_owned(db, user, EmailAccount, identity)


@router.post("/email-accounts/{identity}/disconnect", dependencies=WRITE)
def disconnect(identity: UUID, user: CurrentUser, db: Db):
    admin(user)
    lock_org(db, user.organization_id)
    row = get_owned(db, user, EmailAccount, identity, lock=True)
    row.connection_status, row.sending_enabled = "disconnected", False
    cancel_pending(db, user.organization_id, account_id=row.id, code="account_disconnected")
    db.commit()
    db.refresh(row)
    return row


def check_plan(db, user, body, *, lock=False):
    from .saas import decision
    account = get_owned(db, user, EmailAccount, body.account_id, lock=lock)
    draft = get_owned(db, user, OutreachDraft, body.draft_id, lock=lock)
    now = database_now(db)
    schedule = body.scheduled_at or now
    contact = get_owned(db, user, Contact, draft.contact_id, lock=lock) if draft.contact_id else None
    if draft.version != body.draft_version:
        code = "draft_version_changed"
    elif not contact:
        code = "contact_required"
    elif schedule < now - timedelta(seconds=30) or schedule > now + timedelta(days=30):
        code = "invalid_schedule"
    elif body.scenario != "accept" and not TEST_EVENTS:
        code = "test_scenario_disabled"
    else:
        code = decision(db, user.organization_id, "mock_mail", "mock_mail_plans")
        if not code:
            code = eligibility(db, user, account, contact, draft, schedule, lock=lock)
    return account, draft, contact, schedule, code


@router.post("/email-send-jobs/preview", dependencies=WRITE)
def preview(body: Plan, user: CurrentUser, db: Db):
    admin(user)
    _, _, _, schedule, code = check_plan(db, user, body)
    return {"eligible": code is None, "reason": code, "source_type": "mock", "scheduled_at": schedule}


@router.post("/email-send-jobs", dependencies=WRITE)
def create_plan(body: Plan, user: CurrentUser, db: Db):
    admin(user)
    org = user.organization_id
    lock_org(db, org)
    previous = db.scalar(select(EmailSendJob).where(EmailSendJob.organization_id == org,
                                                    EmailSendJob.operation_id == body.operation_id))
    if previous:
        if (previous.created_by != user.id or previous.account_id != body.account_id
                or previous.draft_id != body.draft_id or previous.draft_version != body.draft_version
                or previous.scenario != body.scenario
                or body.scheduled_at and previous.scheduled_at != body.scheduled_at):
            raise HTTPException(409, "operation_conflict")
        return public_job(previous)
    same = db.scalar(select(EmailSendJob.id).where(
        EmailSendJob.organization_id == org, EmailSendJob.draft_id == body.draft_id,
        EmailSendJob.draft_version == body.draft_version,
    ))
    if same:
        raise HTTPException(409, "approval_already_scheduled")
    account, draft, contact, schedule, code = check_plan(db, user, body, lock=True)
    if code:
        raise HTTPException(429 if code == "plan_quota_exhausted" else 409, code)
    row = EmailSendJob(
        organization_id=org, company_id=draft.company_id, contact_id=contact.id, created_by=user.id,
        draft_id=draft.id, draft_version=draft.version, account_id=account.id, operation_id=body.operation_id,
        approved_digest=approved_digest(draft), recipient_digest=endpoint_digest(contact, "email"),
        status="scheduled", scheduled_at=schedule, dispatch_at=schedule, scenario=body.scenario,
    )
    db.add(row)
    db.flush()
    event(db, row, "scheduled", "scheduled")
    db.commit()
    db.refresh(row)
    return public_job(row)


def list_jobs(user, db, page, page_size, company_id=None):
    query = select(EmailSendJob).where(EmailSendJob.organization_id == user.organization_id)
    if company_id:
        query = query.where(EmailSendJob.company_id == company_id)
    result = page_of(db, query.order_by(EmailSendJob.created_at.desc(), EmailSendJob.id), page, page_size)
    return {**result, "items": [public_job(row) for row in result["items"]]}


@router.get("/email-send-jobs")
def jobs(user: CurrentUser, db: Db, page: Page = 1, page_size: PageSize = 20):
    return list_jobs(user, db, page, page_size)


@router.get("/companies/{identity}/email-conversations")
def company_mail(identity: UUID, user: CurrentUser, db: Db, page: Page = 1, page_size: PageSize = 20):
    owned_company(identity, user, db)
    return list_jobs(user, db, page, page_size, identity)


@router.get("/email-send-jobs/{identity}")
def job_detail(identity: UUID, user: CurrentUser, db: Db):
    return public_job(get_owned(db, user, EmailSendJob, identity))


@router.get("/email-send-jobs/{identity}/events")
def events(identity: UUID, user: CurrentUser, db: Db, page: Page = 1, page_size: PageSize = 30):
    get_owned(db, user, EmailSendJob, identity)
    return page_of(db, select(EmailEvent).where(
        EmailEvent.organization_id == user.organization_id, EmailEvent.job_id == identity,
    ).order_by(EmailEvent.event_at.desc(), EmailEvent.id), page, page_size)


@router.post("/email-send-jobs/{identity}/cancel", dependencies=WRITE)
def cancel(identity: UUID, user: CurrentUser, db: Db):
    admin(user)
    row = get_owned(db, user, EmailSendJob, identity, lock=True)
    if row.status == "cancelled":
        return public_job(row)
    if row.status not in PENDING:
        raise HTTPException(409, "submission_started")
    row.status = "cancelled"
    event(db, row, "cancelled", "cancelled")
    db.commit()
    db.refresh(row)
    return public_job(row)


@router.post("/email-send-jobs/{identity}/acknowledge-unknown", dependencies=WRITE)
def acknowledge_unknown(identity: UUID, user: CurrentUser, db: Db):
    admin(user)
    row = get_owned(db, user, EmailSendJob, identity, lock=True)
    if row.status != "outcome_unknown":
        raise HTTPException(409, "outcome_not_unknown")
    event(db, row, "unknown-reviewed", "reviewed_unknown", details={"actor_id": str(user.id)})
    db.commit()
    db.refresh(row)
    return public_job(row)


@router.get("/followup-automation-rules")
def get_rule(user: CurrentUser, db: Db):
    row = db.scalar(select(FollowUpRule).where(FollowUpRule.organization_id == user.organization_id))
    return row or RuleInput()


@router.put("/followup-automation-rules", dependencies=WRITE)
def save_rule(body: RuleInput, user: CurrentUser, db: Db):
    admin(user)
    lock_org(db, user.organization_id)
    row = db.scalar(select(FollowUpRule).where(FollowUpRule.organization_id == user.organization_id))
    if not row:
        row = FollowUpRule(organization_id=user.organization_id)
        db.add(row)
    for key, value in body.model_dump().items():
        setattr(row, key, value)
    db.commit()
    db.refresh(row)
    return row


@router.get("/email-activity-summary")
def summary(user: CurrentUser, db: Db):
    org = user.organization_id
    counts = dict(db.execute(select(EmailSendJob.status, func.count()).where(
        EmailSendJob.organization_id == org,
    ).group_by(EmailSendJob.status)).all())
    events = dict(db.execute(select(EmailEvent.kind, func.count()).where(
        EmailEvent.organization_id == org, EmailEvent.source_type == "mock",
    ).group_by(EmailEvent.kind)).all())
    tasks = dict(db.execute(select(SalesFollowUpTask.status, func.count()).join(
        EmailSendJob, (EmailSendJob.followup_task_id == SalesFollowUpTask.id)
        & (EmailSendJob.organization_id == SalesFollowUpTask.organization_id),
    ).where(EmailSendJob.organization_id == org).group_by(SalesFollowUpTask.status)).all())
    return {"plans": sum(counts.values()), "statuses": counts, "mock_events": events,
            "linked_tasks": tasks, "live_submissions": 0, "live_enabled": False, "test_events": TEST_EVENTS}


@router.post("/email-send-jobs/{identity}/mock-events", dependencies=WRITE)
def simulate_event(identity: UUID, body: MockEventInput, user: CurrentUser, db: Db):
    if not TEST_EVENTS:
        raise HTTPException(404, "测试事件入口未启用")
    admin(user)
    org = user.organization_id
    lock_org(db, org)
    job = get_owned(db, user, EmailSendJob, identity)
    account = get_owned(db, user, EmailAccount, job.account_id, lock=True)
    contact = get_owned(db, user, Contact, job.contact_id, lock=True)
    job = get_locked_job(db, org, identity)
    if not job or job.status != "provider_accepted" or not job.message_id or job.message_id != body.message_id:
        raise HTTPException(409, "message_correlation_failed")
    now = database_now(db)
    when = body.event_at or now
    if when > now + timedelta(seconds=5) or when < job.accepted_at:
        raise HTTPException(422, "event_time_invalid")
    key = "mock:" + (str(body.event_id) if body.event_id else body.kind)
    previous = db.scalar(select(EmailEvent).where(
        EmailEvent.organization_id == org, EmailEvent.job_id == job.id, EmailEvent.event_key == key,
    ))
    if previous and previous.kind != body.kind:
        raise HTTPException(409, "event_id_conflict")
    applied = not previous and event(db, job, key, body.kind, source="mock", when=when)
    if applied:
        account.last_sync_at = now
        rule = db.scalar(select(FollowUpRule).where(FollowUpRule.organization_id == org))
        if body.kind == "delivered" and job.delivery_status != "bounced":
            job.delivery_status = "delivered"
        if body.kind == "bounced" and job.delivery_status != "bounced":
            job.delivery_status = "bounced"
            finish_followup(db, job)
            if job.reply_status != "replied" and contact_gate(db, contact) == "allowed":
                followup(db, job, bounce=True)
        if body.kind == "replied":
            job.reply_status = "replied"
            if not rule or rule.pause_on_reply:
                finish_followup(db, job)
        if body.kind == "opted_out":
            if job.recipient_digest:
                db.execute(insert(ContactSuppression).values(
                    organization_id=org, created_by=user.id, channel="email", endpoint_digest=job.recipient_digest,
                ).on_conflict_do_nothing(constraint="uq_contact_suppressions_endpoint"))
            # Test events are enabled only explicitly; they affect the original mock recipient digest.
            if not contact.anonymized and job.recipient_digest == endpoint_digest(contact, "email"):
                contact.verification_status = "opted_out"
                contact.version += 1
                db.add(ContactPreference(organization_id=org, company_id=contact.company_id, contact_id=contact.id,
                                         created_by=user.id, channel="email", status="opted_out",
                                         endpoint_digest=permission_digest(contact, job.recipient_digest),
                                         basis="mock_event", reason="模拟邮箱退出联系"))
            cancel_pending(db, org, contact_id=contact.id, code="contact_opted_out")
            if job.recipient_digest:
                cancel_pending(db, org, recipient_digest=job.recipient_digest, code="recipient_opted_out")
        db.commit()
        db.refresh(job)
    return {**public_job(job), "event_applied": applied}
