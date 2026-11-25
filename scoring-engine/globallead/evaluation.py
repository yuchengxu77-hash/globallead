"""Labelled evaluation, error analysis and scoring-stability diagnostics."""

from __future__ import annotations

import copy
import json
from dataclasses import dataclass
from pathlib import Path
from statistics import mean
from typing import Any

from .engine import ScoringEngine
from .errors import DatasetError
from .util import as_list, read_json, write_json


def load_dataset(path: str | Path) -> list[dict[str, Any]]:
    """Load JSONL or a JSON array of labelled cases."""
    target = Path(path)
    if not target.exists():
        raise DatasetError(f"Dataset not found: {target}")
    text = target.read_text(encoding="utf-8-sig").strip()
    if not text:
        raise DatasetError("Dataset is empty")
    rows: list[dict[str, Any]] = []
    parsed: Any = None
    if target.suffix.casefold() != ".jsonl":
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            parsed = None
    if isinstance(parsed, list):
        rows = parsed
    elif isinstance(parsed, dict):
        rows = parsed.get("cases", [])
    else:
        for line_number, line in enumerate(text.splitlines(), start=1):
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError as exc:
                raise DatasetError(f"Invalid JSON on line {line_number}: {exc}") from exc
            if not isinstance(item, dict):
                raise DatasetError(f"Line {line_number} is not a case object")
            rows.append(item)
    if not rows:
        raise DatasetError("Dataset has no cases")
    for index, row in enumerate(rows, start=1):
        if "input" not in row and "candidate" not in row:
            raise DatasetError(f"Case {index} has no input/candidate")
        if "expected" not in row:
            raise DatasetError(f"Case {index} has no expected labels")
    return rows


def _good_lead(result: dict[str, Any]) -> bool:
    relationship = (result.get("classification") or {}).get("relationship")
    band = result.get("priority_band")
    return bool(relationship in {"customer", "channel_customer"} and band in {"A", "B"})


def _class_metrics(tp: int, fp: int, tn: int, fn: int) -> dict[str, float]:
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    fpr = fp / (fp + tn) if fp + tn else 0.0
    fnr = fn / (fn + tp) if fn + tp else 0.0
    specificity = tn / (tn + fp) if tn + fp else 0.0
    accuracy = (tp + tn) / max(1, tp + fp + tn + fn)
    return {
        "accuracy": round(accuracy, 4),
        "accuracy_ci95_low": round(_wilson_interval(tp + tn, tp + fp + tn + fn)[0], 4),
        "accuracy_ci95_high": round(_wilson_interval(tp + tn, tp + fp + tn + fn)[1], 4),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "false_positive_rate": round(fpr, 4),
        "false_negative_rate": round(fnr, 4),
        "specificity": round(specificity, 4),
        "balanced_accuracy": round((recall + specificity) / 2, 4),
        "misclassification_rate": round(1 - accuracy, 4),
    }


