"""Template loading and matching."""

from .loader import (
    TEMPLATE_DIR,
    check_engine_compat,
    discover_templates,
    fields_by_section,
    load_template,
    load_templates,
)
from .models import (
    API_VERSION,
    ENGINE_VERSION,
    FieldSpec,
    MatchRule,
    NormalizeOp,
    OutputSpec,
    Strategy,
    TemplateConfig,
    TemplateMeta,
)

__all__ = [
    "API_VERSION",
    "ENGINE_VERSION",
    "FieldSpec",
    "MatchRule",
    "NormalizeOp",
    "OutputSpec",
    "Strategy",
    "TEMPLATE_DIR",
    "TemplateConfig",
    "TemplateMeta",
    "check_engine_compat",
    "discover_templates",
    "fields_by_section",
    "load_template",
    "load_templates",
]
