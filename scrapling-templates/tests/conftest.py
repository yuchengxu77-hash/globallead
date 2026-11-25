import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "src", ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return ROOT


@pytest.fixture(scope="session")
def samples_dir() -> Path:
    return ROOT / "samples"


@pytest.fixture(scope="session")
def registry():
    from globallead_templates import TemplateRegistry

    return TemplateRegistry.from_package()


@pytest.fixture(scope="session")
def manifest(samples_dir: Path) -> list[dict]:
    import json

    return json.loads((samples_dir / "MANIFEST.json").read_text(encoding="utf-8"))["samples"]
