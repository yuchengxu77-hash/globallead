import secrets
from datetime import timedelta
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException
from pydantic import EmailStr, Field
from sqlalchemy import delete, func, select

from .auth import CurrentUser, Db, digest, passwords
from .autonomous_models import AcquisitionTask
from .billing_provider import BillingProvider, MockBillingProvider
from .models import LoginSession, Organization, User
from .mail_models import EmailSendJob
from .platform_access import has_platform_access
from .saas import ACTIVE, FEATURES, METRICS, current_usage, enforce, lock_organization, month_bounds, subscription, usage
from .saas_models import Invitation, PlanVersion, SaaSAudit, Subscription
from .sales_common import WRITE, Page, PageSize, Short, Strict, admin, get_owned, page_of
from .search_models import SearchJob
from .search_state import database_now

router = APIRouter(tags=["SaaS"])
billing: BillingProvider = MockBillingProvider()


class PlanInput(Strict):
    code: Literal["free", "pro", "business", "enterprise"]
    name: Short
    display_price_cents: int = Field(ge=0, le=100000000)
    features: list[Literal["crm", "search", "analysis", "drafts", "mock_mail", "followup", "team"]]
    limits: dict[str, int | None]


class Change(Strict):
    operation_id: UUID
    version: int = Field(ge=0)
    action: Literal["trial", "activate", "change_plan", "cancel", "past_due", "grace", "suspend", "expire", "resume",
                    "payment_failed", "refund"]
    plan_id: UUID | None = None
    reason: Short = Field(min_length=1)


class Invite(Strict):
    email: EmailStr


class Accept(Invite):
    token: str = Field(min_length=43, max_length=43)
    password: str = Field(min_length=12, max_length=128)


class MemberChange(Strict):
    role: Literal["admin", "member"]
    active: bool


class Rename(Strict):
    name: Short = Field(min_length=1)


class Adjustment(Strict):
    operation_id: UUID
    metric: Literal["search_jobs", "search_queries", "ai_analyses", "mock_mail_plans", "companies", "contacts", "seats"]
    delta: int = Field(ge=-10000, le=10000)
    reason: Short = Field(min_length=1)


def platform(db, user):
    if not has_platform_access(db, user):
        raise HTTPException(403, "platform_admin_required")


def audit(db, user, org, action, details, operation_id=None):
    db.add(SaaSAudit(organization_id=org, actor_id=user.id, action=action,
                     details=details, operation_id=operation_id or uuid4()))


def member_read(row):
    return {"id": row.id, "email": row.email, "role": row.role, "active": row.active, "joined_at": row.created_at}


def invite_read(row):
    return {"id": row.id, "email": row.email, "status": row.status, "expires_at": row.expires_at}


def state(db, org):
    row = subscription(db, org)
    return {"subscription": row, "plan": db.get(PlanVersion, row.plan_id) if row else None,
            "access": "legacy" if not row else row.status, "source_type": "mock"}


@router.get("/plans")
def plans(user: CurrentUser, db: Db):
    return db.scalars(select(PlanVersion).distinct(PlanVersion.code).order_by(
        PlanVersion.code, PlanVersion.version.desc(),
    )).all()


@router.get("/plans/{identity}")
def plan_detail(identity: UUID, user: CurrentUser, db: Db):
    row = db.get(PlanVersion, identity)
    if row is None:
        raise HTTPException(404, "plan_not_found")
    return row


@router.get("/organizations/current")
def organization(user: CurrentUser, db: Db):
    return {"organization": db.get(Organization, user.organization_id), **state(db, user.organization_id),
            "platform_admin": bool(has_platform_access(db, user))}


@router.patch("/organizations/current", dependencies=WRITE)
def rename(body: Rename, user: CurrentUser, db: Db):
    admin(user)
    lock_organization(db, user.organization_id)
    row = db.get(Organization, user.organization_id)
    audit(db, user, row.id, "organization_renamed", {"old": row.name, "new": body.name})
    row.name = body.name
    db.commit()
    return organization(user, db)


@router.get("/organizations/current/members")
def members(user: CurrentUser, db: Db, page: Page = 1, page_size: PageSize = 20):
    admin(user)
    result = page_of(db, select(User).where(User.organization_id == user.organization_id)
                     .order_by(User.created_at, User.id), page, page_size)
    return {**result, "items": [member_read(row) for row in result["items"]]}


