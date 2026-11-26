"""Inspect completed ETL deliverables without opening business rows or running ETL."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path


def inspect(engine, output):
    documents = {}
    for relative in ("pyproject.toml", "docs/V6_INTERFACE.md", "docs/REAL_DATA_VALIDATION.md"):
        path = engine / relative
        if path.is_file():
            documents[relative] = {"sha256": sha256(path.read_bytes()).hexdigest(),
                                   "modified_at": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()}
    manifests, reports = [], []
    for partition in (output / "partitions").glob("*"):
        for path in (partition / "exports").rglob("manifest.json"):
            manifest = json.loads(path.read_text(encoding="utf-8-sig"))
            manifests.append({"path": str(path), "sha256": sha256(path.read_bytes()).hexdigest(),
                              "schema_version": manifest.get("schema_version"),
                              "tables": manifest.get("tables", {}),
                              "has_permission_reference": bool(manifest.get("permission"))})
        for path in (partition / "reports").glob("*quality*"):
            reports.append({"path": str(path), "bytes": path.stat().st_size})
    blockers = []
    if not manifests:
        blockers.append("completed_shard_manifest_missing")
    if not reports:
        blockers.append("completed_quality_report_missing")
    # A found reference still requires human verification; this is not an import authorization.
    blockers.append("source_usage_transfer_and_ai_permission_requires_review")
    return {"checked_at": datetime.now(timezone.utc).isoformat(), "engine": str(engine), "output": str(output),
            "documents": documents, "manifests": manifests, "reports": reports,
            "status": "local_isolation", "blockers": blockers, "imported": 0, "ai_calls": 0, "search_calls": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    report = inspect(args.engine, args.output)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
