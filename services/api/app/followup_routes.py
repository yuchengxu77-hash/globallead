from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import AwareDatetime
from sqlalchemy import select

from .auth import CurrentUser, Db
from .companies import owned_company
from .contact_routes import VersionInput
from .models import User
from .sales_common import WRITE, Label, Page, PageSize, Prose, Strict, activity, current, get_owned, page_of
from .sales_models import Contact, CustomerActivity, OutreachDraft, SalesFollowUpTask
from .search_state import database_now

router = APIRouter(tags=["Sales follow-up"])
TaskStatus = Literal["todo", "in_progress", "completed", "cancelled"]


class TaskFields(Strict):
    contact_id: UUID | None = None
    outreach_draft_id: UUID | None = None
    title: Label
    description: Prose = ""
    task_type: Literal["first_contact", "follow_up", "quote_preparation", "product_information",
                       "meeting_preparation", "customer_research", "other"] = "follow_up"
    priority: Literal["low", "normal", "high"] = "normal"
    status: Literal["todo", "in_progress"] = "todo"
    due_at: AwareDatetime | None = None
    assigned_to: UUID | None = None


class TaskInput(TaskFields):
    company_id: UUID


class TaskEdit(TaskFields, VersionInput):
    pass


class ActivityInput(Strict):
    contact_id: UUID | None = None
    related_draft_id: UUID | None = None
    activity_type: Literal["external_contact", "reply_recorded", "materials_prepared", "meeting", "follow_up_later", "note"]
    description: Prose
    activity_at: AwareDatetime | None = None


def validate_links(db, user, company_id, contact_id, draft_id):
    contact = get_owned(db, user, Contact, contact_id) if contact_id else None
    draft = get_owned(db, user, OutreachDraft, draft_id) if draft_id else None
    if ((contact and contact.company_id != company_id) or (draft and draft.company_id != company_id)
            or (contact and draft and draft.contact_id and draft.contact_id != contact.id)):
        raise HTTPException(422, "关联对象与当前企业或联系人不一致")


@router.get("/sales-assignees")
def assignees(user: CurrentUser, db: Db, page: Page = 1, page_size: PageSize = 50):
    query = select(User).where(User.organization_id == user.organization_id).order_by(User.email, User.id)
    data = page_of(db, query, page, page_size)
    return {**data, "items": [{"id": row.id, "email": row.email} for row in data["items"]]}


@router.get("/follow-up-tasks")
def tasks(user: CurrentUser, db: Db, company_id: UUID | None = None, contact_id: UUID | None = None,
          assigned_to: UUID | None = None, status: TaskStatus | None = None, overdue: bool = False,
          sort: Literal["due", "newest"] = "due", page: Page = 1, page_size: PageSize = 20):
    query = select(SalesFollowUpTask).where(SalesFollowUpTask.organization_id == user.organization_id)
    for field, value in (("company_id", company_id), ("contact_id", contact_id),
                         ("assigned_to", assigned_to), ("status", status)):
        if value is not None:
            query = query.where(getattr(SalesFollowUpTask, field) == value)
    now = database_now(db)
    if overdue:
        query = query.where(SalesFollowUpTask.due_at < now, SalesFollowUpTask.status.in_(("todo", "in_progress")))
    order = (SalesFollowUpTask.due_at.asc().nulls_last() if sort == "due" else SalesFollowUpTask.created_at.desc())
    result = page_of(db, query.order_by(order, SalesFollowUpTask.id), page, page_size)
    return {**result, "items": [{**{c.name: getattr(row, c.name) for c in SalesFollowUpTask.__table__.columns},
                                 "overdue": bool(row.due_at and row.due_at < now and row.status in ("todo", "in_progress"))}
                                for row in result["items"]]}


@router.post("/follow-up-tasks", dependencies=WRITE, status_code=201)
def create_task(body: TaskInput, user: CurrentUser, db: Db):
    from .saas import enforce
    enforce(db, user.organization_id, "followup")
    owned_company(body.company_id, user, db)
    validate_links(db, user, body.company_id, body.contact_id, body.outreach_draft_id)
    if body.assigned_to:
        get_owned(db, user, User, body.assigned_to)
    row = SalesFollowUpTask(organization_id=user.organization_id, created_by=user.id, **body.model_dump())
    db.add(row)
    activity(db, user, body.company_id, "task_created", body.title,
             contact_id=body.contact_id, draft_id=body.outreach_draft_id)
    db.commit()
    db.refresh(row)
    return row


@router.get("/follow-up-tasks/{identity}")
def task_detail(identity: UUID, user: CurrentUser, db: Db):
    return get_owned(db, user, SalesFollowUpTask, identity)


@router.patch("/follow-up-tasks/{identity}", dependencies=WRITE)
def edit_task(identity: UUID, body: TaskEdit, user: CurrentUser, db: Db):
    row = get_owned(db, user, SalesFollowUpTask, identity, lock=True)
    current(row, body.version)
    if row.status in ("completed", "cancelled"):
        raise HTTPException(409, "任务已结束")
    validate_links(db, user, row.company_id, body.contact_id, body.outreach_draft_id)
    if body.assigned_to:
        get_owned(db, user, User, body.assigned_to)
    for field, value in body.model_dump(exclude={"version"}).items():
        setattr(row, field, value)
    row.version += 1
    activity(db, user, row.company_id, "task_updated", row.title,
             contact_id=row.contact_id, draft_id=row.outreach_draft_id)
    db.commit()
    db.refresh(row)
    return row


@router.post("/follow-up-tasks/{identity}/{action}", dependencies=WRITE)
def finish_task(identity: UUID, action: Literal["complete", "cancel"], body: VersionInput, user: CurrentUser, db: Db):
    row = get_owned(db, user, SalesFollowUpTask, identity, lock=True)
    current(row, body.version)
    if row.status in ("completed", "cancelled"):
        raise HTTPException(409, "任务已结束")
    row.status = "completed" if action == "complete" else "cancelled"
    row.completed_at = database_now(db) if action == "complete" else None
    row.version += 1
    activity(db, user, row.company_id, "task_" + row.status, row.title,
             contact_id=row.contact_id, draft_id=row.outreach_draft_id)
    db.commit()
    db.refresh(row)
    return row


@router.get("/companies/{identity}/activities")
def activities(identity: UUID, user: CurrentUser, db: Db, page: Page = 1, page_size: PageSize = 20):
    owned_company(identity, user, db)
    result = page_of(db, select(CustomerActivity).where(
        CustomerActivity.organization_id == user.organization_id, CustomerActivity.company_id == identity,
    ).order_by(CustomerActivity.activity_at.desc(), CustomerActivity.id.desc()), page, page_size)
    # The timeline only needs metadata. Message revisions are read on the draft screen.
    return {**result, "items": [
        {key: getattr(row, key) for key in ("id", "activity_at", "activity_type", "source_type", "description",
                                            "created_by", "contact_id", "related_draft_id")}
        for row in result["items"]
    ]}


@router.post("/companies/{identity}/activities", dependencies=WRITE, status_code=201)
def record_activity(identity: UUID, body: ActivityInput, user: CurrentUser, db: Db):
    owned_company(identity, user, db)
    validate_links(db, user, identity, body.contact_id, body.related_draft_id)
    if not body.description or body.activity_at and body.activity_at > database_now(db):
        raise HTTPException(422, "请提供已发生的活动及说明")
    row = activity(db, user, identity, body.activity_type, body.description, contact_id=body.contact_id,
                   draft_id=body.related_draft_id, source="manual", occurred=body.activity_at)
    db.commit()
    db.refresh(row)
    return row
