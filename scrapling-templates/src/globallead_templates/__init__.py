"""GlobalLead AI — Scrapling 智能采集模板库.

The package is deliberately split into small, auditable layers:

``config``     declarative template grammar (JSON/YAML), versioning, schema export
``dom``        HTML access through Scrapling, locale detection
``extract``    strategy execution, normalisation, JSON-LD, label/value tables, adaptation
``evidence``   provenance objects attached to every extracted field
``validate``   field validation and document quality scoring
``output``     the canonical company JSON document
``ai``         constrained configuration generation (data only, never code)
``bench``      synthetic-sample accuracy / completeness / latency / revamp benchmarks

Nothing in this package performs network I/O. Callers hand in HTML they are
already allowed to hold, plus its source URL.
"""

from __future__ import annotations

from .api import extract, extract_auto, parse, summarise, to_document, to_json
from .config.models import TemplateConfig
from .config.registry import TemplateRegistry
from .dom.document import HtmlDocument
from .errors import (
    ConfigSecurityError,
    DocumentError,
    GlobalLeadError,
    StrategyError,
    TemplateCompatibilityError,
    TemplateLoadError,
    TemplateValidationError,
)
from .extract.engine import ExtractionResult, TemplateEngine
from .output.company import CompanyDocument

__version__ = "1.0.0"
SCHEMA_VERSION = "1.0.0"

__all__ = [
    "CompanyDocument",
    "ConfigSecurityError",
    "DocumentError",
    "ExtractionResult",
    "GlobalLeadError",
    "HtmlDocument",
    "StrategyError",
    "TemplateCompatibilityError",
    "TemplateConfig",
    "TemplateEngine",
    "TemplateLoadError",
    "TemplateRegistry",
    "TemplateValidationError",
    "extract",
    "extract_auto",
    "parse",
    "summarise",
    "to_document",
    "to_json",
]
