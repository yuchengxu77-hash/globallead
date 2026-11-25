"""Domain-specific exceptions for GlobalLead AI."""


class GlobalLeadError(Exception):
    """Base class for all engine errors."""


class InputValidationError(GlobalLeadError):
    """The scoring request is malformed or missing required data."""


class KnowledgeBaseError(GlobalLeadError):
    """The industry knowledge base is missing or inconsistent."""


class WeightProfileError(GlobalLeadError):
    """A scoring weight profile is invalid."""


class FeedbackError(GlobalLeadError):
    """Feedback data cannot be used to optimise a profile."""


class DatasetError(GlobalLeadError):
    """A labelled evaluation dataset is malformed."""