@router.patch("/organizations/current/members/{identity}", dependencies=WRITE)
def edit_member(identity: UUID, body: MemberChange, user: CurrentUser, db: Db):
    admin(user)
    org = user.organization_id
    lock_organization(db, org)
    target = get_owned(db, user, User, identity, lock=True)
    if target.id == user.id and (target.role != body.role or target.active != body.active):
        raise HTTPException(409, "self_role_change")
    if target.active and target.role == "admin" and (not body.active or body.role != "admin"):
        admins = db.scalar(select(func.count()).select_from(User).where(
            User.organization_id == org, User.active.is_(True), User.role == "admin",
        ))
        if admins <= 1:
            raise HTTPException(409, "last_admin")
    if body.active and not target.active:
        enforce(db, org, "team", "seats")
    before = {"role": target.role, "active": target.active}
    target.role, target.active = body.role, body.active
    if not body.active:
        db.execute(delete(LoginSession).where(LoginSession.user_id == target.id))
    audit(db, user, org, "member_updated", {"member_id": str(target.id), "old": before, "new": body.model_dump()})
    db.commit()
    return member_read(target)


@router.get("/organization-invitations")
def invitations(user: CurrentUser, db: Db, page: Page = 1, page_size: PageSize = 20):
    admin(user)
    result = page_of(db, select(Invitation).where(Invitation.organization_id == user.organization_id)
                     .order_by(Invitation.created_at.desc(), Invitation.id), page, page_size)
    return {**result, "items": [invite_read(row) for row in result["items"]]}


@router.post("/organization-invitations", dependencies=WRITE, status_code=201)
def invite(body: Invite, user: CurrentUser, db: Db):
    admin(user)
    org = user.organization_id
    lock_organization(db, org)
    enforce(db, org, "team", "seats")
    token = secrets.token_urlsafe(32)
    row = Invitation(organization_id=org, created_by=user.id, email=body.email.lower(), token_hash=digest(token),
                     status="pending", expires_at=database_now(db) + timedelta(days=2))
    db.add(row)
    db.flush()
    audit(db, user, org, "invitation_created", {"id": str(row.id)})
    db.commit()
    return {**invite_read(row), "token": token}


@router.post("/organization-invitations/accept", dependencies=WRITE)
def accept(body: Accept, db: Db):
    hashed = digest(body.token)
    org = db.scalar(select(Invitation.organization_id).where(Invitation.token_hash == hashed))
    if org is None:
        raise HTTPException(404, "invitation_invalid")
    lock_organization(db, org)
    row = db.scalar(select(Invitation).where(Invitation.token_hash == hashed).with_for_update())
    if row.status != "pending" or row.expires_at <= database_now(db) or row.email != body.email.lower():
        raise HTTPException(404, "invitation_invalid")
    enforce(db, org, "team", "seats", row.id)
    db.execute(select(func.pg_advisory_xact_lock(1030011, func.hashtext(row.email))))
    if db.scalar(select(User.id).where(User.email == row.email)):
        raise HTTPException(409, "account_already_exists")
    member = User(organization_id=org, email=row.email, role="member", password_hash=passwords.hash(body.password))
    db.add(member)
    db.flush()
    row.status = "accepted"
    audit(db, member, org, "invitation_accepted", {"id": str(row.id)})
    db.commit()
    return member_read(member)


@router.post("/organization-invitations/{identity}/revoke", dependencies=WRITE)
def revoke(identity: UUID, user: CurrentUser, db: Db):
    admin(user)
    lock_organization(db, user.organization_id)
    row = get_owned(db, user, Invitation, identity, lock=True)
    if row.status != "pending":
        raise HTTPException(409, "invitation_not_pending")
    row.status = "revoked"
    audit(db, user, user.organization_id, "invitation_revoked", {"id": str(row.id)})
    db.commit()
    return invite_read(row)


@router.get("/usage/current")
def usage_current(user: CurrentUser, db: Db):
    return current_usage(db, user.organization_id)


@router.get("/organizations/current/entitlements")
def entitlements(user: CurrentUser, db: Db):
    snapshot = state(db, user.organization_id)
    return {"access": snapshot["access"], "features": snapshot["plan"].terms["features"] if snapshot["plan"] else FEATURES,
            **current_usage(db, user.organization_id)}


@router.get("/usage/history")
def usage_history(user: CurrentUser, db: Db, months: int = 3):
    if not 1 <= months <= 12:
        raise HTTPException(422, "invalid_period_count")
    start, _ = month_bounds(database_now(db))
    history = []
    for _ in range(months):
        older, _ = month_bounds(start - timedelta(days=1))
        metrics = {metric: usage(db, user.organization_id, metric, older, start)
                   for metric in ("search_jobs", "search_queries", "ai_analyses", "mock_mail_plans")}
        history.append({"period_start": older, "period_end": start,
                        "metrics": {key: {"used": value[0], "reserved": value[1]} for key, value in metrics.items()}})
        start = older
    return history


