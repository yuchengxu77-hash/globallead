"""The constrained AI configuration grammar."""

from __future__ import annotations

import json

import pytest

from globallead_templates import HtmlDocument
from globallead_templates.ai.constraints import (
    DraftTemplate,
    describe_grammar,
    draft_to_template,
    scan_payload,
    validate_draft,
)
from globallead_templates.ai.llm import ScriptedBackend, propose_with_llm
from globallead_templates.ai.proposer import propose_from_html
from globallead_templates.errors import ConfigSecurityError, TemplateValidationError

VALID_DRAFT = {
    "template_id": "acme_generic",
    "kind": "generic_corporate",
    "title": "ACME draft",
    "locale": "en",
    "fields": [
        {
            "key": "company.legal_name",
            "type": "string",
            "required": True,
            "strategies": [{"source": "css", "selector": "h1.company-name"}],
        }
    ],
}


def test_valid_draft_is_accepted_and_promoted():
    draft = validate_draft(VALID_DRAFT)
    assert isinstance(draft, DraftTemplate)
    config = draft_to_template(draft)
    assert config.template.status == "draft"
    assert config.template.version == "0.1.0"
    assert config.fields[0].key == "company.legal_name"


@pytest.mark.parametrize(
    "payload",
    [
        {"template_id": "x1", "kind": "oem", "title": "t", "fields": [{"key": "company.legal_name", "strategies": [{"source": "css", "selector": "h1"}], "code": "os.system('x')"}]},
        {"template_id": "x2", "kind": "oem", "title": "t", "fields": [{"key": "company.legal_name", "strategies": [{"source": "css", "selector": "h1", "extract": "text", "postprocess": "eval(x)"}]}]},
    ],
)
def test_unknown_keys_are_rejected(payload):
    with pytest.raises((ConfigSecurityError, TemplateValidationError)):
        validate_draft(payload)


@pytest.mark.parametrize(
    "selector",
    [
        "h1 {{ config.secret }}",
        "h1[data-x='__import__(\"os\")']",
        "a[href^='javascript:alert(1)']",
        "<script>alert(1)</script>",
        "h1",
    ],
)
def test_code_like_selectors_are_rejected(selector):
    # A normal selector passes; the code-like variants must not.
    payload = json.loads(json.dumps(VALID_DRAFT))
    payload["fields"][0]["strategies"][0]["selector"] = selector
    if selector == "h1":
        assert validate_draft(payload)
        return
    with pytest.raises(ConfigSecurityError):
        validate_draft(payload)


def test_scan_payload_reports_all_violations():
    violations = scan_payload(
        {"a": "eval('1')", "b": {"__import__": "os"}, "c": ["{{ x }}"]}
    )
    assert len(violations) >= 3


def test_non_canonical_path_is_rejected():
    payload = json.loads(json.dumps(VALID_DRAFT))
    payload["fields"][0]["key"] = "company.made_up_field"
    with pytest.raises(ConfigSecurityError) as excinfo:
        validate_draft(payload)
    violations = excinfo.value.detail["violations"]
    assert any("canonical" in violation for violation in violations)


def test_unsafe_regex_is_rejected():
    payload = json.loads(json.dumps(VALID_DRAFT))
    payload["fields"][0]["strategies"] = [
        {"source": "regex_text", "pattern": "(a+)+$"}
    ]
    with pytest.raises(ConfigSecurityError):
        validate_draft(payload)


def test_unknown_normalise_op_is_rejected():
    payload = json.loads(json.dumps(VALID_DRAFT))
    payload["fields"][0]["normalize"] = [{"op": "execute_shell", "args": {"cmd": "id"}}]
    with pytest.raises(ConfigSecurityError):
        validate_draft(payload)


def test_grammar_is_described_for_a_model():
    grammar = describe_grammar()
    assert "canonical_paths" in grammar
    assert "draft_schema" in grammar
    assert "jsonld" in grammar["sources"]
    assert any(path["path"] == "company.legal_name" for path in grammar["canonical_paths"])


def test_llm_route_accepts_a_clean_response():
    html = "<html><body><h1 class='company-name'>ACME Ltd.</h1></body></html>"
    backend = ScriptedBackend(json.dumps(VALID_DRAFT))
    proposal = propose_with_llm(HtmlDocument(html, "https://acme.example"), "generic_corporate", backend)
    assert proposal.config.fields[0].key == "company.legal_name"
    assert backend.calls and "untrusted page content" in backend.calls[0]


def test_llm_route_refuses_code_from_the_model():
    html = "<html><body><h1>ACME</h1></body></html>"
    malicious = {
        "template_id": "evil",
        "kind": "generic_corporate",
        "title": "evil",
        "fields": [
            {
                "key": "company.legal_name",
                "strategies": [
                    {"source": "css", "selector": "h1", "extract": "text", "run": "eval(input())"}
                ],
            }
        ],
    }
    backend = ScriptedBackend(json.dumps(malicious))
    with pytest.raises((ConfigSecurityError, TemplateValidationError)):
        propose_with_llm(HtmlDocument(html, "https://acme.example"), "generic_corporate", backend)


def test_llm_route_refuses_non_json():
    backend = ScriptedBackend("Sure! Here is the template: h1.company-name")
    with pytest.raises(ConfigSecurityError):
        propose_with_llm(HtmlDocument("<html><body><h1>x</h1></body></html>", "https://x.example"), "generic_corporate", backend)


def test_dom_proposer_emits_a_runnable_draft(samples_dir):
    html = (samples_dir / "html" / "automotive_oem_de.revamp.html").read_text(encoding="utf-8")
    proposal = propose_from_html(html, "https://www.aurelia-motors.example", "oem")
    assert proposal.config.template.status == "draft"
    assert proposal.coverage > 0.5
    assert any(item.kept > 0 for item in proposal.rationale)
    # It must actually extract, not just look plausible.
    from globallead_templates import TemplateEngine

    result = TemplateEngine(proposal.config).run(
        HtmlDocument(html, "https://www.aurelia-motors.example")
    )
    assert result.values["company.legal_name"] == "Aurelia Motors AG"
