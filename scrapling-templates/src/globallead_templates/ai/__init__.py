"""Constrained, data-only configuration generation."""

from .constraints import (
    DraftTemplate,
    describe_grammar,
    draft_to_template,
    scan_payload,
    validate_draft,
)
from .llm import LLMBackend, ScriptedBackend, build_prompt, propose_with_llm
from .proposer import (
    BlockCandidate,
    FieldRationale,
    Proposal,
    detect_repeated_blocks,
    propose,
    propose_from_html,
)

__all__ = [
    "BlockCandidate",
    "DraftTemplate",
    "FieldRationale",
    "LLMBackend",
    "Proposal",
    "ScriptedBackend",
    "build_prompt",
    "describe_grammar",
    "detect_repeated_blocks",
    "draft_to_template",
    "propose",
    "propose_from_html",
    "propose_with_llm",
    "scan_payload",
    "validate_draft",
]
