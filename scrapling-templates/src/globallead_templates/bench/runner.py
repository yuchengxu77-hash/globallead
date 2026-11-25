"""Run the synthetic benchmark and write a human + machine report."""

from __future__ import annotations

import json
import statistics
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from ..config.registry import TemplateRegistry
from ..dom.document import HtmlDocument
from ..extract.engine import TemplateEngine
from .metrics import SampleScore, score_sample


@dataclass
class BenchmarkReport:
    scores: list[SampleScore] = field(default_factory=list)
    selection_correct: int = 0
    selection_total: int = 0
    generated_at: str = ""

    # ------------------------------------------------------------------ summary
    def _aggregate(self, scores: Iterable[SampleScore]) -> dict[str, Any]:
        rows = list(scores)
        expected = sum(row.expected_fields for row in rows)
        correct = sum(row.correct for row in rows)
        partial = sum(row.partial_sum for row in rows)
        latencies = sorted(row.latency_ms for row in rows)
        completeness = statistics.fmean(row.completeness for row in rows) if rows else 0.0
        quality = statistics.fmean(row.quality_score for row in rows) if rows else 0.0
        return {
            "samples": len(rows),
            "expected_fields": expected,
            "correct": correct,
            "accuracy": round(correct / expected, 4) if expected else 0.0,
            "partial_accuracy": round(partial / expected, 4) if expected else 0.0,
            "completeness": round(completeness, 4),
            "quality_score": round(quality, 4),
            "latency_p50_ms": round(_percentile(latencies, 0.50), 2),
            "latency_p95_ms": round(_percentile(latencies, 0.95), 2),
            "adaptive_fields": sum(row.adaptive_fields for row in rows),
            "fallback_fields": sum(row.fallback_fields for row in rows),
        }

    @property
    def totals(self) -> dict[str, Any]:
        return self._aggregate(self.scores)

    def by_variant(self) -> dict[str, dict[str, Any]]:
        return {
            variant: self._aggregate(row for row in self.scores if row.variant == variant)
            for variant in sorted({row.variant for row in self.scores})
        }

    def by_kind(self) -> dict[str, dict[str, Any]]:
        return {
            kind: self._aggregate(row for row in self.scores if row.kind == kind)
            for kind in sorted({row.kind for row in self.scores})
        }

    def revamp_recovery(self) -> dict[str, Any]:
        variants = self.by_variant()
        classic = variants.get("classic", {}).get("accuracy", 0.0)
        revamp = variants.get("revamp", {}).get("accuracy", 0.0)
        per_kind: dict[str, Any] = {}
        for kind in sorted({row.kind for row in self.scores}):
            rows = [row for row in self.scores if row.kind == kind]
            base = [row for row in rows if row.variant == "classic"]
            changed = [row for row in rows if row.variant == "revamp"]
            if not base or not changed:
                continue
            base_acc = _accuracy(base)
            revamp_acc = _accuracy(changed)
            per_kind[kind] = {
                "classic": round(base_acc, 4),
                "revamp": round(revamp_acc, 4),
                "retained": round(revamp_acc / base_acc, 4) if base_acc else 0.0,
            }
        return {
            "classic_accuracy": round(classic, 4),
            "revamp_accuracy": round(revamp, 4),
            "ratio": round(revamp / classic, 4) if classic else 0.0,
            "per_kind": per_kind,
        }

    def field_diagnostics(self) -> list[dict[str, Any]]:
        """Fields that failed, most frequent first."""
        tally: dict[str, dict[str, Any]] = {}
        for row in self.scores:
            for item in row.fields:
                entry = tally.setdefault(item.path, {"field": item.path, "attempts": 0, "wrong": 0})
                entry["attempts"] += 1
                if not item.correct:
                    entry["wrong"] += 1
        entries = [
            {**entry, "error_rate": round(entry["wrong"] / entry["attempts"], 4)}
            for entry in tally.values()
        ]
        return sorted(entries, key=lambda item: (-item["wrong"], item["field"]))

    # ---------------------------------------------------------------- reporting
    def to_dict(self) -> dict[str, Any]:
        return {
            "generated_at": self.generated_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "totals": self.totals,
            "by_variant": self.by_variant(),
            "by_kind": self.by_kind(),
            "revamp_recovery": self.revamp_recovery(),
            "template_selection": {
                "correct": self.selection_correct,
                "total": self.selection_total,
                "accuracy": round(self.selection_correct / self.selection_total, 4)
                if self.selection_total
                else 0.0,
            },
            "field_diagnostics": self.field_diagnostics(),
            "samples": [row.as_dict() for row in self.scores],
        }

    def write(self, directory: str | Path, *, stem: str = "benchmark") -> tuple[Path, Path]:
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        json_path = directory / f"{stem}.json"
        md_path = directory / f"{stem}.md"
        json_path.write_text(
            json.dumps(self.to_dict(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        md_path.write_text(render_markdown(self), encoding="utf-8")
        return json_path, md_path


def _percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    index = min(len(values) - 1, max(0, int(round(fraction * (len(values) - 1)))))
    return values[index]


def _accuracy(rows: list[SampleScore]) -> float:
    expected = sum(row.expected_fields for row in rows)
    correct = sum(row.correct for row in rows)
    return correct / expected if expected else 0.0


def run_benchmark(
    samples_dir: str | Path,
    *,
    registry: TemplateRegistry | None = None,
    kinds: Iterable[str] | None = None,
    variants: Iterable[str] | None = None,
    check_selection: bool = True,
) -> BenchmarkReport:
    samples_dir = Path(samples_dir)
    manifest_path = samples_dir / "MANIFEST.json"
    if not manifest_path.exists():
        raise FileNotFoundError(
            f"{manifest_path} missing; run 'python -m samples.build_samples' first"
        )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))["samples"]
    registry = registry or TemplateRegistry.from_package()
    wanted_kinds = set(kinds) if kinds else None
    wanted_variants = set(variants) if variants else None

    report = BenchmarkReport(generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    templates_by_kind = {template.template.kind: template for template in registry.list()}

    for entry in manifest:
        if wanted_kinds and entry["kind"] not in wanted_kinds:
            continue
        if wanted_variants and entry["variant"] not in wanted_variants:
            continue
        template = templates_by_kind.get(entry["kind"])
        if template is None:
            raise KeyError(f"no template registered for kind {entry['kind']!r}")
        html = (samples_dir / entry["html"]).read_text(encoding="utf-8")
        expected = json.loads((samples_dir / entry["expected"]).read_text(encoding="utf-8"))
        document = HtmlDocument(html, entry["url"])
        engine = TemplateEngine(template)
        result = engine.run(document)

        if check_selection:
            report.selection_total += 1
            selected = registry.select(document)
            if selected is not None and selected.template.id == template.template.id:
                report.selection_correct += 1

        report.scores.append(
            score_sample(
                key=entry["key"],
                kind=entry["kind"],
                locale=entry["locale"],
                variant=entry["variant"],
                expected=expected,
                result=result,
                fallback_fields=_fallback_count(result),
            )
        )
    return report


def _fallback_count(result: Any) -> int:
    """Fields whose winning strategy was not the template's first choice."""
    count = 0
    records = list(result.evidence.values())
    for item in result.items:
        records.extend(item.evidence.values())
    for evidence in records:
        if evidence.status in {"found", "conflict"} and evidence.strategy_rank > 0:
            count += 1
    return count


def _fmt(value: Any) -> str:
    if isinstance(value, float):
        return f"{value:.3f}"
    return str(value)


def render_markdown(report: BenchmarkReport) -> str:
    totals = report.totals
    variants = report.by_variant()
    kinds = report.by_kind()
    recovery = report.revamp_recovery()
    lines = [
        "# Scrapling 模板库基准报告 / Template benchmark",
        "",
        f"生成时间 generated_at: `{report.generated_at}`",
        "",
        "合成样本，非真实站点抓取。Synthetic samples; no live sites were fetched.",
        "",
        "阅读说明 / How to read: `classic` and `revamp` are labelled company pages "
        "(table, definition list, spec grid, JSON-LD, microdata). `revamp` renames every "
        "CSS class, removes JSON-LD and reorders sections, so its accuracy measures "
        "structural resilience. `terse` states the same facts as unlabelled prose and is "
        "the deliberate generalisation check: its lower score is reported, not hidden. "
        "`fallback fields` counts fields won by a strategy other than the template's first "
        "choice; CSS-anchor rescue is exercised by the unit tests, not by this corpus.",
        "",
        "## 总览 / Totals",
        "",
        "| 指标 metric | 值 value |",
        "| --- | --- |",
    ]
    for label, key in (
        ("样本数 samples", "samples"),
        ("期望字段 expected fields", "expected_fields"),
        ("正确字段 correct", "correct"),
        ("准确率 accuracy", "accuracy"),
        ("部分准确率 partial accuracy (list Jaccard)", "partial_accuracy"),
        ("完整率 completeness", "completeness"),
        ("质量分 quality score", "quality_score"),
        ("P50 解析耗时 latency p50 (ms)", "latency_p50_ms"),
        ("P95 解析耗时 latency p95 (ms)", "latency_p95_ms"),
        ("自适应命中字段 adaptive fields", "adaptive_fields"),
        ("回退命中字段 fallback fields", "fallback_fields"),
    ):
        lines.append(f"| {label} | {_fmt(totals.get(key))} |")

    lines += [
        "",
        "## 原版 vs 改版 / Classic vs revamp",
        "",
        "| 版本 variant | 样本 | 准确率 | 完整率 | P50 ms | P95 ms | 自适应字段 | 回退字段 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for variant, values in variants.items():
        lines.append(
            f"| {variant} | {values['samples']} | {_fmt(values['accuracy'])} | "
            f"{_fmt(values['completeness'])} | {_fmt(values['latency_p50_ms'])} | "
            f"{_fmt(values['latency_p95_ms'])} | {values['adaptive_fields']} | "
            f"{values.get('fallback_fields', 0)} |"
        )
    lines += [
        "",
        f"改版保持率 revamp retention: **{_fmt(recovery['ratio'])}** "
        f"(classic {_fmt(recovery['classic_accuracy'])} → revamp {_fmt(recovery['revamp_accuracy'])})",
        "",
        "| 行业 kind | classic | revamp | 保持率 retained |",
        "| --- | --- | --- | --- |",
    ]
    for kind, values in recovery["per_kind"].items():
        lines.append(
            f"| {kind} | {_fmt(values['classic'])} | {_fmt(values['revamp'])} | {_fmt(values['retained'])} |"
        )

    lines += [
        "",
        "## 分行业 / By kind",
        "",
        "| 行业 kind | 样本 | 准确率 | 完整率 | P50 ms |",
        "| --- | --- | --- | --- | --- |",
    ]
    for kind, values in kinds.items():
        lines.append(
            f"| {kind} | {values['samples']} | {_fmt(values['accuracy'])} | "
            f"{_fmt(values['completeness'])} | {_fmt(values['latency_p50_ms'])} |"
        )

    selection = report.to_dict()["template_selection"]
    lines += [
        "",
        "## 模板自动识别 / Template selection",
        "",
        f"命中率 accuracy: **{_fmt(selection['accuracy'])}** "
        f"({selection['correct']}/{selection['total']})",
        "",
        "## 最常出错的字段 / Field diagnostics",
        "",
        "| 字段 field | 尝试 | 错误 | 错误率 |",
        "| --- | --- | --- | --- |",
    ]
    for entry in report.field_diagnostics()[:15]:
        if not entry["wrong"]:
            continue
        lines.append(
            f"| `{entry['field']}` | {entry['attempts']} | {entry['wrong']} | {_fmt(entry['error_rate'])} |"
        )

    lines += [
        "",
        "## 样本明细 / Per sample",
        "",
        "| 样本 sample | 版本 | 准确率 | 完整率 | 耗时 ms |",
        "| --- | --- | --- | --- | --- |",
    ]
    for row in report.scores:
        lines.append(
            f"| {row.key} | {row.variant} | {_fmt(row.accuracy)} | "
            f"{_fmt(row.completeness)} | {_fmt(row.latency_ms)} |"
        )
    lines.append("")
    return "\n".join(lines)
