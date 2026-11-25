"""Adaptive element location: anchors, text hints and declared fallbacks."""

from __future__ import annotations

from globallead_templates import HtmlDocument, TemplateConfig, TemplateEngine
from globallead_templates.extract.adaptive import (
    anchor_from_node,
    anchor_rescue,
    score_anchor,
    tag_rescue,
    text_rescue,
)


def build_template(selector: str, **strategy_extra) -> TemplateConfig:
    strategy = {"source": "css", "selector": selector, **strategy_extra}
    return TemplateConfig.model_validate(
        {
            "template": {
                "id": "adaptive_test",
                "version": "1.0.0",
                "kind": "generic_corporate",
                "title": "adaptive",
            },
            "fields": [
                {
                    "key": "company.legal_name",
                    "type": "string",
                    "required": True,
                    "strategies": [strategy],
                }
            ],
        }
    )


ORIGINAL = """
<html><body><div class="wrap"><h1 class="company-name big">ACME Ltd.</h1>
<p class="sub">Flow control</p></div></body></html>
"""

DRIFTED = """
<html><body><div class="shell"><div class="hero"><div class="inner">
<h1 class="x9f2a">ACME Ltd.</h1><p class="x1">Flow control</p>
</div></div></div></body></html>
"""


def test_anchor_is_built_from_a_matched_node():
    doc = HtmlDocument(ORIGINAL, "https://acme.example")
    anchor = anchor_from_node(doc.css("h1.company-name")[0])
    assert anchor["tag"] == "h1"
    assert "company-name" in anchor["attributes"]["class"]
    assert anchor["path"][-1] == "h1"
    assert anchor["text"].startswith("ACME")


def test_score_anchor_prefers_identical_nodes():
    doc = HtmlDocument(ORIGINAL, "https://acme.example")
    node = doc.css("h1.company-name")[0]
    anchor = anchor_from_node(node)
    score, reasons = score_anchor(anchor, node)
    assert score >= 95
    assert any(reason.startswith("text:") for reason in reasons)


def test_anchor_rescue_after_renamed_classes_and_wrappers():
    original = HtmlDocument(ORIGINAL, "https://acme.example")
    anchor = anchor_from_node(original.css("h1.company-name")[0])
    drifted = HtmlDocument(DRIFTED, "https://acme.example")
    rescues = anchor_rescue(drifted, anchor)
    assert rescues, "anchor should relocate the heading"
    assert rescues[0].text == "ACME Ltd."
    assert rescues[0].score >= 55


def test_engine_uses_anchor_and_marks_evidence_adaptive():
    original = HtmlDocument(ORIGINAL, "https://acme.example")
    anchor = anchor_from_node(original.css("h1.company-name")[0])
    config = build_template("h1.company-name", anchor=anchor)
    result = TemplateEngine(config).run(HtmlDocument(DRIFTED, "https://acme.example"))
    assert result.values["company.legal_name"] == "ACME Ltd."
    evidence = result.evidence["company.legal_name"]
    assert evidence.adaptive is True
    assert evidence.adaptive_via == "anchor"
    assert evidence.adaptive_score and evidence.adaptive_score >= 55
    assert evidence.confidence < 0.9  # rescued values are trusted less


def test_text_hint_rescue():
    config = build_template("#does-not-exist", text_hint="ACME Ltd.")
    result = TemplateEngine(config).run(HtmlDocument(DRIFTED, "https://acme.example"))
    assert result.values["company.legal_name"] == "ACME Ltd."
    assert result.evidence["company.legal_name"].adaptive_via == "text_hint"


def test_fallback_tag_rescue_prefers_main_content():
    html = """
    <html><body>
      <nav><h1>Site navigation title</h1></nav>
      <main><p>Long enough main content paragraph for the density heuristic.</p>
      <h2>Section</h2><p>More text to make main the densest region on the page.</p></main>
    </body></html>
    """
    config = build_template("#gone", fallback_tag="h2")
    result = TemplateEngine(config).run(HtmlDocument(html, "https://acme.example"))
    assert result.evidence["company.legal_name"].adaptive_via == "fallback_tag"
    assert result.values["company.legal_name"] == "Section"


def test_tag_and_text_rescue_helpers():
    doc = HtmlDocument(DRIFTED, "https://acme.example")
    assert tag_rescue(doc, "h1")[0].text == "ACME Ltd."
    assert text_rescue(doc, "ACME Ltd.")[0].score >= 50


def test_adaptive_can_be_disabled_per_strategy():
    original = HtmlDocument(ORIGINAL, "https://acme.example")
    anchor = anchor_from_node(original.css("h1.company-name")[0])
    config = build_template("h1.company-name", anchor=anchor, adaptive=False)
    result = TemplateEngine(config).run(HtmlDocument(DRIFTED, "https://acme.example"))
    assert result.values.get("company.legal_name") is None
    assert result.quality.required_ok is False
