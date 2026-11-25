"""Exception hierarchy.

All library errors derive from :class:`GlobalLeadError` so an integrating
service can catch one type and still inspect ``.code`` for routing.
"""

from __future__ import annotations


class GlobalLeadError(Exception):
    """Base class for every error raised by this library."""

    code = "globallead_error"

    def __init__(self, message: str, *, detail: object | None = None) -> None:
        super().__init__(message)
        self.detail = detail


class TemplateLoadError(GlobalLeadError):
    """A template file could not be read, parsed or resolved."""

    code = "template_load_error"


class TemplateValidationError(GlobalLeadError):
    """A template does not satisfy the declarative grammar."""

    code = "template_validation_error"


class TemplateCompatibilityError(GlobalLeadError):
    """A template targets an engine API or version this build cannot run."""

    code = "template_compatibility_error"


class ConfigSecurityError(GlobalLeadError):
    """A generated or hand-written configuration tried to leave the data grammar.

    Raised before any extraction happens, so a malicious or sloppy AI draft can
    never influence execution.
    """

    code = "config_security_error"


class StrategyError(GlobalLeadError):
    """A single strategy is malformed (bad selector, bad regex, ...)."""

    code = "strategy_error"


class DocumentError(GlobalLeadError):
    """The supplied HTML could not be parsed."""

    code = "document_error"
