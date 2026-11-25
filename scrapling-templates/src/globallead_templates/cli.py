"""Command line interface.

Every command is offline: it reads HTML from disk, never fetches a URL.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

from . import __version__, api
from .ai.proposer import propose_from_html
from .bench.runner import run_benchmark
from .config.loader import discover_templates, load_template
from .config.registry import TemplateRegistry
from .dom.document import HtmlDocument
from .errors import GlobalLeadError
from .extract.engine import TemplateEngine
from .output.company import build_document


def _read_html(path: str) -> tuple[str, str]:
    file_path = Path(path)
    if not file_path.exists():
        raise GlobalLeadError(f"HTML file not found: {file_path}")
    return file_path.read_text(encoding="utf-8", errors="replace"), file_path.name


def _dump_template(config) -> str:
    payload = config.model_dump(mode="json", by_alias=True, exclude_none=True)
    payload.pop("extends", None)
    return yaml.safe_dump(payload, allow_unicode=True, sort_keys=False, width=100)


def cmd_list(args: argparse.Namespace) -> int:
    registry = TemplateRegistry.from_package()
    rows = registry.list()
    if args.json:
        print(
            json.dumps(
                [
                    {
                        "id": item.template.id,
                        "version": item.template.version,
                        "kind": item.template.kind,
                        "title": item.template.title,
                        "status": item.template.status,
                        "mode": item.output.mode,
                        "fields": len(item.fields),
                        "locales": item.template.locales,
                    }
                    for item in rows
                ],
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    print(f"{len(rows)} templates (engine {__version__})")
    for item in rows:
        print(
            f"  {item.template.id:32s} {item.template.kind:24s} "
            f"v{item.template.version:8s} {item.output.mode:6s} fields={len(item.fields):2d}"
        )
    return 0


def cmd_extract(args: argparse.Namespace) -> int:
    html, name = _read_html(args.html)
    url = args.url or f"file:///{name}"
    result = api.extract(html, url, args.template, check_conflicts=not args.fast)
    document = build_document(result)
    payload = document.to_dict(include_evidence=not args.no_evidence)
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
        print(json.dumps(api.summarise(result), ensure_ascii=False))
    else:
        print(text)
    return 0


def cmd_auto(args: argparse.Namespace) -> int:
    html, name = _read_html(args.html)
    url = args.url or f"file:///{name}"
    registry = TemplateRegistry.from_package()
    document = HtmlDocument(html, url)
    scores = registry.score(document)
    template = registry.select(document)
    if args.explain:
        print(
            json.dumps(
                {
                    "selected": template.template.id if template else None,
                    "candidates": [item.as_dict() for item in scores[:5]],
                },
                ensure_ascii=False,
                indent=2,
            ),
            file=sys.stderr,
        )
    if template is None:
        print("no template matched; pass --template to extract", file=sys.stderr)
        return 2
    result = TemplateEngine(template).run(document)
    print(build_document(result).to_json(indent=2))
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    paths = [Path(item) for item in args.templates] or discover_templates()
    failures = 0
    for path in paths:
        try:
            config = load_template(path)
            TemplateEngine(config)
            print(f"OK   {path.name:40s} {config.template.id} v{config.template.version} fields={len(config.fields)}")
        except GlobalLeadError as exc:
            failures += 1
            print(f"FAIL {path.name:40s} {exc}")
            if args.verbose and exc.detail:
                print(json.dumps(exc.detail, ensure_ascii=False, indent=2, default=str))
    return 1 if failures else 0


def cmd_probe(args: argparse.Namespace) -> int:
    html, name = _read_html(args.html)
    url = args.url or f"file:///{name}"
    proposal = propose_from_html(html, url, args.kind)
    if args.out:
        Path(args.out).write_text(_dump_template(proposal.config), encoding="utf-8")
    else:
        print(_dump_template(proposal.config), end="")
    if args.report:
        print(json.dumps(proposal.as_dict(), ensure_ascii=False, indent=2), file=sys.stderr)
    return 0


def cmd_bench(args: argparse.Namespace) -> int:
    report = run_benchmark(args.samples, check_selection=not args.no_selection)
    json_path, md_path = report.write(args.out, stem=args.stem)
    totals = report.totals
    print(
        f"samples={totals['samples']} accuracy={totals['accuracy']} "
        f"completeness={totals['completeness']} p50={totals['latency_p50_ms']}ms"
    )
    print(f"wrote {json_path}")
    print(f"wrote {md_path}")
    if args.fail_under is not None and totals["accuracy"] < args.fail_under:
        print(f"accuracy {totals['accuracy']} below threshold {args.fail_under}", file=sys.stderr)
        return 1
    return 0


def cmd_schema(args: argparse.Namespace) -> int:
    from .config.models import TemplateConfig

    schema = TemplateConfig.model_json_schema(by_alias=True)
    schema["$id"] = "https://globallead.ai/schemas/template.schema.json"
    target = Path(args.out)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(schema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {target}")
    return 0


def cmd_grammar(args: argparse.Namespace) -> int:
    from .ai.constraints import describe_grammar

    print(json.dumps(describe_grammar(), ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="glt",
        description="GlobalLead AI Scrapling template library (offline: HTML in, JSON out)",
    )
    parser.add_argument("--version", action="version", version=f"glt {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    listing = sub.add_parser("list", help="list installed templates")
    listing.add_argument("--json", action="store_true")
    listing.set_defaults(func=cmd_list)

    extract = sub.add_parser("extract", help="extract one HTML file with a named template")
    extract.add_argument("--template", required=True)
    extract.add_argument("--html", required=True)
    extract.add_argument("--url", default=None)
    extract.add_argument("-o", "--out", default=None)
    extract.add_argument("--no-evidence", action="store_true")
    extract.add_argument("--fast", action="store_true", help="skip conflict checking")
    extract.set_defaults(func=cmd_extract)

    auto = sub.add_parser("auto", help="select a template for one HTML file and extract")
    auto.add_argument("--html", required=True)
    auto.add_argument("--url", default=None)
    auto.add_argument("--explain", action="store_true")
    auto.set_defaults(func=cmd_auto)

    validate = sub.add_parser("validate", help="validate and compile templates")
    validate.add_argument("templates", nargs="*")
    validate.add_argument("-v", "--verbose", action="store_true")
    validate.set_defaults(func=cmd_validate)

    probe = sub.add_parser("probe", help="propose a site-specific draft config from HTML")
    probe.add_argument("--kind", required=True)
    probe.add_argument("--html", required=True)
    probe.add_argument("--url", default=None)
    probe.add_argument("-o", "--out", default=None)
    probe.add_argument("--report", action="store_true")
    probe.set_defaults(func=cmd_probe)

    bench = sub.add_parser("bench", help="run the synthetic benchmark")
    bench.add_argument("--samples", default="samples")
    bench.add_argument("--out", default="reports")
    bench.add_argument("--stem", default="benchmark")
    bench.add_argument("--no-selection", action="store_true")
    bench.add_argument("--fail-under", type=float, default=None)
    bench.set_defaults(func=cmd_bench)

    schema = sub.add_parser("schema", help="export the template JSON Schema")
    schema.add_argument("--out", default="schema/template.schema.json")
    schema.set_defaults(func=cmd_schema)

    grammar = sub.add_parser("grammar", help="print the constrained AI grammar")
    grammar.set_defaults(func=cmd_grammar)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except GlobalLeadError as exc:
        print(f"error [{exc.code}]: {exc}", file=sys.stderr)
        if exc.detail:
            print(json.dumps(exc.detail, ensure_ascii=False, indent=2, default=str), file=sys.stderr)
        return 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
