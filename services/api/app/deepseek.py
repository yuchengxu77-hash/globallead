"""Server-side DeepSeek transport for explicitly requested model operations."""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import json
import re
from tempfile import NamedTemporaryFile
from os import environ
from pathlib import Path
from typing import Literal
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from urllib.parse import urlsplit

BASE_URL = "https://api.deepseek.com"
Model = Literal["deepseek-flash", "deepseek-v4-pro"]
DEFAULT_MODEL: Model = "deepseek-flash"
DEEP_MODEL: Model = "deepseek-v4-pro"
PRICE_PER_MILLION = {
    DEFAULT_MODEL: {"off_peak": ("0.02", "1", "4"), "peak": ("0.04", "2", "8")},
    DEEP_MODEL: {"off_peak": ("0.15", "4.5", "13.5"), "peak": ("0.30", "9", "27")},
}


class DeepSeekError(Exception):
    pass


class RejectRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise DeepSeekError("unexpected_redirect")


@dataclass(frozen=True)
class Completion:
    text: str
    usage: dict[str, int]


def configuration():
    key_file = environ.get("DEEPSEEK_API_KEY_FILE")
    return {
        "provider": "deepseek",
        "base_url": BASE_URL,
        "enabled": environ.get("DEEPSEEK_ENABLED") == "true",
        "key_configured": bool(key_file and Path(key_file).is_file()),
        "default_model": DEFAULT_MODEL,
        "deep_model": DEEP_MODEL,
        "input_token_limit": None,
        "output_token_limit": None,
        "concurrency_limit": None,
        "daily_budget": None,
        "monthly_budget": None,
        "search_enabled": environ.get("DEEPSEEK_SEARCH_ENABLED") == "true"
        and environ.get("DEEPSEEK_SEARCH_USE_APPROVED") == "true",
        "unit_prices_cny_per_million": PRICE_PER_MILLION,
    }


def credential_owner():
    return environ.get("DEEPSEEK_CONFIG_OWNER", "")


def save_credential(value):
    if not isinstance(value, str) or not re.fullmatch(r"sk-[A-Za-z0-9_-]{16,240}", value):
        raise DeepSeekError("invalid_credential")
    if not credential_owner() or not environ.get("DEEPSEEK_API_KEY_FILE"):
        raise DeepSeekError("configuration_disabled")
    target = Path(environ["DEEPSEEK_API_KEY_FILE"])
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="ascii", dir=target.parent, delete=False) as file:
            temporary = Path(file.name)
            file.write(value)
        temporary.replace(target)
    except OSError:
        raise DeepSeekError("credential_storage_unavailable") from None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def cost_estimates(model: Model, usage):
    token_fields = ("prompt_cache_hit_tokens", "prompt_cache_miss_tokens", "completion_tokens")
    if any(field not in usage for field in token_fields):
        return None
    return {period: str(sum(Decimal(rate) * usage[field] for rate, field in zip(rates, token_fields))
                        / 1_000_000)
            for period, rates in PRICE_PER_MILLION[model].items()}


def _request(path, payload=None):
    config = configuration()
    if not config["enabled"] or not config["key_configured"]:
        raise DeepSeekError("disabled")
    try:
        key = Path(environ["DEEPSEEK_API_KEY_FILE"]).read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        raise DeepSeekError("credential_unavailable") from None
    if not key or any(ord(char) < 33 or ord(char) > 126 for char in key):
        raise DeepSeekError("credential_unavailable")
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode()
    request = Request(BASE_URL + path, data=data, headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json",
    })
    thinking = path == "/chat/completions" and payload is not None and payload.get("thinking") == {"type": "enabled"}
    try:
        with build_opener(ProxyHandler({}), RejectRedirect()).open(request, timeout=90 if thinking else 35) as response:
            raw = response.read(2_000_001)
        if len(raw) > 2_000_000:
            raise DeepSeekError("response_too_large")
        return json.loads(raw)
    except HTTPError as error:
        error.close()
        raise DeepSeekError(f"upstream_{error.code}") from None
    except (URLError, TimeoutError, UnicodeError, ValueError):
        raise DeepSeekError("upstream_unavailable") from None


