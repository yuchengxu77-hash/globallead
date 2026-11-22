from typing import Annotated

from fastapi import Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import func, select

from .sales_models import CustomerActivity
from .search_state import database_now
from .security import require_write_header

WRITE = [Depends(require_write_header)]
Page = Annotated[int, Query(ge=1, le=100000)]
PageSize = Annotated[int, Query(ge=1, le=100)]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=180, pattern=r"^[^\x00\r\n]+$")]
Short = Annotated[str, StringConstraints(strip_whitespace=True, max_length=160, pattern=r"^[^\x00\r\n]*$")]
Reference = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500, pattern=r"^[^\x00]*$")]
Prose = Annotated[str, StringConstraints(strip_whitespace=True, max_length=12000, pattern=r"^[^\x00]*$")]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


def admin(user):
    if user.role != "admin":
        raise HTTPException(403, "此操作要求组织管理员权限")


def get_owned(db, user, model, identity, *, lock=False):
    query = select(model).where(model.organization_id == user.organization_id, model.id == identity)
    row = db.scalar(query.with_for_update() if lock else query)
    if row is None:
        raise HTTPException(404, "记录不存在")
    return row


def current(row, version):
    if row.version != version:
        raise HTTPException(409, "记录已更新，请刷新后重试")


def page_of(db, query, page, size):
    count = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    return {"items": db.scalars(query.offset((page - 1) * size).limit(size)).all(),
            "total": count, "page": page, "page_size": size}


def activity(db, user, company_id, kind, description="", *, contact_id=None, draft_id=None,
             revision=None, source="system", occurred=None):
    row = CustomerActivity(
        organization_id=user.organization_id, company_id=company_id, created_by=user.id,
        activity_type=kind, description=description, source_type=source, activity_at=occurred or database_now(db),
        contact_id=contact_id, related_draft_id=draft_id, revision=revision,
    )
    db.add(row)
    return row
