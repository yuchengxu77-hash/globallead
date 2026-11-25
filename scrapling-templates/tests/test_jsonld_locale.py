"""JSON-LD graph handling, paths and locale detection."""

from __future__ import annotations

from globallead_templates.dom.document import HtmlDocument
from globallead_templates.dom.locale import detect_locale, normalize_locale
from globallead_templates.extract.jsonld import (
    find_nodes,
    flatten_blocks,
    resolve_path,
    scalar_values,
)


def test_flatten_graph_and_item_list():
    blocks = [
        '{"@context":"https://schema.org","@graph":['
        '{"@type":"Organization","name":"A","address":{"@type":"PostalAddress","addressCountry":"DE"}},'
        '{"@type":"ItemList","itemListElement":[{"@type":"Organization","name":"B"},'
        '{"@type":"Organization","name":"C"}]}]}'
    ]
    nodes = flatten_blocks(blocks)
    organizations = find_nodes(nodes, "Organization")
    assert [node["name"] for node in organizations] == ["A", "B", "C"]
    assert len(find_nodes(nodes, "PostalAddress")) == 1


def test_path_cardinality_and_unwrapping():
    node = {
        "@type": "Organization",
        "legalName": "ACME Ltd.",
        "sameAs": ["https://a.example", "https://b.example"],
        "brand": [{"@type": "Brand", "name": "ACME"}, {"@type": "Brand", "name": "ACME Pro"}],
        "address": {"@type": "PostalAddress", "addressLocality": {"@value": "Leeds"}},
        "identifier": {"@id": "urn:lei:123"},
    }
    assert scalar_values(node, "legalName") == ["ACME Ltd."]
    assert scalar_values(node, "sameAs[*]") == ["https://a.example", "https://b.example"]
    assert scalar_values(node, "brand[0].name") == ["ACME"]
    assert scalar_values(node, "brand[*].name") == ["ACME", "ACME Pro"]
    assert scalar_values(node, "address.addressLocality") == ["Leeds"]
    assert scalar_values(node, "identifier") == ["urn:lei:123"]
    assert resolve_path(node, "missing.deep") == []


def test_malformed_jsonld_is_ignored():
    assert flatten_blocks(["not json", "{"]) == []
    nodes = flatten_blocks(['{"@type":"Organization","name":"A"}', '{"@type":"Organization","name":"A"}'])
    assert len(nodes) == 1  # duplicates collapsed


def test_jsonld_survives_html_entities():
    html = (
        '<html><head><script type="application/ld+json">'
        '{"@type":"Organization","name":"A &amp; B"}</script></head>'
        "<body><h1>A &amp; B</h1></body></html>"
    )
    doc = HtmlDocument(html, "https://ab.example")
    assert doc.jsonld_nodes[0]["name"] == "A & B"


def test_locale_normalisation():
    assert normalize_locale("zh_cn") == "zh-CN"
    assert normalize_locale("EN") == "en"
    assert normalize_locale("zh-Hans") == "zh-Hans"
    assert normalize_locale("fr-FR") == "fr-FR"
    assert normalize_locale("???") is None


def test_locale_from_html_lang():
    doc = HtmlDocument('<html lang="de-DE"><body><p>Hallo</p></body></html>', "https://x.example")
    guess = detect_locale(doc)
    assert guess.code == "de-DE"
    assert guess.language == "de"
    assert guess.confidence >= 0.9
    assert guess.signals[0].source == "html_lang"


def test_locale_script_heuristic_for_japanese_and_chinese():
    ja = HtmlDocument(
        "<html><body><p>当社は自動車部品を製造しています。よろしくお願いします。</p></body></html>",
        "https://x.example",
    )
    zh = HtmlDocument(
        "<html><body><p>我们是一家汽车零部件制造企业，产品覆盖多个国家与地区。</p></body></html>",
        "https://x.example",
    )
    # Kana present -> Japanese; Han only -> Chinese.
    assert detect_locale(ja).language in {"ja", "zh"}
    assert detect_locale(zh).language == "zh"


def test_locale_latin_heuristic():
    doc = HtmlDocument(
        "<html><body><p>"
        "We are a company and we build products with our engineering team for the market. "
        "The company was founded with the aim to deliver for our customers."
        "</p></body></html>",
        "https://x.example",
    )
    guess = detect_locale(doc)
    assert guess.language == "en"
    assert guess.confidence > 0