def available_models():
    response = _request("/models")
    try:
        return sorted({entry["id"] for entry in response["data"]
                       if entry["id"] in (DEFAULT_MODEL, DEEP_MODEL)})
    except (KeyError, TypeError):
        raise DeepSeekError("invalid_response") from None


def search_sources(query, count):
    if not configuration()["search_enabled"]:
        raise DeepSeekError("search_not_enabled")
    response = _request("/v1/tools/search", {"query": query, "count": count, "need_content": False})
    if not isinstance(response, dict) or not isinstance(response.get("results"), list):
        raise DeepSeekError("invalid_response")
    grouped = {}
    for entry in response["results"]:
        if not isinstance(entry, dict) or not isinstance(url := entry.get("url"), str):
            continue
        if len(url) > 2048 or any(ord(char) <= 32 or char == "\\" for char in url):
            continue
        try:
            address = urlsplit(url)
            host = (address.hostname or "").rstrip(".").lower().removeprefix("www.")
            if (address.scheme not in {"http", "https"} or not host or len(host) > 253 or address.username is not None
                    or address.port not in (None, 80 if address.scheme == "http" else 443)
                    or not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z][a-z0-9-]*", host)
                    or host.endswith((".localhost", ".local", ".internal", ".invalid", ".test"))):
                continue
        except ValueError:
            continue
        source = {"url": address._replace(fragment="").geturl()}
        for field, limit in (("title", 240), ("snippet", 500)):
            value = entry.get(field)
            if field == "snippet":
                value = entry.get("summary") or value
            source[field] = value[:limit] if isinstance(value, str) else ""
        group = grouped.setdefault(host, {"domain": host, "sources": []})
        if not any(value["url"] == source["url"] for value in group["sources"]):
            group["sources"].append(source)
    # Only accept an explicitly denominated amount. A result count is not a price.
    reported_cost = None
    try:
        amount = Decimal(str(response.get("search_cost_cny")))
        if amount.is_finite() and amount >= 0:
            reported_cost = str(amount)
    except InvalidOperation:
        pass
    return {"candidates": list(grouped.values()), "supplier_reported_results": len(response["results"]),
            "search_cost_cny": reported_cost}


def complete_json(system, data, *, model: Model = DEFAULT_MODEL, thinking=False, output_tokens, on_usage=None):
    if model not in (DEFAULT_MODEL, DEEP_MODEL) or not 1 <= output_tokens <= 384_000:
        raise DeepSeekError("invalid_request")
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": json.dumps(data, ensure_ascii=False)},
        ],
        "thinking": {"type": "enabled" if thinking else "disabled"},
        "response_format": {"type": "json_object"},
        "max_tokens": output_tokens,
    }
    if thinking:
        # Reserve thought tokens separately from the caller's expected JSON length.
        payload["reasoning_effort"] = "low"
        payload["max_tokens"] = min(384_000, output_tokens + max(2048, 2 * output_tokens))
    result = _request("/chat/completions", payload)
    reported = result.get("usage") if isinstance(result, dict) else None
    reported = reported if isinstance(reported, dict) else {}
    usage = {key: value for key, value in reported.items()
             if key in {"prompt_tokens", "completion_tokens", "total_tokens",
                        "prompt_cache_hit_tokens", "prompt_cache_miss_tokens"}
             and type(value) is int and value >= 0}
    details = reported.get("completion_tokens_details")
    reasoning = details.get("reasoning_tokens") if isinstance(details, dict) else None
    if type(reasoning) is int and reasoning >= 0:
        usage["reasoning_tokens"] = reasoning
    if on_usage is not None:
        on_usage(usage)
    try:
        choice = result["choices"][0]
        content = choice["message"]["content"]
        if choice["finish_reason"] != "stop" or not isinstance(content, str) or not content.strip():
            raise DeepSeekError("incomplete_response")
    except (KeyError, IndexError, TypeError, AttributeError):
        raise DeepSeekError("invalid_response") from None
    return Completion(content, usage)
