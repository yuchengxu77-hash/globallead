"""End-to-end demo: HTML in, standardised company JSON with evidence out.

Run from the repository root:

    python examples/run_extraction.py
    python examples/run_extraction.py samples/html/machinery_de.revamp.html

No network access is performed; the HTML is read from disk.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from globallead_templates import TemplateRegistry, TemplateEngine, parse  # noqa: E402
from globallead_templates.output.company import build_document  # noqa: E402

DEFAULT = ROOT / "samples" / "html" / "automotive_oem_de.revamp.html"
URLS = {
    "automotive_oem": "https://www.aurelia-motors.example/unternehmen",
    "automotive_tier1": "https://www.kessler-powertrain.example/company",
    "machinery": "https://www.bauerwerk-maschinen.example/unternehmen",
    "procurement_notice": "https://www.lgpt-tender.example/notice/2026-0147",
}


def url_for(path: Path) -> str:
    name = path.stem
    for prefix, url in URLS.items():
        if name.startswith(prefix):
            return url
    return "https://example.test/page"


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT
    html = path.read_text(encoding="utf-8")
    document = parse(html, url_for(path))

    registry = TemplateRegistry.from_package()
    candidates = registry.score(document)
    template = registry.select(document)
    print(f"page      : {path.name}")
    print("candidates:", ", ".join(f"{item.template.template.id}={item.score:.2f}" for item in candidates[:3]))

    if template is None:
        print("no template matched")
        return 2

    result = TemplateEngine(template).run(document)
    print(f"template  : {template.template.id} v{template.template.version}")
    print(f"locale    : {result.locale.code} (confidence {result.locale.confidence:.2f})")
    print(f"quality   : {result.quality.fields_filled}/{result.quality.fields_total} fields, "
          f"completeness {result.quality.completeness:.2f}, required_ok {result.quality.required_ok}")
    print(f"latency   : {result.elapsed_ms:.1f} ms")

    print("\nvalues:")
    for key, value in result.values.items():
        print(f"  {key:45s} {value!r}")

    print("\nevidence (first 5):")
    for key, evidence in list(result.evidence.items())[:5]:
        print(
            f"  {key:45s} {evidence.status:7s} <- {evidence.source or '-':11s} "
            f"conf={evidence.confidence:.2f} path={evidence.document_path or '-'}"
        )

    out = ROOT / "reports" / f"example_{path.stem}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(build_document(result).to_json(indent=2), encoding="utf-8")
    print(f"\nfull document -> {out}")
    print(json.dumps(result.quality.model_dump(), ensure_ascii=False)[:200] + "…")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
