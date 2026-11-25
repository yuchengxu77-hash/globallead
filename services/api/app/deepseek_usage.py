"""Organization-scoped usage without persisting prompts or credentials."""

from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .deepseek import PRICE_PER_MILLION, cost_estimates
from .saas_models import SaaSAudit

ACTION = "deepseek_usage"


def record_usage(db, user, operation, *, model=None, usage=None, billable_search=False):
    usage = usage or {}
    cost = cost_estimates(model, usage) if model else None
    hits = usage.get("prompt_cache_hit_tokens")
    savings = ({period: str((Decimal(rates[1]) - Decimal(rates[0])) * hits / 1_000_000)
                for period, rates in PRICE_PER_MILLION[model].items()} if model and hits is not None else None)
    db.add(SaaSAudit(
        organization_id=user.organization_id, actor_id=user.id, operation_id=uuid4(),
        action=ACTION, details={"operation": operation, "model": model, "usage": usage,
                                "estimated_cny": cost, "cache_savings_cny": savings,
                                "billable_search_reported": billable_search},
    ))


def usage_recorder(db, user, operation, model):
    bind = db.get_bind()
    def save(usage):
        # The provider billed independently of the business transaction.
        with Session(bind) as ledger:
            record_usage(ledger, user, operation, model=model, usage=usage)
            ledger.commit()
    return save


def totals(db, organization_id):
    rows = db.execute(select(SaaSAudit.details, SaaSAudit.created_at).where(
        SaaSAudit.organization_id == organization_id, SaaSAudit.action == ACTION,
    ).execution_options(yield_per=200))
    hits = misses = input_tokens = output = models = searches = billable = unknown_cost = 0
    search_cost = Decimal(0)
    search_cost_reports = 0
    costs = {period: Decimal(0) for period in ("peak", "off_peak")}
    savings = costs.copy()
    zone = ZoneInfo("Asia/Shanghai")
    today = datetime.now(zone).date()
    by_model = {}
    periods = {name: {rate: Decimal(0) for rate in costs} for name in ("today", "month")}
    reasoning = reasoning_reports = 0
    for row, created_at in rows:
        if row["operation"] == "search":
            searches += 1
            billable += int(row["billable_search_reported"])
            reported = row["usage"].get("search_cost_cny")
            if reported is not None:
                search_cost += Decimal(reported)
                search_cost_reports += 1
            continue
        models += 1
        usage = row["usage"]
        reasoning += usage.get("reasoning_tokens", 0)
        reasoning_reports += int("reasoning_tokens" in usage)
        model = by_model.setdefault(row["model"], {
            "calls": 0, "unknown_cost_calls": 0,
            "estimated_cny": {rate: Decimal(0) for rate in costs},
        })
        model["calls"] += 1
        model["unknown_cost_calls"] += int(row["estimated_cny"] is None)
        date = created_at.astimezone(zone).date()
        hits += usage.get("prompt_cache_hit_tokens", 0)
        misses += usage.get("prompt_cache_miss_tokens", 0)
        input_tokens += usage.get("prompt_tokens", 0)
        output += usage.get("completion_tokens", 0)
        unknown_cost += int(row["estimated_cny"] is None)
        for period in costs:
            amount = Decimal((row["estimated_cny"] or {}).get(period, "0"))
            costs[period] += amount
            model["estimated_cny"][period] += amount
            if date == today:
                periods["today"][period] += amount
            if date.replace(day=1) == today.replace(day=1):
                periods["month"][period] += amount
            savings[period] += Decimal((row["cache_savings_cny"] or {}).get(period, "0"))
    for entry in by_model.values():
        entry["estimated_cny"] = {key: str(value) for key, value in entry["estimated_cny"].items()}
    return {
        "application_analysis_cache_hits": db.scalar(select(func.count()).select_from(SaaSAudit).where(
            SaaSAudit.organization_id == organization_id, SaaSAudit.action == "analysis_cache_hit",
        )),
        "reasoning_tokens": reasoning if reasoning_reports else None,
        "reasoning_token_reports": reasoning_reports,
        "by_model": by_model,
        "period_estimates_cny": {name: {key: str(value) for key, value in amounts.items()}
                                 for name, amounts in periods.items()},
        "model_calls": models, "search_calls": searches, "billable_searches_reported": billable,
        "reported_search_cost_cny": str(search_cost) if search_cost_reports else None,
        "search_calls_without_cost": searches - search_cost_reports,
        "prompt_tokens": input_tokens, "completion_tokens": output,
        "cache_hit_tokens": hits, "cache_miss_tokens": misses,
        "known_cache_hit_ratio": hits / (hits + misses) if hits + misses else None,
        "estimated_cny": {key: str(value) for key, value in costs.items()},
        "estimated_cache_savings_cny": {key: str(value) for key, value in savings.items()},
        "model_calls_without_cost": unknown_cost,
    }
