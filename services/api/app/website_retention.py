from sqlalchemy import delete, select, update

from .search_models import AssessmentEvidence, CompanyEvidence, FetchSnapshot, LeadAssessment
from .search_state import database_now


def purge_expired_fixture_pages(db, limit: int = 100) -> int:
    """Delete expired fixture snapshots and mark any citing assessment invalid in the same transaction."""
    now = database_now(db)
    ids = db.scalars(select(FetchSnapshot.id).where(
        FetchSnapshot.source_type == "fixture_html", FetchSnapshot.ingest_key.is_not(None),
        FetchSnapshot.retain_until <= now,
    ).order_by(FetchSnapshot.retain_until, FetchSnapshot.id).limit(limit).with_for_update(skip_locked=True)).all()
    if not ids:
        return 0
    citing = select(AssessmentEvidence.assessment_id).join(
        CompanyEvidence, CompanyEvidence.id == AssessmentEvidence.evidence_id,
    ).where(CompanyEvidence.snapshot_id.in_(ids))
    db.execute(update(LeadAssessment).where(
        LeadAssessment.id.in_(citing), LeadAssessment.invalidated_at.is_(None),
    ).values(invalidated_at=now, invalidation_reason="evidence_expired_or_removed"))
    db.execute(delete(FetchSnapshot).where(FetchSnapshot.id.in_(ids)))
    return len(ids)
