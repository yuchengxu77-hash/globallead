from decimal import Decimal

from .search_models import SearchJob, SearchUsage

PRECISION = Decimal("0.0001")


def can_reserve(job: SearchJob, amount: Decimal) -> bool:
    return (
        amount.is_finite() and 0 <= amount <= job.budget_limit
        and amount == amount.quantize(PRECISION)
        and job.reserved_cost + job.actual_cost + amount <= job.budget_limit
    )


def close_reservation(job: SearchJob, usage: SearchUsage, actual_amount: Decimal | None,
                      *, count_fixture: bool = True) -> None:
    """Settle a confirmed call, or release a definitely unused reservation under the job row lock."""
    if (job.id, job.organization_id) != (usage.job_id, usage.organization_id):
        raise ValueError("Usage does not belong to the locked search job")
    if usage.status != "reserved":
        return
    if actual_amount is not None and (
        not actual_amount.is_finite() or not 0 <= actual_amount <= usage.reserved_amount
        or actual_amount != actual_amount.quantize(PRECISION)
        or (usage.kind == "fixture" and actual_amount != 0)
    ):
        raise ValueError("Invalid settlement amount")
    job.reserved_cost -= usage.reserved_amount
    if actual_amount is None:
        usage.status = "released"
        return
    usage.status = "settled"
    usage.actual_amount = actual_amount
    job.actual_cost += actual_amount
    if usage.kind == "fixture":
        if count_fixture:
            job.fixture_call_count += 1
    else:
        job.external_call_count += 1
