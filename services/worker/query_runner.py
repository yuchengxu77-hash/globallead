from dataclasses import asdict
from decimal import Decimal
from datetime import timedelta
import os
from time import monotonic

from sqlalchemy import select
from sqlalchemy.orm import Session
from urllib.parse import urlsplit

from app.search_budget import can_reserve, close_reservation
from app.saas import decision, lock_organization
from app.search_models import SearchCandidate, SearchUsage, CompanyEvidence, FetchSnapshot, LeadAssessment
from app.analysis_provider import MockModelProvider
from app.candidate_review_models import CandidateReview
from app.search_query_models import SearchQuery, SearchQueryCandidate
from app.search_state import current_stage, database_now, lock_job
from app.candidate_relations import relationship
from app.website_rules import RULE_VERSION, URL_VERSION
from query_planner import RuleBasedQueryPlanner
from query_provider import ProviderFailure, QuerySearchInput, normalize_url
from search_runner import SearchRunner
from website_identity import WebsiteClassifier, name_key
from crawl_templates import template_for_product
from fixture_extraction import analyze, ingest_key
from html_extraction import EXTRACTOR_VERSION
from analysis_runner import run_analysis

CANDIDATE_LIMIT = 20
WEBSITE_EXTRACTION_ENABLED = os.getenv("WEBSITE_EXTRACTION_ENABLED", "true").lower() == "true"
# A future isolated adapter must implement these separately after pilot approval.
LIVE_FETCH_ENABLED = False
APPROVED_DOMAINS_ONLY = True
HTML_RETENTION_ENABLED = False
BROWSER_RENDER_ENABLED = False
FIXTURE_RETAIN_DAYS = max(1, min(90, int(os.getenv("FIXTURE_EVIDENCE_RETAIN_DAYS", "90"))))


