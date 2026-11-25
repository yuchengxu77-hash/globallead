"""Template grammar, loader, inheritance and version compatibility."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from globallead_templates.config.loader import check_engine_compat, load_template
from globallead_templates.errors import (
    TemplateCompatibilityError,
    TemplateValidationError,
)
from globallead_templates.extract.engine import TemplateEngine


def test_all_ten_kinds_are_delivered(registry):
    kinds = {template.template.kind for template in registry.list()}
    assert len(registry) == 10
    assert kinds == {
        "generic_corporate",
        "oem",
        "tier1",
        "tier2",
        "dealer",
        "industrial_manufacturing",
        "machinery",
        "association",
        "exhibitor_directory",
        "procurement_notice",
    }


def test_every_template_compiles(registry):
    for template in registry.list():
        engine = TemplateEngine(template)
        assert engine.fields, template.template.id
        assert template.template.version.count(".") == 2


def test_inheritance_prepends_strategies_and_appends_ops(tmp_path, repo_root):
    child = tmp_path / "child.yaml"
    child.write_text(
        yaml.safe_dump(
            {
                "api_version": "globallead.templates/v1",
                "extends": str(repo_root / "src/globallead_templates/templates/_base_company.yaml"),
                "template": {
                    "id": "inherit_test",
                    "version": "1.0.0",
                    "kind": "generic_corporate",
                    "title": "inherit",
                },
                "fields": [
                    {
                        "key": "company.legal_name",
                        "strategies": [{"source": "css", "selector": "div.headline"}],
                        "normalize": ["upper"],
                    }
                ],
            },
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    config = load_template(child)
    field = next(item for item in config.fields if item.key == "company.legal_name")
    assert field.strategies[0].selector == "div.headline"
    assert field.strategies[0].source == "css"
    assert any(strategy.source == "jsonld" for strategy in field.strategies)
    assert field.normalize[0].op == "collapse_ws"  # base chain first
    assert field.normalize[-1].op == "upper"  # child appended


def test_unknown_key_is_rejected(tmp_path, repo_root):
    payload = yaml.safe_load(
        (repo_root / "src/globallead_templates/templates/generic_corporate.yaml").read_text(
            encoding="utf-8"
        )
    )
    payload["extends"] = str(
        repo_root / "src/globallead_templates/templates/_base_company.yaml"
    )
    payload["fields"][0]["strategies"][0]["code"] = "print(1)"
    target = tmp_path / "bad.yaml"
    target.write_text(yaml.safe_dump(payload, allow_unicode=True), encoding="utf-8")
    with pytest.raises(TemplateValidationError):
        load_template(target)


def test_json_templates_are_supported(tmp_path, repo_root):
    payload = yaml.safe_load(
        (repo_root / "src/globallead_templates/templates/generic_corporate.yaml").read_text(
            encoding="utf-8"
        )
    )
    payload["extends"] = str(
        repo_root / "src/globallead_templates/templates/_base_company.yaml"
    )
    target = tmp_path / "template.json"
    target.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    config = load_template(target)
    assert config.template.id == "generic_corporate_v1"


def test_engine_version_guard():
    check_engine_compat(">=1.0.0,<2.0.0", "1.4.2")
    with pytest.raises(TemplateCompatibilityError):
        check_engine_compat(">=2.0.0,<3.0.0", "1.4.2")
    with pytest.raises(TemplateCompatibilityError):
        check_engine_compat("banana", "1.0.0")


def test_field_keys_must_be_canonical(tmp_path):
    target = tmp_path / "bad_key.yaml"
    target.write_text(
        yaml.safe_dump(
            {
                "api_version": "globallead.templates/v1",
                "template": {
                    "id": "bad_key",
                    "version": "1.0.0",
                    "kind": "generic_corporate",
                    "title": "bad",
                },
                "fields": [
                    {
                        "key": "company.invented_field",
                        "strategies": [{"source": "css", "selector": "h1"}],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    config = load_template(target)
    with pytest.raises(Exception):
        TemplateEngine(config)


def test_strategy_requirements_are_enforced():
    from globallead_templates.config.models import Strategy

    with pytest.raises(ValueError):
        Strategy(source="css")  # no selector
    with pytest.raises(ValueError):
        Strategy(source="table")  # no labels
    with pytest.raises(ValueError):
        Strategy(source="css", selector="h1", extract="attr")  # no attribute
    with pytest.raises(ValueError):
        Strategy(source="css", selector="h1", all=True, index=0)
