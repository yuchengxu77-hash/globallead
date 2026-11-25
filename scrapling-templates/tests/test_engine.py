"""Engine behaviour: strategy fallback, validation gate, conflicts, evidence, list mode."""

from __future__ import annotations

import json

import pytest

from globallead_templates import HtmlDocument, TemplateConfig, TemplateEngine


def template(fields: list[dict], *, mode: str = "single", base: str | None = None) -> TemplateConfig:
    payload = {
        "template": {
            "id": "unit_test",
            "version": "1.0.0",
            "kind": "generic_corporate",
            "title": "unit",
        },
        "fields": fields,
    }
    if mode == "list":
        payload["output"] = {"mode": "list", "base_selector": base, "max_items": 50}
    return TemplateConfig.model_validate(payload)


def run(html: str, config: TemplateConfig, url: str = "https://acme.example/about"):
    return TemplateEngine(config).run(HtmlDocument(html, url))


def test_first_strategy_wins_and_records_evidence():
    html = """
    <html><head><script type="application/ld+json">
    {"@type":"Organization","legalName":"ACME Ltd."}
    </script></head><body><h1 class="company-name">ACME</h1></body></html>
    """
    config = template(
        [
            {
                "key": "company.legal_name",
                "type": "string",
                "required": True,
                "strategies": [
                    {"source": "jsonld", "ld_type": "Organization", "ld_path": "legalName"},
                    {"source": "css", "selector": "h1.company-name"},
                ],
            }
        ]
    )
    result = run(html, config)
    assert result.values["company.legal_name"] == "ACME Ltd."
    evidence = result.evidence["company.legal_name"]
    assert evidence.source == "jsonld"
    assert evidence.strategy_rank == 0
    assert evidence.confidence >= 0.9
    assert result.quality.required_ok is True


def test_invalid_value_falls_through_to_next_strategy():
    html = """
    <html><body>
      <h1 class="company-name">Home</h1>
      <table><tr><th>Company name</th><td>ACME Ltd.</td></tr></table>
    </body></html>
    """
    config = template(
        [
            {
                "key": "company.legal_name",
                "type": "string",
                "validate": {"reject_patterns": ["(?i)^home$"]},
                "strategies": [
                    {"source": "css", "selector": "h1.company-name"},
                    {"source": "table", "labels": {"default": ["Company name"]}},
                ],
            }
        ]
    )
    result = run(html, config)
    assert result.values["company.legal_name"] == "ACME Ltd."
    evidence = result.evidence["company.legal_name"]
    assert evidence.strategy_rank == 1
    assert evidence.rejected[0].reason == "rejected_pattern"


def test_conflict_is_reported_not_overwritten():
    html = """
    <html><head><script type="application/ld+json">
    {"@type":"Organization","name":"ACME Legal Ltd."}
    </script></head>
    <body><h1 class="org-name">ACME</h1></body></html>
    """
    config = template(
        [
            {
                "key": "company.legal_name",
                "type": "string",
                "strategies": [
                    {"source": "jsonld", "ld_type": "Organization", "ld_path": "name"},
                    {"source": "css", "selector": "h1.org-name"},
                ],
            }
        ]
    )
    result = run(html, config)
    assert result.values["company.legal_name"] == "ACME Legal Ltd."
    evidence = result.evidence["company.legal_name"]
    assert evidence.status == "conflict"
    assert result.quality.conflicts
    alternative = result.quality.conflicts[0].alternatives[0]
    assert alternative["value"] == "ACME"


def test_missing_required_field_blocks_required_ok():
    html = "<html><body><p>nothing here</p></body></html>"
    config = template(
        [
            {
                "key": "company.legal_name",
                "type": "string",
                "required": True,
                "strategies": [{"source": "css", "selector": "h1.company-name"}],
            }
        ]
    )
    result = run(html, config)
    assert result.quality.required_ok is False
    assert result.quality.missing_required == ["company.legal_name"]
    assert result.evidence["company.legal_name"].status == "missing"


def test_snippet_offsets_point_at_the_value():
    html = "<html><body><p>Intro</p><h1 class='company-name'>ACME Ltd.</h1></body></html>"
    config = template(
        [
            {
                "key": "company.legal_name",
                "type": "string",
                "strategies": [{"source": "css", "selector": "h1.company-name"}],
            }
        ]
    )
    result = run(html, config)
    evidence = result.evidence["company.legal_name"]
    assert evidence.snippet and "ACME Ltd." in evidence.snippet
    assert evidence.document_path.startswith("/")
    text = result.document.visible_text
    assert text[evidence.match_start : evidence.match_end] == "ACME Ltd."


