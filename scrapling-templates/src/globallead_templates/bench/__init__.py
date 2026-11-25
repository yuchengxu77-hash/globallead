"""Synthetic-sample benchmark."""

from .metrics import SampleScore, compare, normalize_scalar, resolve, score_sample
from .runner import BenchmarkReport, render_markdown, run_benchmark

__all__ = [
    "BenchmarkReport",
    "SampleScore",
    "compare",
    "normalize_scalar",
    "render_markdown",
    "resolve",
    "run_benchmark",
    "score_sample",
]
