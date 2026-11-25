"""Generate (or verify) the synthetic sample corpus.

    python -m samples.build_samples          # write html/, expected/, MANIFEST.json
    python -m samples.build_samples --check  # fail if committed files drifted

The generated HTML is committed so that tests read fixed inputs: a failing test
then means the extractor changed, not that the renderer did.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from .dataset import SAMPLES
from .render import render

ROOT = Path(__file__).resolve().parent
DEFAULT_VARIANTS = ("classic", "revamp", "terse")


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build(root: Path = ROOT, *, check: bool = False) -> list[str]:
    problems: list[str] = []
    manifest: list[dict[str, object]] = []

    for sample in SAMPLES:
        key = sample["key"]
        expected_path = root / "expected" / f"{key}.json"
        expected_text = json.dumps(sample["expected"], ensure_ascii=False, indent=2) + "\n"
        if check:
            if not expected_path.exists() or expected_path.read_text(encoding="utf-8") != expected_text:
                problems.append(str(expected_path))
        else:
            expected_path.parent.mkdir(parents=True, exist_ok=True)
            expected_path.write_text(expected_text, encoding="utf-8", newline="\n")

        for variant in sample.get("variants", DEFAULT_VARIANTS):
            html = render(sample, variant)
            path = root / "html" / f"{key}.{variant}.html"
            if check:
                if not path.exists() or path.read_text(encoding="utf-8") != html:
                    problems.append(str(path))
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(html, encoding="utf-8", newline="\n")
            manifest.append(
                {
                    "key": key,
                    "kind": sample["kind"],
                    "locale": sample["locale"],
                    "variant": variant,
                    "url": sample["url"],
                    "html": f"html/{key}.{variant}.html",
                    "expected": f"expected/{key}.json",
                    "sha256": _sha256(html),
                    "bytes": len(html.encode("utf-8")),
                    "expected_fields": len(sample["expected"]),
                }
            )

    manifest_text = json.dumps(
        {"generator": "samples.build_samples", "samples": manifest},
        ensure_ascii=False,
        indent=2,
    ) + "\n"
    manifest_path = root / "MANIFEST.json"
    if check:
        if not manifest_path.exists() or manifest_path.read_text(encoding="utf-8") != manifest_text:
            problems.append(str(manifest_path))
    else:
        manifest_path.write_text(manifest_text, encoding="utf-8", newline="\n")

    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify instead of writing")
    parser.add_argument("--root", default=str(ROOT))
    args = parser.parse_args(argv)
    problems = build(Path(args.root), check=args.check)
    if args.check:
        if problems:
            print("drift detected:", *problems, sep="\n  ")
            return 1
        print("samples are up to date")
        return 0
    print(f"wrote {sum(len(sample.get('variants', DEFAULT_VARIANTS)) for sample in SAMPLES)} html files "
          f"and {len(SAMPLES)} expected files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