def _wilson_interval(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval; keeps the uncertainty of a small test set visible."""
    if n <= 0:
        return 0.0, 1.0
    p = successes / n
    denominator = 1.0 + z * z / n
    center = (p + z * z / (2 * n)) / denominator
    margin = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / denominator
    return max(0.0, center - margin), min(1.0, center + margin)


def _numeric_delta(left: dict[str, Any], right: dict[str, Any]) -> tuple[float, float]:
    left_scores = left.get("scores", {})
    right_scores = right.get("scores", {})
    common = set(left_scores) & set(right_scores)
    if not common:
        return 0.0, 0.0
    deltas = [abs(float(left_scores[key]) - float(right_scores[key])) for key in common]
    return max(deltas), mean(deltas)


def _perturb(payload: dict[str, Any], mode: str) -> dict[str, Any]:
    clone = copy.deepcopy(payload)
    candidate = clone.get("candidate", {})
    if mode == "reorder":
        for key in ("evidence", "procurement_signals", "trade_history", "main_products"):
            if isinstance(candidate.get(key), list):
                candidate[key] = list(reversed(candidate[key]))
        return clone
    if mode == "duplicate":
        for key in ("evidence", "procurement_signals", "trade_history"):
            if isinstance(candidate.get(key), list):
                candidate[key] = candidate[key] + copy.deepcopy(candidate[key])
        return clone
    if mode == "case":
        for key in ("name", "description"):
            if isinstance(candidate.get(key), str):
                candidate[key] = candidate[key].upper()
        for item in candidate.get("evidence", []):
            if isinstance(item, dict) and isinstance(item.get("claim"), str):
                item["claim"] = item["claim"].upper()
        return clone
    return clone


def _ablation_scores(
    engine: ScoringEngine, payload: dict[str, Any], baseline: dict[str, Any]
) -> dict[str, Any]:
    candidate = payload.get("candidate", {})
    evidence = [e for e in as_list(candidate.get("evidence")) if isinstance(e, dict)]
    external = [
        e for e in evidence
        if str(e.get("source_type", "")).casefold() not in {"input", "user_input", "input_claim", "inferred"}
    ]
    if not external:
        return {
            "n": 0,
            "mean_priority_delta": 0.0,
            "max_priority_delta": 0.0,
            "mean_confidence_delta": 0.0,
            "note": "No explicit external evidence to ablate",
        }
    base_priority = float(baseline["scores"]["priority"])
    base_confidence = float(baseline["scores"]["data_confidence"])
    deltas: list[float] = []
    confidence_deltas: list[float] = []
    for index in range(len(external)):
        clone = copy.deepcopy(payload)
        keep = [e for e in evidence if e not in external[index : index + 1]]
        clone["candidate"]["evidence"] = keep
        try:
            result = engine.score(clone)["results"][0]
            if "scores" not in result:
                continue
            deltas.append(abs(float(result["scores"]["priority"]) - base_priority))
            confidence_deltas.append(abs(float(result["scores"]["data_confidence"]) - base_confidence))
        except Exception:
            continue
    if not deltas:
        return {"n": 0, "note": "Ablation failed"}
    return {
        "n": len(deltas),
        "mean_priority_delta": round(mean(deltas), 2),
        "max_priority_delta": round(max(deltas), 2),
        "mean_confidence_delta": round(mean(confidence_deltas), 2),
        "max_confidence_delta": round(max(confidence_deltas), 2),
        "cases_above_10_points": sum(1 for value in deltas if value > 10),
    }


def _top_k_overlap(left: list[dict[str, Any]], right: list[dict[str, Any]], k: int = 3) -> float:
    left_ids = [row.get("candidate_id") for row in sorted(left, key=lambda r: -r["scores"]["priority"])[:k]]
    right_ids = [row.get("candidate_id") for row in sorted(right, key=lambda r: -r["scores"]["priority"])[:k]]
    return len(set(left_ids) & set(right_ids)) / max(1, k)


def evaluate_dataset(
    dataset_path: str | Path,
    engine: ScoringEngine,
    threshold: float | None = None,
) -> dict[str, Any]:
    rows = load_dataset(dataset_path)
    results: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    stability_cases: list[dict[str, Any]] = []
    tp = fp = tn = fn = 0
    relationship_correct = 0
    type_correct = 0
    type_total = 0
    band_correct = 0
    band_total = 0
    brier_terms: list[float] = []
    repeat_deltas: list[float] = []
    reorder_deltas: list[float] = []
    duplicate_deltas: list[float] = []
    case_deltas: list[float] = []
    ablation_priority: list[float] = []
    ablation_confidence: list[float] = []

    for row in rows:
        payload = row["input"] if "input" in row else {k: v for k, v in row.items() if k != "expected"}
        expected = row.get("expected", {})
        result = engine.score(payload)["results"][0]
        predicted_good = _good_lead(result)
        actual_good = bool(expected.get("good_lead"))
        if actual_good and predicted_good:
            tp += 1
        elif actual_good and not predicted_good:
            fn += 1
        elif not actual_good and predicted_good:
            fp += 1
        else:
            tn += 1
        rel = result["classification"]["relationship"]
        rel_expected = expected.get("relationship")
        if rel_expected and rel == rel_expected:
            relationship_correct += 1
        if expected.get("customer_type"):
            type_total += 1
            if result["classification"]["customer_type"] == expected["customer_type"]:
                type_correct += 1
        if expected.get("priority_band"):
            band_total += 1
            if result["priority_band"] == expected["priority_band"]:
                band_correct += 1
        probability = float(result["scores"]["priority"]) / 100.0
        brier_terms.append((probability - (1.0 if actual_good else 0.0)) ** 2)

        if predicted_good != actual_good:
            errors.append(
                {
                    "case_id": row.get("case_id"),
                    "expected_good_lead": actual_good,
                    "predicted_good_lead": predicted_good,
                    "expected_relationship": rel_expected,
                    "predicted_relationship": rel,
                    "priority_band": result["priority_band"],
                    "priority": result["scores"]["priority"],
                    "match": result["scores"]["match_score"],
                    "confidence": result["scores"]["data_confidence"],
                    "signal_state": result["classification"]["procurement_state"],
                    "label_note": row.get("label_note", ""),
                }
            )

        # Determinism / invariance checks.
        repeat = engine.score(payload)["results"][0]
        repeat_max, _ = _numeric_delta(result, repeat)
        repeat_deltas.append(repeat_max)
        for mode, bucket in (
            ("reorder", reorder_deltas),
            ("duplicate", duplicate_deltas),
            ("case", case_deltas),
        ):
            perturbed = _perturb(payload, mode)
            altered = engine.score(perturbed)["results"][0]
            delta, _ = _numeric_delta(result, altered)
            bucket.append(delta)
        ablation = _ablation_scores(engine, payload, result)
        if ablation.get("n"):
            ablation_priority.append(float(ablation["mean_priority_delta"]))
            ablation_confidence.append(float(ablation["mean_confidence_delta"]))
        stability_cases.append(
            {
                "case_id": row.get("case_id"),
                "repeat_max_delta": round(repeat_max, 3),
                "reorder_max_delta": round(reorder_deltas[-1], 3),
                "duplicate_max_delta": round(duplicate_deltas[-1], 3),
                "case_max_delta": round(case_deltas[-1], 3),
                "ablation": ablation,
            }
        )
        results.append(result)

    metrics = _class_metrics(tp, fp, tn, fn)
    metrics["brier_score"] = round(mean(brier_terms) if brier_terms else 0.0, 4)
    metrics["confusion_matrix"] = {
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "labels": {
            "positive": "good lead (customer/channel + priority A/B)",
            "negative": "not a good lead",
        },
    }
    relationship_accuracy = relationship_correct / len(rows) if rows else 0.0
    type_accuracy = type_correct / type_total if type_total else None
    band_accuracy = band_correct / band_total if band_total else None

    deterministic = {
        "repeat_max_delta": round(max(repeat_deltas) if repeat_deltas else 0.0, 3),
        "reorder_max_delta": round(max(reorder_deltas) if reorder_deltas else 0.0, 3),
        "duplicate_max_delta": round(max(duplicate_deltas) if duplicate_deltas else 0.0, 3),
        "case_max_delta": round(max(case_deltas) if case_deltas else 0.0, 3),
    }
    invariance_pass = max(deterministic.values()) <= 0.05
    ablation_summary = {
        "n_cases": len(ablation_priority),
        "mean_priority_delta": round(mean(ablation_priority), 2) if ablation_priority else 0.0,
        "max_mean_priority_delta": round(max(ablation_priority), 2) if ablation_priority else 0.0,
        "mean_confidence_delta": round(mean(ablation_confidence), 2) if ablation_confidence else 0.0,
        "interpretation": (
            "Sensitivity, not an invariance target: removing a real source can legitimately "
            "change confidence and priority."
        ),
    }
    stability = {
        "deterministic": deterministic,
        "invariance_pass": invariance_pass,
        "invariance_threshold": 0.05,
        "evidence_ablation": ablation_summary,
        "per_case": stability_cases,
        "interpretation": (
            "Repeat/reorder/duplicate/case checks must be exactly (or near) zero. "
            "Evidence ablation measures legitimate dependence on evidence, not instability."
        ),
    }

    engine_meta = engine._wrapper("", [], engine._profile("industrial_auto_parts"), [])["engine"]
    return {
        "dataset": str(dataset_path),
        "n": len(rows),
        "as_of": rows[0].get("input", {}).get("as_of") if rows and isinstance(rows[0].get("input"), dict) else None,
        "engine": engine_meta,
        "weights": engine._profile("industrial_auto_parts").weights,
        "metrics": metrics,
        "relationship_accuracy": round(relationship_accuracy, 4),
        "customer_type_accuracy": round(type_accuracy, 4) if type_accuracy is not None else None,
        "priority_band_accuracy": round(band_accuracy, 4) if band_accuracy is not None else None,
        "stability": stability,
        "errors": errors,
        "cases": [
            {
                "case_id": row.get("case_id"),
                "difficulty": row.get("difficulty"),
                "expected_good_lead": bool(row.get("expected", {}).get("good_lead")),
                "predicted_good_lead": _good_lead(result),
                "expected_relationship": row.get("expected", {}).get("relationship"),
                "predicted_relationship": result["classification"]["relationship"],
                "priority": result["scores"]["priority"],
                "priority_band": result["priority_band"],
                "match": result["scores"]["match_score"],
                "confidence": result["scores"]["data_confidence"],
                "signal_state": result["classification"]["procurement_state"],
            }
            for row, result in zip(rows, results)
        ],
    }


def render_markdown(report: dict[str, Any]) -> str:
    metrics = report["metrics"]
    stability = report["stability"]
    deterministic = stability["deterministic"]
    lines = [
        "# GlobalLead AI 评分引擎评估报告",
        "",
        f"- 数据集：`{report['dataset']}`",
        f"- 样本数：{report['n']}",
        f"- 引擎版本：{report['engine']['version']}",
        f"- 权重：`{json.dumps(report['weights'], ensure_ascii=False)}`",
        "",
        "## 主指标",
        "",
        "| 指标 | 结果 |",
        "|---|---:|",
        f"| 客户线索分类准确率 | {metrics['accuracy']:.2%} |",
        f"| 准确率 95% CI（Wilson） | {metrics['accuracy_ci95_low']:.2%} – {metrics['accuracy_ci95_high']:.2%} |",
        f"| 误报率 FPR | {metrics['false_positive_rate']:.2%} |",
        f"| 漏报率 FNR | {metrics['false_negative_rate']:.2%} |",
        f"| 精确率 | {metrics['precision']:.2%} |",
        f"| 召回率 | {metrics['recall']:.2%} |",
        f"| F1 | {metrics['f1']:.2%} |",
        f"| 关系分类准确率 | {report['relationship_accuracy']:.2%} |",
        f"| 企业类型准确率 | {report['customer_type_accuracy']:.2%} |"
        if report.get("customer_type_accuracy") is not None
        else "| 企业类型准确率 | 未标注 |",
        f"| 优先级等级准确率 | {report['priority_band_accuracy']:.2%} |"
        if report.get("priority_band_accuracy") is not None
        else "| 优先级等级准确率 | 未标注 |",
        f"| Brier 分数 | {metrics['brier_score']:.4f} |",
        "",
        f"混淆矩阵：TP={metrics['confusion_matrix']['tp']}，FP={metrics['confusion_matrix']['fp']}，"
        f"TN={metrics['confusion_matrix']['tn']}，FN={metrics['confusion_matrix']['fn']}。",
        "",
        "## 评分稳定性",
        "",
        "| 扰动 | 最大分数变化 |",
        "|---|---:|",
        f"| 重复运行 | {deterministic['repeat_max_delta']:.2f} |",
        f"| 输入顺序反转 | {deterministic['reorder_max_delta']:.2f} |",
        f"| 重复证据/信号 | {deterministic['duplicate_max_delta']:.2f} |",
        f"| 大小写变化 | {deterministic['case_max_delta']:.2f} |",
        "",
        f"不变性阈值：≤{stability['invariance_threshold']}；结果："
        f"{'通过' if stability['invariance_pass'] else '未通过'}。",
        "",
        f"证据消融：平均优先级变化 {stability['evidence_ablation']['mean_priority_delta']:.2f}，"
        f"置信度平均变化 {stability['evidence_ablation']['mean_confidence_delta']:.2f}。"
        "这是敏感性指标，不是越低越好：移除真实来源本来就应该降低可信度。",
        "",
        "## 误判案例",
        "",
    ]
    if report["errors"]:
        lines.extend(
            [
                "| case | 期望 | 预测 | 关系 | 优先级 | 可信度 | 说明 |",
                "|---|---|---|---|---:|---:|---|",
            ]
        )
        for error in report["errors"]:
            lines.append(
                f"| {error['case_id']} | {'好' if error['expected_good_lead'] else '差'} | "
                f"{'好' if error['predicted_good_lead'] else '差'} | "
                f"{error['predicted_relationship']} | {error['priority']:.1f} | "
                f"{error['confidence']:.1f} | {error['label_note']} |"
            )
    else:
        lines.append("无。")
    lines.extend(
        [
            "",
            "## 解释",
            "",
            "- **匹配度**、**证据可信度**、**采购信号**分开计算；可信度只折减优先级，不抬升匹配度。",
            "- 未知字段以 `unknown` 保留，不按“无需求”或“已证实”处理。",
            "- 数据集为人工标注的小样本，指标用于回归与方向校验，不应外推为总体准确率。",
            "",
        ]
    )
    return "\n".join(lines)


def evaluate_to_files(
    dataset_path: str | Path,
    engine: ScoringEngine,
    json_path: str | Path,
    markdown_path: str | Path | None = None,
) -> dict[str, Any]:
    report = evaluate_dataset(dataset_path, engine)
    write_json(json_path, report)
    if markdown_path:
        target = Path(markdown_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render_markdown(report), encoding="utf-8", newline="\n")
    return report
