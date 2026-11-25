"""Fixed-origin statistical data adapters. Aggregate rows never become shipments."""
import os
from datetime import datetime, timezone
from typing import Annotated, Literal, Protocol
from urllib.error import URLError
from urllib.parse import urlencode

from fastapi import HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from .auth import CurrentUser
from .deepseek import DeepSeekError
from .open_reference import load_json
from .trade_import import HS
from .trade_routes import router

COMTRADE = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"
CENSUS = "https://api.census.gov/data/timeseries/intltrade"
EUROSTAT = "https://ec.europa.eu/eurostat/api/comext/dissemination/statistics/1.0/data/DS-045409"


class EnterpriseTradeProvider(Protocol):
    """Future licensed CBP, ImportYeti and Volza connectors supply the documented CSV contract."""

    def fetch_increment(self, cursor: str | None) -> tuple[str, str | None]: ...


class OfficialQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider: Literal["comtrade", "census", "eurostat"] = "comtrade"
    hs_code: str = Field(pattern=HS)
    direction: Literal["import", "export"] = "import"
    period: str = Field(pattern=r"^(?:19[89][0-9]|20[0-9]{2})(?:-(?:0[1-9]|1[0-2]))?$")
    reporter: str = Field(pattern=r"^(?:[A-Z]{2}|[0-9]{1,3})$")
    partner: str = Field(pattern=r"^(?:[A-Z]{2}|[0-9]{1,4})$")


def comtrade(q):
    if len(q.period) != 4 or not q.reporter.isdigit() or not q.partner.isdigit() or len(q.hs_code) > 6:
        raise HTTPException(422, "Comtrade requires a year, numeric reporter and partner, and HS2/4/6")
    params = {"period": q.period, "reporterCode": q.reporter, "partnerCode": q.partner,
              "cmdCode": q.hs_code, "flowCode": "M" if q.direction == "import" else "X",
              "partner2Code": 0, "customsCode": "C00", "motCode": 0, "maxRecords": 500}
    data = load_json(COMTRADE, params)["data"]
    return COMTRADE, params, [{
        "period": str(row["period"]), "reporter": str(row["reporterCode"]), "partner": str(row["partnerCode"]),
        "hs_code": row["cmdCode"], "hs_version": row.get("classificationCode"), "product": row.get("cmdDesc"),
        "amount": row.get("primaryValue"), "currency": "USD", "quantity": row.get("netWgt"),
        "quantity_unit": "KG", "original_classification": row.get("isOriginalClassification"),
    } for row in data], len(data) >= 500


def census(q):
    if len(q.period) != 7 or q.reporter != "US" or not q.partner.isdigit() or len(q.hs_code) not in (2, 4, 6, 10):
        raise HTTPException(422, "Census requires a month, reporter US, numeric Census partner code and HS2/4/6/10")
    key = os.environ.get("CENSUS_API_KEY")
    if not key:
        raise HTTPException(503, "Census API key is unavailable")
    importing = q.direction == "import"
    code = "I_COMMODITY" if importing else "E_COMMODITY"
    value = "GEN_VAL_MO" if importing else "ALL_VAL_MO"
    base = f"{CENSUS}/{q.direction}s/hs"
    params = {"get": f"{code}_SDESC,{value}", "time": q.period, "CTY_CODE": q.partner, code: q.hs_code}
    payload = load_json(base, {**params, "key": key})
    rows = [dict(zip(payload[0], row)) for row in payload[1:]] if payload else []
    return base, params, [{
        "period": q.period, "reporter": "US", "partner": q.partner, "hs_code": row[code],
        "hs_version": f"{'HTS' if importing else 'Schedule-B'}-{q.period[:4]}",
        "product": row[f"{code}_SDESC"], "amount": int(row[value]) if row[value] else None, "currency": "USD",
        "quantity": None, "quantity_unit": None,
    } for row in rows], False


def eurostat(q):
    if not (q.reporter.isalpha() and q.partner.isalpha()) or len(q.hs_code) > 8:
        raise HTTPException(422, "Eurostat requires two-letter reporter and partner codes and HS2/4/6 or CN8")
    params = {"freq": "A" if len(q.period) == 4 else "M", "reporter": q.reporter, "partner": q.partner,
              "product": q.hs_code, "flow": "1" if q.direction == "import" else "2",
              "indicators": "VALUE_IN_EUROS", "time": q.period}
    payload = load_json(EUROSTAT, params)
    if payload.get("error") or any(size > 1 for size in payload["size"]):
        raise ValueError("Unexpected Eurostat dataset")
    values = payload["value"]
    amount = values.get("0") if isinstance(values, dict) else next(iter(values), None)
    return EUROSTAT, params, [{
        "period": q.period, "reporter": q.reporter, "partner": q.partner, "hs_code": q.hs_code,
        "hs_version": f"CN-{q.period[:4]}", "product": None, "amount": amount, "currency": "EUR",
        "quantity": None, "quantity_unit": None,
    }] if amount is not None else [], False


@router.get("/official")
def official(user: CurrentUser, q: Annotated[OfficialQuery, Query()]):
    try:
        base, params, rows, truncated = {"comtrade": comtrade, "census": census, "eurostat": eurostat}[q.provider](q)
    except (URLError, TimeoutError, DeepSeekError, ValueError, KeyError, TypeError, IndexError):
        raise HTTPException(502, "Official provider unavailable or returned an unexpected response") from None
    return {"scope": "aggregate", "provider": q.provider, "source_url": base + "?" + urlencode(params),
            "retrieved_at": datetime.now(timezone.utc), "truncated": truncated,
            "items": [{**row, "direction": q.direction} for row in rows]}