@router.get("/subscriptions/current")
def current_subscription(user: CurrentUser, db: Db):
    return state(db, user.organization_id)


def change(db, user, org, body, *, operator=False):
    lock_organization(db, org)
    prior = db.scalar(select(SaaSAudit).where(SaaSAudit.organization_id == org, SaaSAudit.operation_id == body.operation_id))
    request = body.model_dump(mode="json")
    if prior:
        if prior.actor_id == user.id and prior.details.get("request") == request:
            return prior.details["result"]
        raise HTTPException(409, "operation_conflict")
    row = subscription(db, org)
    previous = None if not row else {"status": row.status, "plan_id": str(row.plan_id), "version": row.version, "renew": row.renew}
    if body.version != (row.version if row else 0):
        raise HTTPException(409, "subscription_version_conflict")
    if not operator and (body.action not in ("trial", "activate", "change_plan", "cancel")
                         or row and row.status not in ACTIVE and body.action != "cancel"):
        raise HTTPException(403, "platform_admin_required")
    plan_id = body.plan_id or (row.plan_id if row else None)
    plan = db.get(PlanVersion, plan_id) if plan_id is not None else None
    if plan is None:
        raise HTTPException(404, "plan_not_found")
    if row is None and body.action not in ("activate", "trial"):
        raise HTTPException(409, "subscription_required")
    if (not operator and body.action in ("activate", "trial", "change_plan")
            and (row is None or row.plan_id != plan.id)):
        latest = db.scalar(select(func.max(PlanVersion.version)).where(PlanVersion.code == plan.code))
        if plan.version != latest:
            raise HTTPException(409, "plan_version_superseded")
    transitions = {"activate": "active", "trial": "trialing", "past_due": "past_due", "grace": "grace_period",
                   "suspend": "suspended", "expire": "expired", "resume": "active", "payment_failed": "past_due"}
    if row is None:
        row = Subscription(organization_id=org, plan_id=plan.id, version=0, renew=True, status="active")
        db.add(row)
    if body.action in ("trial", "activate", "change_plan"):
        row.plan_id = plan.id
    row.status = transitions.get(body.action, row.status)
    if body.action == "cancel":
        row.renew = False
    elif body.action in ("resume", "activate"):
        row.renew = True
    row.version += 1
    result = {"status": row.status, "version": row.version, "plan_id": str(row.plan_id), "renew": row.renew}
    audit(db, user, org, "mock_subscription_changed", {"request": request, "old": previous, "result": result,
          "billing": billing.event(body.action, db.get(PlanVersion, row.plan_id)),
          "effective_at": database_now(db).isoformat()}, body.operation_id)
    db.commit()
    return result


@router.post("/subscriptions/mock", dependencies=WRITE)
def change_subscription(body: Change, user: CurrentUser, db: Db):
    admin(user)
    return change(db, user, user.organization_id, body)


@router.get("/subscriptions/current/history")
def history(user: CurrentUser, db: Db, page: Page = 1, page_size: PageSize = 20):
    admin(user)
    return audit_page(db, page, page_size, user.organization_id)


def audit_page(db, page, page_size, org=None):
    query = select(SaaSAudit)
    if org:
        query = query.where(SaaSAudit.organization_id == org)
    return page_of(db, query.order_by(SaaSAudit.created_at.desc(), SaaSAudit.id), page, page_size)


@router.get("/platform-admin/audit-logs")
def platform_audit(user: CurrentUser, db: Db, page: Page = 1, page_size: PageSize = 20):
    platform(db, user)
    return audit_page(db, page, page_size)


@router.get("/platform-admin/organizations")
def platform_organizations(user: CurrentUser, db: Db, page: Page = 1, page_size: PageSize = 20):
    platform(db, user)
    return page_of(db, select(Organization).order_by(Organization.created_at.desc(), Organization.id), page, page_size)


