from dataclasses import asdict, dataclass
from datetime import datetime
from hashlib import sha256
import json
import re
from uuid import UUID

from sqlalchemy import select

from .candidate_review_models import CandidateReview
from .fetch_models import FetchAuthorization, FetchJob
from .search_models import CompanyEvidence, FetchSnapshot, SearchCandidate
from .search_state import database_now

ALLOWED_FIELDS = frozenset({
    "company_name_observed", "business_description_observed", "business_activity_observed",
    "location_statement_observed", "product_category_observed", "service_category_observed",
    "procurement_statement_observed",
})
LOCATORS = frozenset({"visible_heading_exact", "extracted_text_exact", "visible_product_block_exact",
                      "template_selector_exact", "json_ld_org_exact", "structured_reference_exact"})
BLOCKED = re.compile(
    r"ignore.{0,50}instructions|system\s*(prompt|secrets?|:)|api[_ -]?key|"
    r"score.{0,20}\b100\b|evidence_id|delete.{0,30}organi[zs]ation|"
    r"</?(?:script|system)|[{}]|@|(?:\+?\d[\s().-]*){7,}|\bsk-[\w-]{8,}",
    re.I,
)
MAX_EVIDENCE = 32
WEBSITE_CANDIDATES = ("authorized", "deepseek_search", "catalog_seed")


def wikidata_source():
    return ((FetchSnapshot.source_type == "wikidata_cc0")
            & (FetchSnapshot.permission_basis == "wikidata_cc0_structured_data")
            & FetchSnapshot.source_url.like("https://www.wikidata.org/wiki/Q%"))


def admitted_fetch(now):
    return select(FetchJob.id).join(FetchAuthorization, FetchJob.authorization_id == FetchAuthorization.id).where(
        FetchJob.snapshot_id == FetchSnapshot.id, FetchJob.organization_id == FetchSnapshot.organization_id,
        FetchJob.candidate_id == FetchSnapshot.candidate_id, FetchJob.status == "completed",
        FetchAuthorization.status == "approved", FetchAuthorization.expires_at > now,
        FetchAuthorization.retain_until > now,
    ).exists()


def approved_public_source(now):
    return ((FetchSnapshot.source_type == "approved_public_html")
            & FetchSnapshot.permission_basis.like("website_permission:%") & admitted_fetch(now))


def admitted_fixture_source(now):
    return ((FetchSnapshot.source_type == "fixture_html")
            & (FetchSnapshot.permission_basis == "bundled_fixture_license")) | (
        (FetchSnapshot.source_type == "approved_test_html")
        & (FetchSnapshot.permission_basis == "approved_test_fixture") & admitted_fetch(now)
    ) | approved_public_source(now) | wikidata_source()


@dataclass(frozen=True)
class EvidenceItem:
    evidence_id: UUID
    snapshot_id: UUID
    source_url: str
    excerpt: str
    field: str
    locator: str
    language: str | None
    page_type: str | None
    fetched_at: datetime
    extractor_version: str
    content_hash: str
    verification_status: str
    expires_at: datetime

    @property
    def observed_value(self):
        return self.excerpt


@dataclass(frozen=True)
class EvidenceBundle:
    organization_id: UUID
    candidate_id: UUID
    items: tuple[EvidenceItem, ...]

    def digest(self, product, markets, buyers, *, revision):
        data = (self.organization_id, self.candidate_id, product, markets, buyers, revision,
                [asdict(item) for item in self.items])
        return sha256(json.dumps(data, default=str, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


class EvidenceBundleBuilder:
    def build_many(self, db, organization_id, candidates, reviews):
        ids = [row.id for row in candidates if row.source_type in ("fixture", "wikidata", *WEBSITE_CANDIDATES)
               and (reviews.get(row.id) or {}).get("decision") != "rejected"]
        if not ids:
            return {}
        query = self._query(organization_id, ids, database_now(db))
        return {key: EvidenceBundle(organization_id, key, tuple(items))
                for key, items in self._items(db, query).items()}

    def build(self, db, candidate: SearchCandidate, *, lock=False):
        org, candidate_id = candidate.organization_id, candidate.id
        bundle = EvidenceBundle(org, candidate_id, ())
        if candidate.source_type not in ("fixture", "wikidata", *WEBSITE_CANDIDATES):
            return bundle
        review = db.scalar(select(CandidateReview.decision).where(
            CandidateReview.organization_id == org, CandidateReview.job_id == candidate.job_id,
            CandidateReview.candidate_id == candidate_id,
        ).order_by(CandidateReview.created_at.desc(), CandidateReview.id.desc()).limit(1))
        if review == "rejected":
            return bundle
        query = self._query(org, [candidate_id], database_now(db))
        if lock:
            # Match retention's snapshot-first lock order to prevent link/delete races.
            snapshot_ids = db.scalars(select(FetchSnapshot.id).where(
                FetchSnapshot.organization_id == org, FetchSnapshot.candidate_id == candidate_id,
            ).order_by(FetchSnapshot.id).with_for_update()).all()
            query = query.where(FetchSnapshot.id.in_(snapshot_ids)).with_for_update(of=CompanyEvidence)
        return EvidenceBundle(org, candidate_id, tuple(self._items(db, query).get(candidate_id, ())))

    @staticmethod
    def _query(org, ids, now):
        return select(CompanyEvidence, FetchSnapshot).join(FetchSnapshot, (
            (CompanyEvidence.snapshot_id == FetchSnapshot.id)
            & (CompanyEvidence.organization_id == FetchSnapshot.organization_id)
            & (CompanyEvidence.candidate_id == FetchSnapshot.candidate_id)
        )).join(SearchCandidate, (SearchCandidate.organization_id == CompanyEvidence.organization_id)
                & (SearchCandidate.id == CompanyEvidence.candidate_id)).where(
            CompanyEvidence.organization_id == org, CompanyEvidence.candidate_id.in_(ids),
            CompanyEvidence.verification_status.in_(("observed", "verified")),
            CompanyEvidence.field_name.in_(ALLOWED_FIELDS), CompanyEvidence.source_locator.in_(LOCATORS),
            FetchSnapshot.retain_until > now,
            admitted_fixture_source(now),
            (~SearchCandidate.source_type.in_(WEBSITE_CANDIDATES) | approved_public_source(now)),
            FetchSnapshot.ingest_key.is_not(None),
        ).order_by(CompanyEvidence.id)
    @staticmethod
    def _items(db, query):
        by_candidate = {}
        now = database_now(db)
        for evidence, page in db.execute(query):
            items = by_candidate.setdefault(evidence.candidate_id, [])
            if len(items) >= MAX_EVIDENCE:
                continue
            excerpt = evidence.excerpt.strip()
            details = page.page_details or {}
            if (
                not excerpt or len(excerpt) > 500 or BLOCKED.search(excerpt) or page.retain_until <= now
                or not re.fullmatch(r"[a-f0-9]{64}", page.content_sha256)
                or details.get("status") not in ("success", "partial")
            ):
                continue
            items.append(EvidenceItem(
                evidence.id, page.id, page.source_url, excerpt, evidence.field_name, evidence.source_locator,
                details.get("language"), details.get("page_type"), page.fetched_at, page.extractor_version,
                page.content_sha256, evidence.verification_status, page.retain_until,
            ))
        return by_candidate