class QuerySearchRunner(SearchRunner):
    multi_query = True
    # Four queries can each defer twice, with capacity left for crash recovery.
    stage_attempt_limit = 12

    def __init__(self, engine, provider):
        super().__init__(engine, provider)
        if provider.name != "fixture":
            raise ValueError("Live search is disabled")
        self.planner = RuleBasedQueryPlanner()
        self.classifier = WebsiteClassifier()
        self.analysis_provider = MockModelProvider()

    @staticmethod
    def _queries(job):
        return select(SearchQuery).where(
            SearchQuery.organization_id == job.organization_id, SearchQuery.search_job_id == job.id,
        ).order_by(SearchQuery.sequence)

    def _plan(self, db, job, request):
        rows = db.scalars(self._queries(job)).all()
        if not rows:
            variants = self.planner.plan(
                request.product_keyword, request.target_countries, request.target_customer_types,
            )
            rows = [SearchQuery(organization_id=job.organization_id, search_job_id=job.id,
                                **asdict(variant)) for variant in variants]
            db.add_all(rows)
            db.flush()
        return rows

    def _active(self, db, work):
        job = lock_job(db, work.organization_id, work.job_id)
        if job is None or job.status != "running":
            return None
        stage = current_stage(db, job)
        return job if self._owns(stage, work, database_now(db)) else None

    def run(self, organization_id, job_id, stage_id):
        work = self.claim(organization_id, job_id, stage_id)
        if work is None:
            return
        if work.name in ("keyword_planning", "provider_search"):
            try:
                with Session(self.engine) as db, db.begin():
                    job = self._active(db, work)
                    query_ids = [q.id for q in self._plan(db, job, work.request)] if job and not job.cancel_requested else []
            except ValueError:
                self.complete(work, error_code="invalid_query_input")
                return
            if work.name == "provider_search":
                deadline = monotonic() + 25
                for query_id in query_ids:
                    if not self.checkpoint(work):
                        break
                    if monotonic() > deadline:
                        self.complete(work, error_code="provider_stage_timeout")
                        return
                    call = self._reserve(work, query_id)
                    if call is None:
                        continue
                    request, usage_id = call
                    response, hits, error = None, [], None
                    start = monotonic()
                    try:
                        response = self.provider.search_query(request)
                        if monotonic() - start > request.timeout_seconds:
                            raise ProviderFailure("timeout")
                        hits = [(rank, *normalize_url(hit.url), hit.company_name, hit.url)
                                for rank, hit in enumerate(response.hits[:request.max_results], 1)]
                        if any(not host.endswith(".invalid") for _, _, host, _, _ in hits):
                            raise ValueError("Fixture hits must use .invalid hosts")
                    except ProviderFailure as exc:
                        error = exc
                    except Exception:
                        error = ProviderFailure("invalid_response")
                    if self._record(work, query_id, usage_id, response, hits, error):
                        return
        if work.name == "website_identification":
            self._identify(work)
        if work.name == "website_extraction":
            self._extract(work)
        if work.name == "ai_analysis":
            run_analysis(self, work, self.analysis_provider)
        self.complete(work)

    @staticmethod
    def _latest_review(db, candidate):
        return db.scalar(select(CandidateReview.decision).where(
            CandidateReview.organization_id == candidate.organization_id,
            CandidateReview.job_id == candidate.job_id,
            CandidateReview.candidate_id == candidate.id,
        ).order_by(CandidateReview.created_at.desc(), CandidateReview.id.desc()).limit(1))

    def _extract(self, work):
        with Session(self.engine) as db, db.begin():
            job = self._active(db, work)
            if job is None or job.cancel_requested:
                return
            ids = [row.id for row in db.scalars(self._candidates(job))]
            template = template_for_product(job.product_keyword)
        for candidate_id in ids:
            if not self.checkpoint(work):
                return
            with Session(self.engine) as db:
                candidate = db.scalar(select(SearchCandidate).where(
                    SearchCandidate.id == candidate_id, SearchCandidate.organization_id == work.organization_id,
                    SearchCandidate.job_id == work.job_id,
                ))
                if candidate is None or candidate.extraction_summary is not None:
                    continue
                reviewed = self._latest_review(db, candidate)
                db.expunge(candidate)
            if WEBSITE_EXTRACTION_ENABLED:
                summary, pages = analyze(candidate, reviewed, lambda: not self.checkpoint(work), template=template)
            else:
                summary, pages = {"status": "not_collected", "decision": "denied", "reason": "disabled"}, []
            if summary is None:
                return
            with Session(self.engine) as db, db.begin():
                job = self._active(db, work)
                if job is None or job.cancel_requested:
                    return
                current = db.scalars(self._candidates(job).where(SearchCandidate.id == candidate_id)).one()
                if current.extraction_summary is not None:
                    continue
                if self._latest_review(db, current) == "rejected":
                    summary, pages = {"status": "not_collected", "decision": "denied", "reason": "review_rejected"}, []
                now = database_now(db)
                current.extraction_summary = {**summary, "evaluated_at": now.isoformat()}
                for kind, url, page in pages:
                    snapshot = FetchSnapshot(
                        organization_id=job.organization_id, candidate_id=current.id,
                        source_url=url, source_type="fixture_html", permission_basis="bundled_fixture_license",
                        fetched_at=now, retain_until=now + timedelta(days=FIXTURE_RETAIN_DAYS),
                        content_sha256=page.sha256, extractor_version=EXTRACTOR_VERSION,
                        ingest_key=ingest_key(url, page.sha256), page_details={
                            "requested_url": url, "final_url": url, "redirect_chain": [],
                            "page_type": kind, "status": page.status, "language": page.language,
                            "template_version": page.template_version,
                            "content_type": "text/html", "http_status": None, "content_length": page.length,
                            "policy_version": summary["policy_version"], "robots_decision": summary["robots_decision"],
                            "render_required": page.render_required, "quality": page.quality,
                        },
                    )
                    db.add(snapshot)
                    db.flush()
                    db.add_all(CompanyEvidence(
                        organization_id=job.organization_id, candidate_id=current.id, snapshot_id=snapshot.id,
                        field_name=obs.field, excerpt=obs.excerpt, source_locator=obs.locator,
                        verification_status="observed",
                    ) for obs in page.observations)

    @staticmethod
    def _candidates(job):
        return select(SearchCandidate).where(
            SearchCandidate.organization_id == job.organization_id, SearchCandidate.job_id == job.id,
        ).order_by(SearchCandidate.id)

    def _identify(self, work):
        with Session(self.engine) as db, db.begin():
            job = self._active(db, work)
            if job is None or job.cancel_requested:
                return
            ids = [row.id for row in db.scalars(self._candidates(job))]
        for candidate_id in ids:
            if not self.checkpoint(work):
                return
            with Session(self.engine) as db, db.begin():
                job = self._active(db, work)
                if job is None or job.cancel_requested:
                    return
                candidate = db.scalars(self._candidates(job).where(SearchCandidate.id == candidate_id)).one()
                if candidate.evaluated_at is not None:
                    continue
                try:
                    candidate.candidate_type, candidate.registrable_domain, candidate.identity_assessment = (
                        self.classifier.classify(candidate.website_url, candidate.company_name)
                    )
                except (ValueError, OSError):
                    candidate.candidate_type = "unknown"
                    candidate.identity_assessment = {
                        "status": "failed", "error_code": "invalid_candidate_url",
                        "rule_version": RULE_VERSION, "url_version": URL_VERSION,
                        "confidence_score": 0, "confidence_level": "unknown",
                        "identity_verified": False, "review_required": True,
                        "explanation": "网址无法解析，已保留原记录供人工核查。",
                    }
                candidate.evaluated_at = database_now(db)
        with Session(self.engine) as db, db.begin():
            job = self._active(db, work)
            if job is None or job.cancel_requested:
                return
            rows = db.scalars(self._candidates(job)).all()
            hits = db.scalars(select(SearchQueryCandidate).where(
                SearchQueryCandidate.organization_id == job.organization_id, SearchQueryCandidate.job_id == job.id,
            )).all()
            names = {}
            for link in hits:
                names.setdefault(link.candidate_id, set()).update(
                    key for hit in link.source_hits or () if (key := name_key(hit.get("company_name")))
                )
            for row in rows:
                evidence = row.identity_assessment
                signals = set(evidence.get("conflicting_signals", []))
                if len(names.get(row.id, ())) > 1:
                    signals.add("conflicting_source_names")
                for other in rows:
                    if other.id == row.id:
                        continue
                    kind = relationship(row, other)
                    if kind == "possible_same_company":
                        signals.add(kind)
                    if kind in ("same_host", "same_registrable_domain"):
                        first, second = name_key(row.company_name), name_key(other.company_name)
                        if first and second and first != second:
                            signals.add("shared_site_conflicting_names")
                row.identity_assessment = {**evidence, "conflicting_signals": sorted(signals)}

    def _reserve(self, work, query_id):
        with Session(self.engine) as db, db.begin():
            lock_organization(db, work.organization_id)
            job = self._active(db, work)
            if job is None or job.cancel_requested:
                return None
            query = db.scalars(self._queries(job).where(SearchQuery.id == query_id)).one()
            if query.status not in ("pending", "retry_wait", "running"):
                return None
            now = database_now(db)
            if query.attempt_count >= 3:
                query.status, query.error_code, query.completed_at = "failed", "attempts_exhausted", now
                return None
            request = QuerySearchInput(query.id, query.query_text, query.target_country,
                                       query.language, query.customer_type)
            try:
                estimate = self.provider.estimate_query(request)
                code = None if can_reserve(job, estimate) else "budget_exceeded"
                if code is None:
                    code = decision(db, job.organization_id, "search", "search_queries", str(query.id))
            except Exception:
                code = "budget_estimate_failed"
            if code:
                query.status, query.error_code, query.completed_at = "failed", code, now
                return None
            query.attempt_count += 1
            query.status, query.started_at = "running", query.started_at or now
            query.error_code = None
            query.estimated_cost += estimate
            job.estimated_cost += estimate
            job.reserved_cost += estimate
            usage = SearchUsage(organization_id=job.organization_id, job_id=job.id, stage_id=work.stage_id,
                                attempt_number=work.number, operation_key=str(query.id), reserved_amount=estimate)
            db.add(usage)
            db.flush()
            return request, usage.id

    def _record(self, work, query_id, usage_id, response, hits, error):
        with Session(self.engine) as db, db.begin():
            job = self._active(db, work)
            if job is None:
                return True
            query = db.scalars(self._queries(job).where(SearchQuery.id == query_id)).one()
            usage = db.get(SearchUsage, usage_id)
            close_reservation(job, usage, Decimal("0"))
            now = database_now(db)
            if job.cancel_requested:
                query.status, query.completed_at = "cancelled", now
                return False
            if error:
                query.error_code = error.code if error.code in {
                    "rate_limited", "timeout", "connection_failed", "invalid_response",
                } else "provider_failed"
                if (error.retry_after is not None and 0 <= error.retry_after <= 30
                        and query.error_code in ("rate_limited", "connection_failed")
                        and query.attempt_count < 3
                        and work.number < self.stage_attempt_limit):
                    query.status = "retry_wait"
                    stage = current_stage(db, job)
                    self._retry_or_fail(db, job, stage, self._attempt(db, stage), now,
                                        query.error_code, True, delay=max(1, error.retry_after))
                    return True
                query.status, query.completed_at = "failed", now
                return False
            query.provider_request_id = (
                response.request_id if isinstance(response.request_id, str)
                and response.request_id == str(query.id) else None
            )
            query.result_count = self._store_hits(db, job, query, hits)
            query.status, query.completed_at = "completed", now
            return False

    @staticmethod
    def _store_hits(db, job, query, hits):
        known = {c.website_url: c for c in db.scalars(select(SearchCandidate).where(
            SearchCandidate.organization_id == job.organization_id, SearchCandidate.job_id == job.id,
        ))}
        linked = {}
        for rank, url, host, company, raw_url in hits:
            company = company[:160] if isinstance(company, str) and "\0" not in company else None
            source = {"original_url": raw_url, "original_path": urlsplit(raw_url).path,
                      "rank": rank, "company_name": company, "url_version": URL_VERSION}
            candidate = known.get(url)
            if candidate is None:
                if len(known) >= CANDIDATE_LIMIT:
                    continue
                candidate = SearchCandidate(
                    organization_id=job.organization_id, job_id=job.id, source_type="fixture",
                    candidate_type="unknown", website_url=url, normalized_host=host,
                    company_name=company,
                )
                db.add(candidate)
                db.flush()
                known[url] = candidate
            if url not in linked:
                linked[url] = SearchQueryCandidate(
                    organization_id=job.organization_id, job_id=job.id, query_id=query.id,
                    candidate_id=candidate.id, rank=rank, normalized_url=url, source_hits=[],
                )
                db.add(linked[url])
            link = linked[url]
            link.source_hits = [*link.source_hits, source]
        return len(linked)

    def outcome(self, db, job):
        statuses = {q.status for q in db.scalars(self._queries(job))}
        if "failed" in statuses:
            return ("partial" if "completed" in statuses else "failed"), "provider_queries_failed"
        assessments = [row.identity_assessment for row in db.scalars(self._candidates(job))]
        if any(item and item["status"] == "failed" for item in assessments):
            return ("partial" if any(item and item["status"] == "completed" for item in assessments)
                    else "failed"), "candidate_identification_failed"
        extraction = {row.extraction_summary["status"] for row in db.scalars(self._candidates(job))
                      if row.extraction_summary}
        if extraction & {"partial", "insufficient_evidence"}:
            return ("partial" if extraction & {"success", "partial"} else "failed"), "website_extraction_incomplete"
        states = set(db.scalars(select(LeadAssessment.analysis_status).join(
            SearchCandidate, (SearchCandidate.organization_id == LeadAssessment.organization_id)
            & (SearchCandidate.id == LeadAssessment.candidate_id),
        ).where(SearchCandidate.organization_id == job.organization_id, SearchCandidate.job_id == job.id,
                LeadAssessment.invalidated_at.is_(None))).all())
        if states & {"failed", "needs_review"}:
            return ("partial" if "completed" in states else "failed"), "ai_analysis_incomplete"
        return super().outcome(db, job)

    @staticmethod
    def _close_usage(db, job, stage, invoked):
        for usage in db.scalars(select(SearchUsage).where(
            SearchUsage.organization_id == job.organization_id, SearchUsage.job_id == job.id,
            SearchUsage.stage_id == stage.id, SearchUsage.attempt_number == stage.attempt_count,
            SearchUsage.status == "reserved", SearchUsage.kind == "fixture",
        )):
            close_reservation(job, usage, None)
