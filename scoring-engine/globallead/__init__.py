"""GlobalLead AI — standalone industrial / automotive lead scoring engine."""

from .engine import ScoringEngine
from .errors import (
    DatasetError,
    FeedbackError,
    GlobalLeadError,
    InputValidationError,
    KnowledgeBaseError,
    WeightProfileError,
)
from .feedback import optimize_weights
from .kb import KnowledgeBase, load_knowledge_base
from .version import ENGINE_NAME, ENGINE_VERSION, SCHEMA_VERSION

__all__ = [
    "ScoringEngine",
    "KnowledgeBase",
    "load_knowledge_base",
    "optimize_weights",
    "GlobalLeadError",
    "InputValidationError",
    "KnowledgeBaseError",
    "WeightProfileError",
    "FeedbackError",
    "DatasetError",
    "ENGINE_NAME",
    "ENGINE_VERSION",
    "SCHEMA_VERSION",
]
