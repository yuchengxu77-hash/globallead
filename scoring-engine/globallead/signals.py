"""Evidence-backed procurement signal and trade-history scoring."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .kb import KnowledgeBase
from .models import Candidate, Signal, TradeRecord, UserProfile
from .textnorm import similarity
from .util import clamp, log_scale, recency_factor


@dataclass
class SignalItem:
    id: str
    kind: str
    type: str
    label: str
    date: str | None
    actual: bool
    relevance: float
    reliability: float
    recency: float
    contribution: float
    evidence_id: str | None
    description: str
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "type": self.type,
            "label": self.label,
            "date": self.date,
            "class": "actual" if self.actual else "inferred",
            "relevance": round(self.relevance, 3),
            "source_reliability": round(self.reliability, 3),
            "recency_factor": round(self.recency, 3),
            "contribution": round(self.contribution, 1),
            "evidence_id": self.evidence_id,
            "description": self.description,
            "note": self.note,
        }


@dataclass
class SignalDetail:
    score: float
    state: str
    actual_score: float
    inferred_score: float
    trade_import_score: float
    supply_side_score: float
    actual_count: int
    inferred_count: int
    trade_import_count: int
    trade_export_count: int
    items: list[SignalItem]
    notes: list[str] = field(default_factory=list)
    unknowns: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "score": round(self.score, 1),
            "state": self.state,
            "actual_score": round(self.actual_score, 1),
            "inferred_score": round(self.inferred_score, 1),
            "trade_import_score": round(self.trade_import_score, 1),
            "supply_side_score": round(self.supply_side_score, 1),
            "actual_count": self.actual_count,
            "inferred_count": self.inferred_count,
            "trade_import_count": self.trade_import_count,
            "trade_export_count": self.trade_export_count,
            "items": [item.to_dict() for item in self.items],
            "notes": self.notes,
            "unknowns": self.unknowns,
        }


def _hs_prefix_match(left: str | None, right: str | None) -> float:
    if not left or not right:
        return 0.0
    length = 0
    for a, b in zip(left, right):
        if a != b:
            break
        length += 1
    if length >= 6:
        return 1.0
    if length >= 4:
        return 0.75
    return 0.0


def _aggregate(weights: list[float], scale: float = 0.82) -> float:
    remaining = 1.0
    for weight in weights:
        remaining *= 1.0 - scale * clamp(weight)
    return 1.0 - remaining


class SignalScorer:
    def __init__(self, kb: KnowledgeBase):
        self.kb = kb

    def match(
        self,
        user: UserProfile,
        candidate: Candidate,
        as_of,
        evidence_by_claim: dict[str, str] | None = None,
    ) -> SignalDetail:
        evidence_by_claim = evidence_by_claim or {}
        config = self.kb.confidence_config
        half_life = float(config.get("recency_half_life_days", 540))
        user_codes = list(user.product.hs_codes)
        product_text = user.product.core_text

        items: list[SignalItem] = []
        actual_weights: list[float] = []
        inferred_weights: list[float] = []
        notes: list[str] = []
        unknowns: list[str] = []
        seen_signals: set[str] = set()

        for signal in candidate.signals:
            if signal.id in seen_signals:
                continue
            seen_signals.add(signal.id)
            info = self.kb.signal_info(signal.type)
            type_weight = float(info.get("weight", 0.3))
            actual = info.get("class", "inferred") == "actual"
            relevance = (
                signal.relevance
                if signal.relevance is not None
                else similarity(product_text, signal.description, self.kb.synonyms)
            )
            recency, _ = recency_factor(signal.date, as_of, half_life)
            source_rel = self.kb.source_reliability_value(signal.source_type, False)
            if not signal.source_url:
                source_rel *= 0.75
            raw = type_weight * relevance * recency * source_rel * signal.strength
            effective = clamp(raw * (1.65 if actual else 1.40))
            evidence_id = evidence_by_claim.get(signal.description) or f"ev:signal:{signal.id}"
            item = SignalItem(
                id=signal.id,
                kind="signal",
                type=signal.type,
                label=self.kb.signal_label(signal.type),
                date=signal.date,
                actual=actual,
                relevance=relevance,
                reliability=source_rel,
                recency=recency,
                contribution=100.0 * 0.82 * effective,
                evidence_id=evidence_id,
                description=signal.description,
                note="" if relevance >= 0.2 else "Low product relevance",
            )
            items.append(item)
            if relevance < 0.15:
                notes.append(f"Signal {signal.id} has low product relevance")
            if actual:
                actual_weights.append(effective)
            else:
                inferred_weights.append(effective)

        trade_import_weights: list[float] = []
        supply_side_weights: list[float] = []
        trade_import_count = 0
        trade_export_count = 0
        seen_trades: set[str] = set()
        for trade in candidate.trade_history:
            if trade.id in seen_trades:
                continue
            seen_trades.add(trade.id)
            direction = self._direction(candidate, trade)
            relevance = 0.0
            hs = _hs_prefix_match(trade.hs_code, user_codes[0] if user_codes else None)
            if len(user_codes) > 1:
                hs = max(_hs_prefix_match(trade.hs_code, code) for code in user_codes)
            desc_sim = similarity(product_text, trade.product_desc, self.kb.synonyms)
            relevance = max(hs, 0.90 * desc_sim)
            recency, _ = recency_factor(trade.date, as_of, half_life)
            source_rel = self.kb.source_reliability_value(trade.source_type, False)
            if not trade.source_url:
                source_rel *= 0.8
            if trade.value_usd and trade.value_usd > 0:
                value_factor = 0.55 + 0.45 * log_scale(trade.value_usd, 10_000, 20_000_000)
            else:
                value_factor = 0.60
            raw = relevance * recency * source_rel * value_factor
            effective = clamp(raw * 1.55)
            evidence_id = f"ev:trade:{trade.id}"
            actual = direction == "import"
            item = SignalItem(
                id=trade.id,
                kind="trade",
                type="import_record" if actual else ("export_record" if direction == "export" else "trade_unknown"),
                label="进口记录" if actual else ("出口记录" if direction == "export" else "贸易记录（方向未知）"),
                date=trade.date,
                actual=actual,
                relevance=relevance,
                reliability=source_rel,
                recency=recency,
                contribution=100.0 * 0.82 * effective,
                evidence_id=evidence_id,
                description=trade.product_desc or f"HS {trade.hs_code}",
                note="",
            )
            if direction == "import":
                trade_import_count += 1
                trade_import_weights.append(effective)
            elif direction == "export":
                trade_export_count += 1
                supply_side_weights.append(effective)
                item.note = "Export activity suggests supply-side rather than buying"
            else:
                item.note = "Trade direction unknown; not counted as demand"
                unknowns.append(f"trade_direction:{trade.id}")
            items.append(item)

        actual_score = 100.0 * _aggregate(actual_weights)
        inferred_score = min(70.0, 100.0 * _aggregate(inferred_weights, scale=0.72))
        trade_import_score = 100.0 * _aggregate(trade_import_weights)
        supply_side_score = 100.0 * _aggregate(supply_side_weights)

        observed = max(actual_score, trade_import_score)
        if actual_score and trade_import_score:
            observed = max(observed, 0.55 * actual_score + 0.45 * trade_import_score)
        if observed > 0:
            state = "observed"
            score = max(observed, 0.45 * inferred_score)
        elif inferred_score > 0:
            state = "inferred"
            score = inferred_score
        elif candidate.research.search_completed and len(candidate.research.sources_checked) >= 2:
            state = "absent"
            score = 10.0
            notes.append("Search completed across at least two source types; no demand signal found")
        else:
            state = "unknown"
            score = 32.0
            notes.append("Procurement sources were not searched; unknown is not treated as zero demand")
            unknowns.append("procurement_search")

        if supply_side_score > 40:
            notes.append("Candidate shows export activity; this is supply-side, not a buying signal")
        if not candidate.signals and not candidate.trade_history:
            unknowns.append("procurement_signals")
        if state == "inferred":
            notes.append("Inferred demand (expansion/launch) is capped below observed buying behaviour")

        items.sort(key=lambda item: -item.contribution)
        return SignalDetail(
            score=round(clamp(score, 0.0, 100.0), 1),
            state=state,
            actual_score=actual_score,
            inferred_score=inferred_score,
            trade_import_score=trade_import_score,
            supply_side_score=supply_side_score,
            actual_count=len(actual_weights),
            inferred_count=len(inferred_weights),
            trade_import_count=trade_import_count,
            trade_export_count=trade_export_count,
            items=items,
            notes=notes,
            unknowns=unknowns,
        )

    @staticmethod
    def _direction(candidate: Candidate, trade: TradeRecord) -> str:
        if trade.direction in {"import", "export"}:
            return trade.direction
        name = candidate.name.casefold()
        if trade.importer and name and (name in trade.importer.casefold() or trade.importer.casefold() in name):
            return "import"
        if trade.exporter and name and (name in trade.exporter.casefold() or trade.exporter.casefold() in name):
            return "export"
        return "unknown"