def test_all_flag_collects_a_list():
    html = """
    <html><body><ul class="brands"><li>Alpha</li><li>Beta</li></ul></body></html>
    """
    config = template(
        [
            {
                "key": "company.brand_names",
                "type": "list[string]",
                "normalize": ["dedupe_list"],
                "strategies": [{"source": "css", "selector": "ul.brands li", "all": True}],
            }
        ]
    )
    result = run(html, config)
    assert result.values["company.brand_names"] == ["Alpha", "Beta"]


def test_list_mode_scopes_items_and_keeps_document_fields():
    html = """
    <html><head><script type="application/ld+json">
    {"@type":"Organization","name":"Directory Owner Ltd."}
    </script></head>
    <body>
      <h1>Automechanika 2026</h1>
      <table>
        <thead><tr><th>Exhibitor</th><th>Booth</th></tr></thead>
        <tbody>
          <tr class="exhibitor-row"><td>Alpha Brakes</td><td>A1</td></tr>
          <tr class="exhibitor-row"><td>Beta Lights</td><td>B2</td></tr>
        </tbody>
      </table>
    </body></html>
    """
    config = template(
        [
            {
                "key": "show.name",
                "type": "string",
                "scope": "document",
                "strategies": [
                    {"source": "css", "selector": "h1"},
                    {"source": "jsonld", "ld_type": "Organization", "ld_path": "name"},
                ],
            },
            {
                "key": "company.legal_name",
                "type": "string",
                "required": True,
                "strategies": [
                    {"source": "css", "selector": "h2"},
                    {"source": "jsonld", "ld_type": "Organization", "ld_path": "name"},
                    {"source": "table", "labels": {"default": ["Exhibitor"]}},
                ],
            },
            {
                "key": "exhibitor.booth",
                "type": "string",
                "strategies": [{"source": "table", "labels": {"default": ["Booth"]}}],
            },
        ],
        mode="list",
        base="tr.exhibitor-row",
    )
    result = run(html, config)
    assert result.values["show.name"] == "Automechanika 2026"
    assert [item.values["company.legal_name"] for item in result.items] == [
        "Alpha Brakes",
        "Beta Lights",
    ]
    assert [item.values["exhibitor.booth"] for item in result.items] == ["A1", "B2"]
    # The page's own organisation must not leak into every item.
    assert all("Directory Owner" not in json.dumps(item.values) for item in result.items)
    assert result.quality.required_ok is True


def test_expected_type_is_coerced():
    html = """
    <html><body>
      <table><tr><th>Employees</th><td>2,400</td></tr>
      <tr><th>Founded</th><td>1987</td></tr></table>
    </body></html>
    """
    config = template(
        [
            {
                "key": "company.employee_count",
                "type": "integer",
                "normalize": ["number_normalize", "integer"],
                "strategies": [{"source": "table", "labels": {"default": ["Employees"]}}],
            },
            {
                "key": "company.founded_year",
                "type": "integer",
                "normalize": ["integer"],
                "strategies": [{"source": "table", "labels": {"default": ["Founded"]}}],
            },
        ]
    )
    result = run(html, config)
    assert result.values["company.employee_count"] == 2400
    assert result.values["company.founded_year"] == 1987
    document = result.to_dict()
    assert document["company"]["employee_count"] == 2400


def test_regex_text_falls_back_from_main_text_to_visible_text():
    html = """
    <html><body><main><p>Company profile text that is long enough to be main content.</p></main>
    <footer><p>Founded in 1902 by the Bauerwerk family.</p></footer></body></html>
    """
    config = template(
        [
            {
                "key": "company.founded_year",
                "type": "integer",
                "normalize": ["integer"],
                "strategies": [
                    {
                        "source": "regex_text",
                        "pattern": "founded in ((?:18|19|20)\\d{2})",
                    }
                ],
            }
        ]
    )
    result = run(html, config)
    assert result.values["company.founded_year"] == 1902
    assert result.evidence["company.founded_year"].note in {"main_text", "visible_text"}


def test_deterministic_across_runs():
    html = "<html><body><h1 class='company-name'>ACME</h1></body></html>"
    config = template(
        [
            {
                "key": "company.legal_name",
                "type": "string",
                "strategies": [{"source": "css", "selector": "h1.company-name"}],
            }
        ]
    )
    first = run(html, config).values
    second = run(html, config).values
    assert first == second
