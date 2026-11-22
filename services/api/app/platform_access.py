import argparse
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import User
from .saas import lock_organization
from .saas_models import SaaSAudit
from .search_state import database_now


def has_platform_access(db, user):
    latest = db.scalar(select(SaaSAudit.action).where(
        SaaSAudit.organization_id == user.organization_id,
        SaaSAudit.action.in_(("platform_access_granted", "platform_access_revoked")),
        SaaSAudit.details["target_id"].as_string() == str(user.id),
    ).order_by(SaaSAudit.created_at.desc(), SaaSAudit.id.desc()).limit(1))
    return user.active and latest == "platform_access_granted"


def set_platform_access(db, target_id, operator_id, granted, reason):
    target = db.get(User, target_id)
    operator = db.get(User, operator_id)
    if target is None or operator is None or not operator.active:
        raise ValueError("Target and active operator accounts must exist")
    lock_organization(db, target.organization_id)
    db.add(SaaSAudit(
        organization_id=target.organization_id, actor_id=operator.id, operation_id=uuid4(),
        action="platform_access_granted" if granted else "platform_access_revoked",
        created_at=database_now(db),
        details={"target_id": str(target.id), "reason": reason, "old": has_platform_access(db, target),
                 "new": granted},
    ))


def main():
    from .db import engine

    parser = argparse.ArgumentParser(description="Audit and provision platform access using deployment credentials")
    parser.add_argument("action", choices=("grant", "revoke"))
    parser.add_argument("--user-id", type=UUID, required=True)
    parser.add_argument("--operator-id", type=UUID, required=True)
    parser.add_argument("--reason", required=True)
    args = parser.parse_args()
    reason = args.reason.strip()
    if not 1 <= len(reason) <= 160 or "\0" in reason:
        parser.error("Reason must contain 1–160 characters")
    try:
        with Session(engine) as db, db.begin():
            set_platform_access(db, args.user_id, args.operator_id, args.action == "grant", reason)
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
