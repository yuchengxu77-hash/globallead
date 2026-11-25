"""Command-line interface for scoring, evaluation and feedback learning."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .engine import ScoringEngine
from .errors import GlobalLeadError
from .evaluation import evaluate_to_files, render_markdown
from .feedback import optimize_weights
from .scoring import load_weight_profile
from .util import read_json, write_json
from .version import ENGINE_NAME, ENGINE_VERSION


def _print_json(value: Any) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def _load_input(path: str) -> Any:
    if path == "-":
        return json.load(sys.stdin)
    return read_json(path)


def _engine(args: argparse.Namespace) -> ScoringEngine:
    return ScoringEngine(
        kb_path=getattr(args, "kb", None),
        weights_path=getattr(args, "weights", None),
        language=getattr(args, "language", None) or "zh",
    )


def _apply_language(payload: Any, language: str | None) -> Any:
    """A CLI language flag overrides the per-payload language field."""
    if not language:
        return payload
    if isinstance(payload, dict):
        payload["language"] = language
        cases = payload.get("cases")
        if isinstance(cases, list):
            for item in cases:
                if isinstance(item, dict):
                    item["language"] = language
    elif isinstance(payload, list):
        for item in payload:
            if isinstance(item, dict):
                item["language"] = language
    return payload


def _apply_industry(payload: Any, industry: str | None) -> Any:
    if not industry:
        return payload
    if isinstance(payload, dict):
        payload["industry"] = industry
        cases = payload.get("cases")
        if isinstance(cases, list):
            for item in cases:
                if isinstance(item, dict):
                    item["industry"] = industry
    elif isinstance(payload, list):
        for item in payload:
            if isinstance(item, dict):
                item["industry"] = industry
    return payload


def cmd_score(args: argparse.Namespace) -> int:
    payload = _apply_language(_load_input(args.input), args.language)
    payload = _apply_industry(payload, args.industry)
    engine = _engine(args)
    result = engine.score(payload)
    if args.output:
        write_json(args.output, result)
        print(f"Wrote {args.output}")
    else:
        _print_json(result)
    results = result.get("results", [])
    errors = [row for row in results if "error" in row]
    print(
        f"Scored {len(results) - len(errors)} candidate(s)"
        + (f"; {len(errors)} input error(s)" if errors else ""),
        file=sys.stderr,
    )
    return 0 if not errors else 3


def cmd_evaluate(args: argparse.Namespace) -> int:
    engine = _engine(args)
    report = evaluate_to_files(
        dataset_path=args.dataset,
        engine=engine,
        json_path=args.output,
        markdown_path=args.markdown,
    )
    print(
        f"Accuracy {report['metrics']['accuracy']:.1%}; "
        f"FPR {report['metrics']['false_positive_rate']:.1%}; "
        f"stability {'PASS' if report['stability']['invariance_pass'] else 'FAIL'}"
    )
    print(f"Wrote {args.output}" + (f" and {args.markdown}" if args.markdown else ""))
    return 0


def cmd_learn(args: argparse.Namespace) -> int:
    payload = _load_input(args.feedback)
    records = payload.get("records") if isinstance(payload, dict) else payload
    if not isinstance(records, list):
        raise GlobalLeadError("Feedback file must contain a 'records' array or be an array")
    engine = _engine(args)
    payload_industry = payload.get("industry") if isinstance(payload, dict) else None
    industry = args.industry or payload_industry
    prior = load_weight_profile(
        engine.kb,
        industry=industry,
        path=args.base_weights,
    )
    report = optimize_weights(
        records=records,
        prior=prior,
        industry=args.industry or prior.industry,
        reg_strength=args.reg_strength,
    )
    write_json(args.output, report)
    if args.profile_output:
        write_json(
            args.profile_output,
            {
                "schema_version": "1.0",
                **report["profile"],
                "training": report["training"],
                "metrics": report["metrics"],
            },
        )
    before = report["metrics"]["before"]
    after = report["metrics"]["after"]
    print(
        f"Ranking accuracy {before['ranking_accuracy']:.1%} -> {after['ranking_accuracy']:.1%}; "
        f"good mean potential {before['good_mean_potential']} -> {after['good_mean_potential']}"
    )
    print(f"Wrote {args.output}" + (f" and {args.profile_output}" if args.profile_output else ""))
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    from .models import parse_case

    payload = _load_input(args.input)
    errors: list[str] = []
    if isinstance(payload, dict) and "candidates" in payload:
        candidates = payload.get("candidates")
        if not isinstance(candidates, list) or not candidates:
            errors.append("candidates must be a non-empty array")
        else:
            for index, candidate in enumerate(candidates, start=1):
                try:
                    parse_case(
                        {
                            "user_profile": payload.get("user_profile"),
                            "candidate": candidate,
                            "industry": payload.get("industry"),
                            "language": payload.get("language"),
                            "as_of": payload.get("as_of"),
                        }
                    )
                except GlobalLeadError as exc:
                    errors.append(f"candidate {index}: {exc}")
    elif isinstance(payload, dict) and "cases" in payload:
        for index, item in enumerate(payload.get("cases", []), start=1):
            try:
                parse_case(item)
            except GlobalLeadError as exc:
                errors.append(f"case {index}: {exc}")
    else:
        try:
            parse_case(payload)
        except GlobalLeadError as exc:
            errors.append(str(exc))
    if errors:
        _print_json({"valid": False, "errors": errors})
        return 2
    _print_json({"valid": True, "errors": []})
    return 0


def cmd_version(args: argparse.Namespace) -> int:
    print(f"{ENGINE_NAME} {ENGINE_VERSION}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="globallead",
        description="GlobalLead AI — industrial / automotive customer scoring engine",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    score = sub.add_parser("score", help="Score one candidate or a batch")
    score.add_argument("--input", "-i", required=True, help="Input JSON file, or - for stdin")
    score.add_argument("--output", "-o", help="Output JSON file (default: stdout)")
    score.add_argument("--kb", help="Knowledge base overlay JSON")
    score.add_argument("--weights", help="Custom weight profile JSON")
    score.add_argument("--language", choices=["zh", "en"], default=None)
    score.add_argument("--industry", help="Industry profile id, e.g. industrial_equipment")
    score.set_defaults(func=cmd_score)

    batch = sub.add_parser("batch", help="Alias for score with a candidates array")
    batch.add_argument("--input", "-i", required=True)
    batch.add_argument("--output", "-o")
    batch.add_argument("--kb")
    batch.add_argument("--weights")
    batch.add_argument("--language", choices=["zh", "en"], default=None)
    batch.add_argument("--industry", help="Industry profile id")
    batch.set_defaults(func=cmd_score)

    evaluate = sub.add_parser("evaluate", help="Evaluate a labelled test set")
    evaluate.add_argument("--dataset", "-d", required=True, help="JSONL/JSON labelled dataset")
    evaluate.add_argument("--output", "-o", default="reports/evaluation.json")
    evaluate.add_argument("--markdown", "-m", default="reports/evaluation.md")
    evaluate.add_argument("--kb")
    evaluate.add_argument("--weights")
    evaluate.add_argument("--language", choices=["zh", "en"], default="zh")
    evaluate.set_defaults(func=cmd_evaluate)

    learn = sub.add_parser("learn", help="Optimise weights from user feedback")
    learn.add_argument("--feedback", "-f", required=True)
    learn.add_argument("--output", "-o", default="reports/feedback_optimization.json")
    learn.add_argument("--profile-output", help="Write the learned weight profile only")
    learn.add_argument("--base-weights", help="Prior weight profile (defaults to industry KB weights)")
    learn.add_argument("--industry")
    learn.add_argument("--reg-strength", type=float, default=0.15)
    learn.add_argument("--kb")
    learn.add_argument("--language", choices=["zh", "en"], default="zh")
    learn.set_defaults(func=cmd_learn)

    validate = sub.add_parser("validate", help="Validate an input file without scoring")
    validate.add_argument("--input", "-i", required=True)
    validate.set_defaults(func=cmd_validate)

    version = sub.add_parser("version", help="Show engine version")
    version.set_defaults(func=cmd_version)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except GlobalLeadError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except FileNotFoundError as exc:
        print(f"error: file not found: {exc}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"error: invalid JSON: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