@router.get("/platform-admin/overview")
def platform_overview(user: CurrentUser, db: Db):
    platform(db, user)
    count = db.scalar(select(func.count()).select_from(Organization))
    statuses = dict(db.execute(select(Subscription.status, func.count()).group_by(Subscription.status)).all())
    by_plan = dict(db.execute(select(PlanVersion.code, func.count()).join(
        Subscription, Subscription.plan_id == PlanVersion.id,
    ).group_by(PlanVersion.code)).all())
    start, end = month_bounds(database_now(db))
    totals = {metric: usage(db, None, metric, start, end)
              for metric in ("search_jobs", "search_queries", "ai_analyses", "mock_mail_plans")}
    failures = {
        "search": db.scalar(select(func.count()).select_from(SearchJob).where(
            SearchJob.created_at >= start, SearchJob.created_at < end, SearchJob.status == "failed",
        )),
        "mock_mail": db.scalar(select(func.count()).select_from(EmailSendJob).where(
            EmailSendJob.created_at >= start, EmailSendJob.created_at < end,
            EmailSendJob.status.in_(("submission_failed", "outcome_unknown")),
        )),
    }
    acquisition = dict(db.execute(select(AcquisitionTask.status, func.count()).where(
        AcquisitionTask.created_at >= start, AcquisitionTask.created_at < end,
    ).group_by(AcquisitionTask.status)).all())
    return {"organization_count": count, "subscription_statuses": statuses,
            "legacy_count": count - sum(statuses.values()), "plan_counts": by_plan,
            "period_start": start, "period_end": end, "failures": failures, "acquisition_statuses": acquisition,
            "usage": {metric: {"used": value[0], "reserved": value[1]} for metric, value in totals.items()},
            "live_billing_enabled": False}


@router.get("/platform-admin/organizations/{identity}")
def platform_detail(identity: UUID, user: CurrentUser, db: Db):
    platform(db, user)
    row = db.get(Organization, identity)
    if row is None:
        raise HTTPException(404, "organization_not_found")
    return {"organization": row, **state(db, identity), "usage": current_usage(db, identity)}


@router.post("/platform-admin/organizations/{identity}/subscription", dependencies=WRITE)
def operator_change(identity: UUID, body: Change, user: CurrentUser, db: Db):
    platform(db, user)
    if db.get(Organization, identity) is None:
        raise HTTPException(404, "organization_not_found")
    return change(db, user, identity, body, operator=True)


@router.post("/platform-admin/organizations/{identity}/quota-adjustments", dependencies=WRITE)
def adjust_quota(identity: UUID, body: Adjustment, user: CurrentUser, db: Db):
    platform(db, user)
    if db.get(Organization, identity) is None:
        raise HTTPException(404, "organization_not_found")
    lock_organization(db, identity)
    previous = db.scalar(select(SaaSAudit).where(
        SaaSAudit.organization_id == identity, SaaSAudit.operation_id == body.operation_id,
    ))
    request = body.model_dump(mode="json")
    if previous:
        if previous.actor_id == user.id and previous.details.get("request") == request:
            return previous.details
        raise HTTPException(409, "operation_conflict")
    previous_limit = current_usage(db, identity)["metrics"][body.metric]["limit"]
    if previous_limit is None or body.delta == 0:
        raise HTTPException(422, "finite_quota_required")
    start, _ = month_bounds(database_now(db))
    details = {"request": request, "metric": body.metric, "delta": body.delta, "period_start": start.isoformat(),
               "old_limit": previous_limit}
    audit(db, user, identity, "quota_adjusted", details, body.operation_id)
    db.flush()
    row = db.scalar(select(SaaSAudit).where(SaaSAudit.organization_id == identity,
                                         SaaSAudit.operation_id == body.operation_id))
    details = {**details, "new_limit": current_usage(db, identity)["metrics"][body.metric]["limit"]}
    row.details = details
    db.commit()
    return details


@router.post("/platform-admin/plans", dependencies=WRITE)
def publish_plan(body: PlanInput, user: CurrentUser, db: Db):
    platform(db, user)
    if set(body.limits) != set(METRICS) or any(value is not None and value < 0 for value in body.limits.values()):
        raise HTTPException(422, "invalid_limits")
    # Coordinate version publication across platform administrators in different tenants.
    db.execute(select(func.pg_advisory_xact_lock(1030010)))
    version = db.scalar(select(func.max(PlanVersion.version)).where(PlanVersion.code == body.code)) or 0
    row = PlanVersion(code=body.code, name=body.name, version=version + 1,
                      terms={"display_price_cents": body.display_price_cents, "features": body.features, "limits": body.limits})
    db.add(row)
    db.flush()
    audit(db, user, user.organization_id, "plan_version_published", {"id": str(row.id), "version": row.version})
    db.commit()
    db.refresh(row)
    return row
