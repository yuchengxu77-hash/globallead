"""Template corpus, benchmark thresholds and sample-corpus integrity."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from globallead_templates import TemplateEngine
from globallead_templates.bench.runner import run_benchmark
from globallead_templates.output.canonical import is_canonical

EXPECTED_KINDS = {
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


def test_every_template_field_is_canonical(registry):
    for template in registry.list():
        for field in template.fields:
            assert is_canonical(field.key), f"{template.template.id}: {field.key}"


def test_every_template_declares_a_required_field(registry):
    for template in registry.list():
        assert any(field.required for field in template.fields), template.template.id


def test_templates_declare_their_locales(registry):
    for template in registry.list():
        assert template.template.locales, template.template.id
        assert template.template.requires_engine


def test_matches_cover_every_kind(registry):
    kinds = {template.template.kind for template in registry.list()}
    assert kinds == EXPECTED_KINDS
    for template in registry.list():
        assert template.match is not None, template.template.id
        assert template.match.any_of, template.template.id


@pytest.fixture(scope="module")
def benchmark(samples_dir):
    return run_benchmark(samples_dir)


def test_benchmark_classic_and_revamp_accuracy(benchmark):
    variants = benchmark.by_variant()
    assert variants["classic"]["accuracy"] >= 0.98, variants["classic"]
    assert variants["revamp"]["accuracy"] >= 0.95, variants["revamp"]


def test_benchmark_unlabelled_prose_is_reported_not_hidden(benchmark):
    """The terse variant is the honest generalisation check."""
    variants = benchmark.by_variant()
    assert "terse" in variants
    assert variants["terse"]["accuracy"] < variants["classic"]["accuracy"]
    assert variants["terse"]["accuracy"] >= 0.30, variants["terse"]


def test_benchmark_overall_and_completeness(benchmark):
    totals = benchmark.totals
    assert totals["samples"] >= 30
    assert totals["accuracy"] >= 0.80
    assert totals["completeness"] >= 0.45


def test_revamp_retention(benchmark):
    recovery = benchmark.revamp_recovery()
    assert recovery["ratio"] >= 0.95
    assert all(item["retained"] >= 0.8 for item in recovery["per_kind"].values())


def test_fallback_strategies_do_the_adaptation_work(benchmark):
    variants = benchmark.by_variant()
    assert variants["revamp"]["fallback_fields"] > variants["classic"]["fallback_fields"]


def test_template_selection(benchmark):
    selection = benchmark.to_dict()["template_selection"]
    assert selection["total"] == benchmark.totals["samples"]
    assert selection["accuracy"] >= 0.9, selection


def test_no_expected_field_is_always_wrong(benchmark):
    diagnostics = benchmark.field_diagnostics()
    broken = [entry for entry in diagnostics if entry["wrong"] == entry["attempts"] and entry["attempts"] > 2]
    assert not broken, broken


def test_sample_corpus_is_reproducible(samples_dir, repo_root):
    import importlib
    import sys

    for path in (str(repo_root / "src"), str(repo_root)):
        if path not in sys.path:
            sys.path.insert(0, path)
    build = importlib.import_module("samples.build_samples")
    problems = build.build(samples_dir, check=True)
    assert problems == [], problems


def test_manifest_matches_files(samples_dir, manifest):
    for entry in manifest:
        html = samples_dir / entry["html"]
        expected = samples_dir / entry["expected"]
        assert html.exists() and expected.exists(), entry
        data = json.loads(expected.read_text(encoding="utf-8"))
        assert len(data) == entry["expected_fields"]
        assert entry["variant"] in {"classic", "revamp", "terse"}


def test_each_kind_has_a_classic_sample(manifest):
    kinds = {entry["kind"] for entry in manifest if entry["variant"] == "classic"}
    assert kinds == EXPECTED_KINDS


def test_engine_runs_every_template_on_every_sample(registry, samples_dir, manifest):
    templates = {template.template.kind: template for template in registry.list()}
    for entry in manifest:
        html = (samples_dir / entry["html"]).read_text(encoding="utf-8")
        from globallead_templates import HtmlDocument

        result = TemplateEngine(templates[entry["kind"]]).run(HtmlDocument(html, entry["url"]))
        assert result.elapsed_ms >= 0
        assert result.template.template.id == templates[entry["kind"]].template.id
        # Every field must have evidence, even when the value is missing.
        for field in templates[entry["kind"]].fields:
            key = field.key
            if templates[entry["kind"]].output.mode == "list" and field.scope == "item":
                assert all(any(item.evidence) for item in result.items)
            else:
                assert key in result.evidence
