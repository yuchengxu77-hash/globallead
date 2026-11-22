from datetime import timezone

from fastapi import HTTPException
from sqlalchemy import Integer, cast, func, select

from .mail_models import EmailSendJob
from .models import Company, Organization, User
from .saas_models import Invitation, PlanVersion, SaaSAudit, Subscription
from .sales_models import Contact
from .search_models import SearchJob, SearchUsage
from .search_state import database_now

FEATURES = ("crm", "search", "analysis", "drafts", "mock_mail", "followup", "team")
METRICS = ("search_jobs", "search_queries", "ai_analyses", "mock_mail_plans", "companies", "contacts", "seats")
ACTIVE = ("active", "trialing", "grace_period")


def lock_organization(db, org):
    db.execute(select(Organization.id).where(Organization.id == org).with_for_update()).one()


def subscription(db, org):
    return db.scalar(select(Subscription).where(Subscription.organization_id == org))


def month_bounds(now):
    start = now.astimezone(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if start.month == 12:
        return start, start.replace(year=start.year + 1, month=1)
    return start, start.replace(month=start.month + 1)


def usage(db, org, metric, start, end, operation=None):
    if metric in ("search_queries", "ai_analyses"):
        indicator = SearchUsage.operation_key.startswith("analysis:")
        base = select(
            func.bool_or(SearchUsage.status == "settled").label("settled"),
            func.bool_or(SearchUsage.status == "reserved").label("reserved"),
        ).where(
            SearchUsage.created_at >= start, SearchUsage.created_at < end,
            indicator if metric == "ai_analyses" else ~indicator,
        )
        if org is not None:
            base = base.where(SearchUsage.organization_id == org)
        if operation is not None:
            base = base.where(SearchUsage.operation_key != operation)
        rows = base.group_by(SearchUsage.job_id, SearchUsage.operation_key).subquery()
        used = db.scalar(select(func.count()).select_from(rows).where(rows.c.settled))
        pending = db.scalar(select(func.count()).select_from(rows).where(rows.c.reserved, ~rows.c.settled))
        return used, pending
    model = {"search_jobs": SearchJob, "mock_mail_plans": EmailSendJob, "companies": Company,
             "contacts": Contact, "seats": User}[metric]
    query = select(func.count()).select_from(model)
    if org is not None:
        query = query.where(model.organization_id == org)
    if metric in ("search_jobs", "mock_mail_plans"):
        query = query.where(model.created_at >= start, model.created_at < end)
    if metric == "mock_mail_plans":
        return (db.scalar(query.where(EmailSendJob.status.in_(("provider_accepted", "outcome_unknown", "submission_failed")))),
                db.scalar(query.where(EmailSendJob.status.in_(("scheduled", "queued", "submitting")))))
    if metric == "seats":
        query = query.where(User.active.is_(True))
        pending = select(func.count()).select_from(Invitation).where(
            Invitation.organization_id == org, Invitation.status == "pending",
            Invitation.expires_at > func.clock_timestamp(),
        )
        if operation is not None:
            pending = pending.where(Invitation.id != operation)
        return db.scalar(query), db.scalar(pending)
    return db.scalar(query), 0


def adjusted_limit(db, org, metric, limit, start):
    if limit is None:
        return None
    adjustment = db.scalar(select(func.coalesce(func.sum(cast(SaaSAudit.details["delta"].as_string(), Integer)), 0)).where(
        SaaSAudit.organization_id == org, SaaSAudit.action == "quota_adjusted",
        SaaSAudit.details["metric"].as_string() == metric, SaaSAudit.details["period_start"].as_string() == start.isoformat(),
    ))
    return max(0, limit + adjustment)


def decision(db, org, feature, metric=None, operation=None):
    row = subscription(db, org)
    if row is None:
        return None  # Legacy organizations retain their original operational safety limits.
    if row.status not in ACTIVE:
        return "subscription_read_only"
    plan = db.get(PlanVersion, row.plan_id)
    if feature not in plan.terms["features"]:
        return "feature_unavailable"
    if metric is not None:
        start, end = month_bounds(database_now(db))
        limit = adjusted_limit(db, org, metric, plan.terms["limits"][metric], start)
        if limit is not None and sum(usage(db, org, metric, start, end, operation)) >= limit:
            return "plan_quota_exhausted"
    return None


def enforce(db, org, feature, metric=None, operation=None):
    code = decision(db, org, feature, metric, operation)
    if code:
        raise HTTPException(429 if code == "plan_quota_exhausted" else 403, code)


def current_usage(db, org):
    row = subscription(db, org)
    limits = db.get(PlanVersion, row.plan_id).terms["limits"] if row else {}
    start, end = month_bounds(database_now(db))
    metrics = {}
    for metric in METRICS:
        used, reserved = usage(db, org, metric, start, end)
        limit = adjusted_limit(db, org, metric, limits.get(metric), start)
        metrics[metric] = {"used": used, "reserved": reserved, "limit": limit,
                           "remaining": None if limit is None else max(0, limit - used - reserved)}
    return {"period_start": start, "period_end": end, "timezone": "UTC", "metrics": metrics}
