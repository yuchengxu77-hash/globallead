"""Extraction: strategies, normalisation, JSON-LD, label/value tables, adaptation."""

from .engine import ExtractionResult, ItemResult, Match, TemplateEngine
from .jsonld import find_nodes, flatten_blocks, resolve_path, scalar_values
from .table import LabelValue, collect_pairs, find_pair, norm_label
from .transforms import OpContext, apply_ops, available_ops, compile_ops, op_help

__all__ = [
    "ExtractionResult",
    "ItemResult",
    "LabelValue",
    "Match",
    "OpContext",
    "TemplateEngine",
    "apply_ops",
    "available_ops",
    "collect_pairs",
    "compile_ops",
    "find_nodes",
    "find_pair",
    "flatten_blocks",
    "norm_label",
    "op_help",
    "resolve_path",
    "scalar_values",
]
