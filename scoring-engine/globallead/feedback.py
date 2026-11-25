"""Constrained, explainable weight optimisation from user feedback.

The optimiser is deliberately small and bounded. It learns a simplex weight
vector over six visible component scores from good/bad outcome labels, with a
prior penalty and per-weight movement limits. It is not an autonomous model:
weights remain auditable, bounded and industry-scoped.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Iterable

from .errors import FeedbackError
from .scoring import WEIGHT_KEYS, WeightProfile, validate_weights
from .util import clamp, stable_hash

_GOOD_LABELS = {
    "good", "good_lead", "qualified", "won", "win", "customer", "priority",
    "1", "true", "yes", "y", "a", "b",
}
_BAD_LABELS = {
    "bad", "bad_lead", "unqualified", "lost", "loss", "competitor", "supplier",
    "unrelated", "0", "false", "no", "n", "c", "d", "no_lead", "not_good",
}


def _parse_label(record: dict[str, Any]) -> int:
    for key in ("label", "outcome", "good_lead", "qualified", "result"):
        if key not in record:
            continue
        value = record[key]
        if isinstance(value, bool):
            return 1 if value else 0
        if isinstance(value, (int, float)):
            return 1 if float(value) >= 0.5 else 0
        text = str(value).strip().casefold().replace(" ", "_")
        if text in _GOOD_LABELS:
            return 1
        if text in _BAD_LABELS:
            return 0
    raise FeedbackError("Feedback record is missing a usable label/outcome")


def _parse_components(record: dict[str, Any]) -> dict[str, float]:
    components = record.get("components") or record.get("scores") or {}
    if not isinstance(components, dict):
        raise FeedbackError("Feedback components must be an object")
    parsed: dict[str, float] = {}
    for key in WEIGHT_KEYS:
        if key not in components:
            raise FeedbackError(f"Feedback is missing component {key!r}")
        try:
            value = float(components[key])
        except (TypeError, ValueError) as exc:
            raise FeedbackError(f"Component {key!r} is not numeric") from exc
        parsed[key] = clamp(value, 0.0, 100.0) / 100.0
    return parsed


def _dot(weights: dict[str, float], features: dict[str, float]) -> float:
    return sum(weights[key] * features[key] for key in WEIGHT_KEYS)


def _auc(good: list[float], bad: list[float]) -> float:
    if not good or not bad:
        return 0.5
    wins = 0.0
    for g in good:
        for b in bad:
            if g > b:
                wins += 1.0
            elif g == b:
                wins += 0.5
    return wins / (len(good) * len(bad))


def _pairwise_accuracy(good: list[float], bad: list[float]) -> float:
    return _auc(good, bad)


def _brier(labels: list[int], scores: list[float]) -> float:
    return sum((score - label) ** 2 for label, score in zip(labels, scores)) / len(labels)


def _accuracy(labels: list[int], scores: list[float], threshold: float = 0.55) -> float:
    correct = sum(1 for label, score in zip(labels, scores) if (score >= threshold) == bool(label))
    return correct / len(labels)


def _metrics(
    good_features: list[dict[str, float]],
    bad_features: list[dict[str, float]],
    weights: dict[str, float],
    threshold: float = 0.55,
) -> dict[str, Any]:
    good_scores = [_dot(weights, features) for features in good_features]
    bad_scores = [_dot(weights, features) for features in bad_features]
    labels = [1] * len(good_scores) + [0] * len(bad_scores)
    scores = good_scores + bad_scores
    return {
        "n": len(labels),
        "good_n": len(good_scores),
        "bad_n": len(bad_scores),
        "threshold": threshold,
        "accuracy": round(_accuracy(labels, scores, threshold), 4),
        "ranking_accuracy": round(_pairwise_accuracy(good_scores, bad_scores), 4),
        "auc": round(_auc(good_scores, bad_scores), 4),
        "brier": round(_brier(labels, scores), 4),
        "good_mean_potential": round(100.0 * sum(good_scores) / max(1, len(good_scores)), 1),
        "bad_mean_potential": round(100.0 * sum(bad_scores) / max(1, len(bad_scores)), 1),
        "separation": round(
            100.0
            * (
                sum(good_scores) / max(1, len(good_scores))
                - sum(bad_scores) / max(1, len(bad_scores))
            ),
            1,
        ),
    }


def _bounded_move(
    weights: dict[str, float],
    key: str,
    delta: float,
    low: dict[str, float],
    high: dict[str, float],
) -> dict[str, float]:
    proposed = dict(weights)
    proposed[key] = clamp(proposed[key] + delta, low[key], high[key])
    others = [k for k in WEIGHT_KEYS if k != key]
    old_rest = sum(weights[k] for k in others)
    new_rest = 1.0 - proposed[key]
    if old_rest <= 0 or new_rest <= 0:
        return dict(weights)
    for other in others:
        proposed[other] = weights[other] * new_rest / old_rest
    # Re-apply bounds and renormalise a few times; this keeps the simplex and
    # the guardrails simultaneously satisfied.
    for _ in range(8):
        changed = False
        for k in WEIGHT_KEYS:
            clipped = clamp(proposed[k], low[k], high[k])
            if abs(clipped - proposed[k]) > 1e-12:
                changed = True
            proposed[k] = clipped
        total = sum(proposed.values())
        if total <= 0:
            return dict(weights)
        proposed = {k: proposed[k] / total for k in WEIGHT_KEYS}
        if not changed:
            break
    return proposed


def optimize_weights(
    records: Iterable[dict[str, Any]],
    prior: dict[str, float] | WeightProfile,
    industry: str = "industrial_auto_parts",
    reg_strength: float = 0.15,
    max_relative_delta: float = 0.35,
    max_absolute_delta: float = 0.05,
    minimum_samples: int = 6,
) -> dict[str, Any]:
    """Fit bounded simplex weights from good/bad feedback.

    The objective combines pairwise ranking loss (a good lead should outrank a
    bad one), a small calibration term and a prior penalty. This is intentionally
    a small-data method: it cannot discover a new feature, only rebalance the
    six visible components.
    """
    prior_weights = prior.weights if isinstance(prior, WeightProfile) else validate_weights(prior)
    prior_weights = validate_weights(prior_weights)
    rows = list(records)
    if len(rows) < minimum_samples:
        raise FeedbackError(
            f"At least {minimum_samples} feedback records are required; got {len(rows)}"
        )
    parsed: list[tuple[int, dict[str, float], str | None]] = []
    for record in rows:
        if not isinstance(record, dict):
            raise FeedbackError("Each feedback record must be an object")
        label = _parse_label(record)
        features = _parse_components(record)
        parsed.append((label, features, record.get("case_id") or record.get("candidate_id")))
    good_features = [features for label, features, _ in parsed if label == 1]
    bad_features = [features for label, features, _ in parsed if label == 0]
    if len(good_features) < 2 or len(bad_features) < 2:
        raise FeedbackError(
            "Feedback needs at least two good and two bad outcomes to learn a direction"
        )

    low = {
        key: max(0.005, prior_weights[key] * (1 - max_relative_delta), prior_weights[key] - max_absolute_delta)
        for key in WEIGHT_KEYS
    }
    high = {
        key: min(0.55, prior_weights[key] * (1 + max_relative_delta), prior_weights[key] + max_absolute_delta)
        for key in WEIGHT_KEYS
    }
    for key in WEIGHT_KEYS:
        if low[key] > high[key]:
            low[key] = high[key] = prior_weights[key]

    pairs = [(g, b) for g in good_features for b in bad_features]
    labels = [1] * len(good_features) + [0] * len(bad_features)
    all_features = good_features + bad_features
    temperature = 0.10
    threshold = 0.55

    def objective(weights: dict[str, float]) -> float:
        pair_loss = 0.0
        for good, bad in pairs:
            margin = _dot(weights, good) - _dot(weights, bad)
            pair_loss += math.log1p(math.exp(clamp(-margin / temperature, -40, 40)))
        pair_loss /= max(1, len(pairs))
        brier = _brier(labels, [_dot(weights, features) for features in all_features])
        prior_penalty = sum((weights[k] - prior_weights[k]) ** 2 for k in WEIGHT_KEYS)
        return pair_loss + 0.25 * brier + reg_strength * prior_penalty

    best = dict(prior_weights)
    best_loss = objective(best)
    steps = (0.04, 0.02, 0.01, 0.005)
    for step in steps:
        for _ in range(6):
            improved = False
            for key in WEIGHT_KEYS:
                for direction in (-1.0, 1.0):
                    candidate = _bounded_move(best, key, direction * step, low, high)
                    loss = objective(candidate)
                    if loss + 1e-12 < best_loss:
                        best, best_loss = candidate, loss
                        improved = True
            if not improved:
                break

    best = {key: best[key] / sum(best.values()) for key in WEIGHT_KEYS}
    before = _metrics(good_features, bad_features, prior_weights, threshold)
    after = _metrics(good_features, bad_features, best, threshold)
    deltas = {key: round(best[key] - prior_weights[key], 4) for key in WEIGHT_KEYS}
    changed = max((abs(value) for value in deltas.values()), default=0.0)
    warnings: list[str] = []
    if len(rows) < 20:
        warnings.append("SMALL_FEEDBACK_SAMPLE")
    if after["ranking_accuracy"] < before["ranking_accuracy"] - 1e-9:
        warnings.append("OPTIMISATION_DID_NOT_IMPROVE_RANKING")
    if changed < 0.001:
        warnings.append("WEIGHTS_ALREADY_NEAR_OPTIMUM")
    if not all(isinstance(value, float) for value in best.values()):
        raise FeedbackError("Optimiser produced invalid weights")

    profile = {
        "id": f"feedback-{stable_hash({'prior': prior_weights, 'rows': rows}, 8)}",
        "industry": industry,
        "weights": {key: round(best[key], 4) for key in WEIGHT_KEYS},
        "source": "user_feedback",
        "notes": [
            "Bounded pairwise optimisation",
            f"Prior penalty {reg_strength}",
            f"Max weight movement ±{max_relative_delta:.0%} / {max_absolute_delta}",
        ],
    }
    return {
        "profile": profile,
        "training": {
            "n": len(rows),
            "good_n": len(good_features),
            "bad_n": len(bad_features),
            "pairs": len(pairs),
            "objective_before": round(objective(prior_weights), 6),
            "objective_after": round(objective(best), 6),
        },
        "prior": {key: round(prior_weights[key], 4) for key in WEIGHT_KEYS},
        "weights": {key: round(best[key], 4) for key in WEIGHT_KEYS},
        "weight_delta": deltas,
        "metrics": {"before": before, "after": after},
        "constraints": {
            "bounds_low": {k: round(v, 4) for k, v in low.items()},
            "bounds_high": {k: round(v, 4) for k, v in high.items()},
            "simplex": True,
        },
        "warnings": warnings,
        "caveats": [
            "Only rebalances the six visible components; it cannot fix missing evidence or a wrong taxonomy.",
            "Feedback labels are treated as ground truth; contradictory labels will flatten the learned weights.",
            "Use a holdout set before adopting a profile in production.",
        ],
    }


@dataclass
class FeedbackSummary:
    n: int
    good_n: int
    bad_n: int
