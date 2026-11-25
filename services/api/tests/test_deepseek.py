import os

import pytest

from app import deepseek


def test_unlimited_settings_and_disabled_operation(monkeypatch):
    monkeypatch.delenv("DEEPSEEK_ENABLED", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY_FILE", raising=False)
    status = deepseek.configuration()
    assert not status["enabled"]
    assert status["daily_budget"] is status["monthly_budget"] is None
    assert status["concurrency_limit"] is status["output_token_limit"] is None
    with pytest.raises(deepseek.DeepSeekError, match="disabled"):
        deepseek.available_models()


def test_web_credential_is_replaced_and_never_returned(monkeypatch, tmp_path):
    path = tmp_path / "secret"
    monkeypatch.setenv("DEEPSEEK_CONFIG_OWNER", "qa@example.com")
    monkeypatch.setenv("DEEPSEEK_API_KEY_FILE", str(path))
    fake = "sk-" + "fixture" * 4
    assert deepseek.configuration()["key_configured"] is False
    deepseek.save_credential(fake)
    assert path.read_text() == fake
    if os.name == "posix":
        assert path.stat().st_mode & 0o077 == 0
    assert deepseek.configuration()["key_configured"] is True
    assert fake not in repr(deepseek.configuration())
    with pytest.raises(deepseek.DeepSeekError, match="invalid_credential"):
        deepseek.save_credential("invalid")
    assert path.read_text() == fake


def test_explicit_models_and_usage(monkeypatch):
    def transport(path, data):
        assert path == "/chat/completions"
        assert data["model"] == "deepseek-v4-pro"
        assert data["thinking"] == {"type": "enabled"}
        assert data["reasoning_effort"] == "low"
        assert data["max_tokens"] == 3600
        assert data["response_format"] == {"type": "json_object"}
        return {"choices": [{"finish_reason": "stop", "message": {"content": "{}"}}],
                "usage": {"total_tokens": 19, "prompt_cache_hit_tokens": 7, "private": "ignored"}}

    monkeypatch.setattr(deepseek, "_request", transport)
    result = deepseek.complete_json("JSON response", {"product": "fixture"}, model="deepseek-v4-pro",
                                    thinking=True, output_tokens=1200)
    assert result.usage == {"total_tokens": 19, "prompt_cache_hit_tokens": 7}


def test_truncated_output_cannot_be_used(monkeypatch):
    monkeypatch.setattr(deepseek, "_request", lambda *_: {
        "choices": [{"finish_reason": "length", "message": {"content": "{}"}}],
        "usage": {"completion_tokens": 12, "completion_tokens_details": {"reasoning_tokens": 10}},
    })
    recorded = []
    with pytest.raises(deepseek.DeepSeekError, match="incomplete_response"):
        deepseek.complete_json("JSON response", {}, output_tokens=12, on_usage=recorded.append)
    assert recorded == [{"completion_tokens": 12, "reasoning_tokens": 10}]


def test_search_permission_and_grouped_sources(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_SEARCH_ENABLED", "true")
    monkeypatch.delenv("DEEPSEEK_SEARCH_USE_APPROVED", raising=False)
    with pytest.raises(deepseek.DeepSeekError, match="search_not_enabled"):
        deepseek.search_sources("automotive parts", 10)
    monkeypatch.setenv("DEEPSEEK_SEARCH_USE_APPROVED", "true")

    def transport(path, body):
        assert path == "/v1/tools/search"
        assert body == {"query": "automotive parts", "count": 10, "need_content": False}
        return {"results": [{"url": url, "title": "Source"} for url in (
            "https://www.example.com/parts#details", "https://www.example.com/parts",
            "https://example.com/company", "http://127.0.0.1/control", "javascript:alert(1)",
        )]}

    monkeypatch.setattr(deepseek, "_request", transport)
    result = deepseek.search_sources("automotive parts", 10)
    assert result["supplier_reported_results"] == 5
    assert [item["domain"] for item in result["candidates"]] == ["example.com"]
    assert [item["url"] for item in result["candidates"][0]["sources"]] == [
        "https://www.example.com/parts", "https://example.com/company",
    ]


def test_usage_is_persistent_and_org_scoped(app_with_accounts, setup_database):
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app.deepseek_usage import record_usage, totals
    from app.models import User

    with Session(setup_database) as db:
        alpha, beta = db.scalars(select(User).order_by(User.email)).all()
        org, other = alpha.organization_id, beta.organization_id
        record_usage(db, alpha, "draft", model="deepseek-flash", usage={
            "prompt_tokens": 100, "prompt_cache_hit_tokens": 80,
            "prompt_cache_miss_tokens": 20, "completion_tokens": 10,
        })
        record_usage(db, alpha, "search", billable_search=True)
        db.commit()
    with Session(setup_database) as db:
        result = totals(db, org)
        assert (result["model_calls"], result["billable_searches_reported"]) == (1, 1)
        assert result["known_cache_hit_ratio"] == 0.8
        assert result["estimated_cache_savings_cny"]["off_peak"] == "0.0000784"
        assert totals(db, other)["model_calls"] == 0
