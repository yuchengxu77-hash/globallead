"""Normalisation ops and label/value mining."""

from __future__ import annotations

from globallead_templates.config.models import NormalizeOp
from globallead_templates.dom.document import HtmlDocument
from globallead_templates.extract.table import collect_pairs, find_pair, norm_label
from globallead_templates.extract.transforms import OpContext, apply_ops, compile_ops


def run_ops(value, ops, *, is_list=False):
    compiled = compile_ops([NormalizeOp.model_validate(op) for op in ops])
    return apply_ops(value, compiled, OpContext(), is_list=is_list)


def test_collapse_and_strip():
    assert run_ops("  ACME \n Ltd.  ", ["collapse_ws", "strip"]) == "ACME Ltd."


def test_strip_prefixes_and_suffixes():
    assert run_ops("Headquarters: Leeds", [{"op": "strip_prefixes", "args": {"values": ["Headquarters:"]}}]) == "Leeds"
    assert run_ops("ACME Ltd. (formerly ACME AG)", ["remove_parenthetical"]) == "ACME Ltd."
    assert run_ops("Leeds, United Kingdom", [{"op": "take_part", "args": {"pattern": "[,，]", "index": 0}}]) == "Leeds"


def test_phone_normalisation():
    assert run_ops("Tel: +49 (30) 1234-5678", ["phone_normalize"]) == "+493012345678"
    assert run_ops("0049 30 1234 5678", ["phone_normalize"]) == "+493012345678"
    # Not a phone number: keep the readable original instead of inventing digits.
    assert run_ops("call us", ["phone_normalize"]) == "call us"


def test_country_names_to_iso():
    assert run_ops("Germany", ["country_code"]) == "DE"
    assert run_ops("Stuttgart, Germany", ["country_code"]) == "DE"
    assert run_ops("中国", ["country_code"]) == "CN"
    assert run_ops("上海市，中国", ["country_code"]) == "CN"
    assert run_ops("de", ["country_code"]) == "DE"


def test_dates():
    assert run_ops("2026-03-05", ["date_iso"]) == "2026-03-05"
    assert run_ops("05.03.2026", ["date_iso"]) == "2026-03-05"
    assert run_ops("2026年12月9日", ["date_iso"]) == "2026-12-09"
    assert run_ops("March 5, 2026", ["date_iso"]) == "2026-03-05"
    assert run_ops("2026年12月9日 09:30", ["datetime_iso"]) == "2026-12-09T09:30:00"
    assert run_ops("not a date", ["date_iso"]) == ""


def test_numbers_and_currency():
    assert run_ops("2,400 employees", ["number_normalize", "integer"]) == "2400"
    assert run_ops("1,280万元", ["number_normalize"]) == "12800000"
    assert run_ops("€1.2 billion", ["number_normalize"]) == "1200000000"
    assert run_ops("1,280万元", ["currency_code"]) == "CNY"
    assert run_ops("€ 1,200,000", ["currency_code"]) == "EUR"


def test_urls():
    assert run_ops("https://www.acme.example/about?utm_source=x#team", ["url_clean", "url_origin"]) == "https://www.acme.example"
    assert run_ops("acme-motors.de", ["url_absolutize", "url_origin"]) == "https://acme-motors.de"
    doc = HtmlDocument('<html><head><base href="https://acme.example/"></head><body></body></html>', "https://acme.example/")
    compiled = compile_ops([NormalizeOp(op="url_absolutize")])
    from globallead_templates.extract.transforms import OpContext

    assert apply_ops("/kontakt", compiled, OpContext(doc=doc), is_list=False) == "https://acme.example/kontakt"


def test_list_normalisation_with_slash_separator():
    assert run_ops("Brake systems / Racing brakes", ["split_list", "dedupe_list"], is_list=True) == [
        "Brake systems",
        "Racing brakes",
    ]
    assert run_ops(["A", "A", "B"], ["dedupe_list", "limit"], is_list=True) == ["A", "B"]


def test_table_pairs_table_dl_inline_and_heading():
    html = """
    <html><body>
      <table><tr><th>Founded</th><td>1987</td></tr>
             <tr><th>Headquarters:</th><td>Leeds, United Kingdom</td></tr></table>
      <dl><div><dt>Employees</dt><dd>2,400</dd></div></dl>
      <p><strong>Certifications:</strong> ISO 9001:2015</p>
      <h2>Qualification requirements</h2>
      <ul><li>Independent legal entity</li><li>No major violations</li></ul>
    </body></html>
    """
    doc = HtmlDocument(html, "https://x.example")
    pairs = collect_pairs(doc)
    labels = {pair.label: pair.value for pair in pairs}
    assert labels["founded"] == "1987"
    assert labels["headquarters"] == "Leeds, United Kingdom"
    assert labels["employees"] == "2,400"
    assert labels["certifications"] == "ISO 9001:2015"
    assert labels["qualification requirements"] == "Independent legal entity；No major violations"
    match, quality = find_pair(pairs, ["Headquarters"])
    assert quality == 1.0
    assert match.raw_label.startswith("Headquarters")


def test_table_row_column_lookup():
    html = """
    <html><body><table>
      <thead><tr><th>Exhibitor</th><th>Booth</th><th>Country</th></tr></thead>
      <tbody><tr class="exhibitor-row"><td>Brembo S.p.A.</td><td>A12</td><td>Italy</td></tr></tbody>
    </table></body></html>
    """
    doc = HtmlDocument(html, "https://x.example")
    row = doc.css("tr.exhibitor-row")[0]
    from globallead_templates.extract.table import row_column_value

    pair, quality = row_column_value(row, ["Booth"])
    assert pair.value == "A12"
    assert quality == 1.0


def test_unknown_op_is_rejected():
    from globallead_templates.errors import StrategyError

    try:
        compile_ops([NormalizeOp(op="run_python", args={"code": "1+1"})], field_key="company.x")
    except StrategyError as exc:
        assert "unknown normalise op" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("unknown op was accepted")


def test_norm_label_strips_punctuation():
    assert norm_label("  Headquarters:  ") == "headquarters"
    assert norm_label("成立时间：") == "成立时间"
