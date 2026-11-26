"""One durable paid query per invocation, with no blind replay of uncertain calls."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .autonomous_models import AcquisitionTask
from .autonomous_search import (
    acquisition_plan, candidate_assessment, discover_query, product_match_sources,
    proposed_identity, publish_candidates, translate_product,
)
from .deepseek import DEFAULT_MODEL, DeepSeekError, credential_owner
from .deepseek_usage import record_usage
from .models import User
from .saas import decision, lock_organization


def ready_index(queries, now):
    for index, query in enumerate(queries):
        if query["status"] == "pending":
            if not query.get("retry_after") or datetime.fromisoformat(query["retry_after"]) <= now:
                return index
            return None
    return None


def run_next(engine):
    with Session(engine) as db, db.begin():
        now = datetime.now(timezone.utc)
        stale = db.scalars(select(AcquisitionTask).where(
            AcquisitionTask.status.in_(("running", "paused", "cancelled")),
            AcquisitionTask.updated_at < now - timedelta(minutes=3),
        ).with_for_update(skip_locked=True)).all()
        for abandoned in stale:
            queries = deepcopy(abandoned.queries)
            if not any(item["status"] == "running" for item in queries):
                continue
            for item in queries:
                if item["status"] == "running":
                    item["status"], item["error_code"] = "outcome_unknown", "worker_interrupted"
            abandoned.queries = queries
            if abandoned.status == "running":
                abandoned.status = "queued" if any(item["status"] == "pending" for item in queries) else "needs_review"
        tasks = db.scalars(select(AcquisitionTask).where(
            AcquisitionTask.status == "queued",
        ).order_by(AcquisitionTask.updated_at, AcquisitionTask.id).with_for_update(skip_locked=True))
        task = next((row for row in tasks if ready_index(row.queries, now) is not None), None)
        if task is None:
            return False
        if decision(db, task.organization_id, "search"):
            task.status, task.error_code = "blocked", "feature_unavailable"
            return True
        user = db.get(User, task.created_by)
        if (user is None or not user.active or user.organization_id != task.organization_id
                or user.role != "admin" or (credential_owner() and user.email != credential_owner())):
            task.status, task.error_code = "blocked", "actor_inactive"
            return True
        queries = deepcopy(task.queries)
        index = ready_index(queries, now)
        queries[index]["status"] = "running"
        queries[index]["started_at"] = now.isoformat()
        queries[index]["attempts"] = queries[index].get("attempts", 0) + 1
        task.queries, task.status = queries, "running"
        identity, organization_id = task.id, task.organization_id
        query = queries[index]["query"]
        translating = queries[index].get("kind") == "translation"
        cached_terms = None
        cached_result = None
        strategy = queries[index].get("strategy_version")
        if strategy and not translating:
            previous = db.execute(select(AcquisitionTask.queries, AcquisitionTask.candidates).where(
                AcquisitionTask.organization_id == organization_id, AcquisitionTask.created_by == user.id,
                AcquisitionTask.id != identity, AcquisitionTask.updated_at >= now - timedelta(days=1),
            ).order_by(AcquisitionTask.updated_at.desc()).limit(12))
            key = queries[index]["key"]
            for plan, prior_candidates in previous:
                entry = next((entry for entry in plan if entry["key"] == key
                              and entry.get("strategy_version") == strategy and entry.get("finished_at")
                              and entry["status"] == "completed" and not entry.get("search_cache_hit")
                              and datetime.fromisoformat(entry["finished_at"]) >= now - timedelta(days=1)), None)
                if entry is None:
                    continue
                cached_candidates = []
                for item in prior_candidates:
                    sources = [source for source in item["sources"]
                               if key in item.get("source_query_keys", {}).get(source["url"], [])]
                    if sources:
                        cached_candidates.append({"domain": item["domain"], "sources": sources, "company_name": None})
                if not cached_candidates and entry["supplier_reported_results"]:
                    continue
                cached_result = {
                    "candidates": cached_candidates, "supplier_reported_results": entry["supplier_reported_results"],
                    "search_cost_cny": "0", "cost_status": "cache_hit", "content_hash": entry["content_hash"],
                }
                break
        if translating:
            previous = db.scalars(select(AcquisitionTask.queries).where(
                AcquisitionTask.organization_id == organization_id, AcquisitionTask.created_by == user.id,
                AcquisitionTask.id != identity, AcquisitionTask.request["product"].as_string() == query,
                AcquisitionTask.updated_at >= now - timedelta(days=7),
            ).order_by(AcquisitionTask.updated_at.desc()).limit(10))
            cached_terms = next((entry["translated_terms"] for plan in previous for entry in plan
                                 if entry.get("kind") == "translation" and entry["key"] == queries[index]["key"]
                                 and entry["status"] == "completed" and entry.get("translated_terms")), None)
        db.expunge(user)

    def save_translation_usage(usage):
        with Session(engine) as db, db.begin():
            record_usage(db, user, "product_translation", model=DEFAULT_MODEL, usage=usage)

    terms = None
    try:
        if translating:
            terms = cached_terms or translate_product(query, save_translation_usage)
            result = None
        else:
            result = cached_result if cached_result is not None else discover_query(query)
        error = None
    except DeepSeekError as exc:
        result, error = None, str(exc)
    with Session(engine) as db, db.begin():
        lock_organization(db, organization_id)
        task = db.scalar(select(AcquisitionTask).where(
            AcquisitionTask.id == identity, AcquisitionTask.organization_id == organization_id,
        ).with_for_update())
        queries = deepcopy(task.queries)
        if result is not None and cached_result is None:
            user = db.get(User, task.created_by)
            if user is not None:
                record_usage(db, user, "search", billable_search=bool(result["supplier_reported_results"]),
                             usage={"supplier_reported_results": result["supplier_reported_results"],
                                    "search_cost_cny": result["search_cost_cny"]})
        if queries[index]["status"] != "running":
            return True
        now = datetime.now(timezone.utc)
        queries[index]["status"] = "completed" if result is not None or terms is not None else "outcome_unknown"
        if error == "upstream_429":
            queries[index]["status"] = "rate_limited"
            if queries[index]["attempts"] < 3 and task.status != "cancelled":
                queries[index]["status"] = "pending"
                queries[index]["retry_after"] = (now + timedelta(seconds=15 * queries[index]["attempts"])).isoformat()
        queries[index]["finished_at"] = now.isoformat()
        queries[index]["error_code"] = error
        if terms is not None and task.status != "cancelled":
            queries[index]["translated_terms"] = terms
            queries[index]["translation_cache_hit"] = cached_terms is not None
            queries = queries[:index + 1] + acquisition_plan(
                task.request["product"], task.request["markets"], task.request["buyer_types"], translations=terms,
            )
        if result is not None:
            queries[index]["supplier_reported_results"] = result["supplier_reported_results"]
            queries[index]["search_cost_cny"] = result["search_cost_cny"]
            queries[index]["cost_status"] = result["cost_status"]
            queries[index]["content_hash"] = result["content_hash"]
            queries[index]["search_cache_hit"] = cached_result is not None
            domains_before = {item["domain"] for item in task.candidates
                              if item.get("inference", {}).get("classification") == "high_potential"}
            candidates = {item["domain"]: item for item in deepcopy(task.candidates)}
            for found in result["candidates"] if task.status != "cancelled" else ():
                item = candidates.setdefault(found["domain"], {
                    **found, "collection_status": "permission_pending", "query_keys": [],
                })
                item["query_keys"] = list(dict.fromkeys([*item["query_keys"], queries[index]["key"]]))
                sources = {source["url"]: source for source in item["sources"]}
                sources.update({source["url"]: source for source in found["sources"]})
                item["sources"] = list(sources.values())
                if strategy:
                    attribution = item.setdefault("source_query_keys", {})
                    for source in found["sources"]:
                        keys = attribution.setdefault(source["url"], [])
                        if queries[index]["key"] not in keys:
                            keys.append(queries[index]["key"])
                    item.update(candidate_assessment(task.request["product"], item["domain"], item["sources"]))
                else:
                    item["company_name"] = proposed_identity(item["domain"], item["sources"])
                item["product_match_sources"] = product_match_sources(task.request["product"], item["sources"])
            task.candidates = sorted(candidates.values(), key=lambda item: (
                {"high_potential": 0, "needs_validation": 1, "competitor": 2, "unrelated": 3}.get(
                    item.get("inference", {}).get("classification"), 1),
                not bool(item.get("product_match_sources")), not bool(item["company_name"]), item["domain"],
            ))
            target = task.request.get("candidate_target")
            stop = None
            if strategy:
                supported = {item["domain"] for item in task.candidates
                             if item.get("inference", {}).get("classification") == "high_potential"}
                new_count = len(supported - domains_before)
                queries[index]["new_potential_companies"] = new_count
                queries[index]["quality_status"] = "useful" if new_count else (
                    "empty" if not result["candidates"] else "no_new_potential_companies")
                completed = [row for row in queries if row.get("quality_status")]
                if target is not None and len(supported) >= target:
                    stop = "candidate_target_reached"
                elif len(completed) >= 5 and all(not row["new_potential_companies"] for row in completed[-4:]):
                    # Give each application one attempt before stopping for low yield.
                    if {row.get("application") for row in completed} >= {
                        row.get("application") for row in queries if row.get("round") and row.get("kind") != "translation"
                    }:
                        stop = "low_yield"
            elif target is not None and sum(
                bool(item["company_name"] and item.get("product_match_sources")) for item in task.candidates
            ) >= target:
                stop = "candidate_target_reached"
            if stop:
                for pending in queries:
                    if pending["status"] == "pending":
                        pending.update(status="skipped", error_code=stop)
        task.queries = queries
        if task.status == "running":
            task.status = "queued" if any(item["status"] == "pending" for item in queries) else "needs_review"
        task.error_code = error
        if result is not None and task.status != "cancelled":
            publish_candidates(db, task, now)
    return True
