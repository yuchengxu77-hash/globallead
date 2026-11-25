"""Human-readable, evidence-cited explanations in Chinese or English."""

from __future__ import annotations

from typing import Any

from .company_type import TypeDetail
from .evidence import EvidenceCatalog
from .models import Case
from .product import ProductMatchDetail
from .relationship import RelationshipDetail
from .scoring import ScaleDetail
from .signals import SignalDetail
from .supply_chain import SupplyChainDetail
from .kb import KnowledgeBase
from .market import MarketDetail
from .util import human_join


_REL_ZH = {
    "customer": "终端客户",
    "channel_customer": "渠道客户",
    "supplier": "上游供应商",
    "competitor": "竞争对手",
    "unrelated": "无明确关系",
    "unknown": "关系待确认",
}
_REL_EN = {
    "customer": "customer",
    "channel_customer": "channel customer",
    "supplier": "supplier",
    "competitor": "competitor",
    "unrelated": "unrelated",
    "unknown": "role unresolved",
}
_STATE_ZH = {
    "observed": "已观察到实际采购信号",
    "inferred": "仅有推断性需求信号",
    "absent": "已完成检索但未发现信号",
    "unknown": "未检索，信号未知",
}
_STATE_EN = {
    "observed": "observed buying behaviour",
    "inferred": "inferred demand only",
    "absent": "searched, no signal found",
    "unknown": "not searched / unknown",
}
_ACCESS_ZH = {
    "direct": "总部位于目标市场",
    "served": "有证据服务目标市场",
    "region_direct": "总部位于目标区域",
    "regional": "仅同区域，未证明服务目标市场",
    "unknown": "国家未知",
    "out_of_market": "不在目标市场",
}
_ACCESS_EN = {
    "direct": "headquartered in target market",
    "served": "evidence of serving the target market",
    "region_direct": "headquartered in target region",
    "regional": "same region only; service not evidenced",
    "unknown": "country unknown",
    "out_of_market": "outside target market",
}


def _direction(score: float, positive: float = 70.0, negative: float = 45.0) -> str:
    if score >= positive:
        return "positive"
    if score <= negative:
        return "negative"
    return "neutral"


def _relationship_label(value: str, language: str) -> str:
    return (_REL_ZH if language == "zh" else _REL_EN).get(value, value)


def _state_label(value: str, language: str) -> str:
    return (_STATE_ZH if language == "zh" else _STATE_EN).get(value, value)


def _access_label(value: str, language: str) -> str:
    return (_ACCESS_ZH if language == "zh" else _ACCESS_EN).get(value, value)


def _reason(
    code: str,
    direction: str,
    text: str,
    evidence_ids: list[str] | None = None,
    knowledge_refs: list[str] | None = None,
    impact: float = 0.0,
    basis: str = "evidence",
) -> dict[str, Any]:
    return {
        "code": code,
        "direction": direction,
        "text": text,
        "evidence_ids": evidence_ids or [],
        "knowledge_refs": knowledge_refs or [],
        "impact": round(float(impact), 2),
        "basis": basis,
    }


def _unknown(field: str, label_zh: str, label_en: str, impact_zh: str, impact_en: str, next_zh: str, next_en: str, language: str) -> dict[str, Any]:
    return {
        "field": field,
        "label": label_zh if language == "zh" else label_en,
        "impact": impact_zh if language == "zh" else impact_en,
        "next_check": next_zh if language == "zh" else next_en,
    }


class ExplanationBuilder:
    def __init__(self, kb: KnowledgeBase, language: str = "zh"):
        self.kb = kb
        self.language = "zh" if language == "zh" else "en"

    def build(
        self,
        case: Case,
        product: ProductMatchDetail,
        chain: SupplyChainDetail,
        type_detail: TypeDetail,
        market: MarketDetail,
        signal: SignalDetail,
        scale: ScaleDetail,
        relationship: RelationshipDetail,
        composite: dict[str, Any],
        confidence: dict[str, Any],
        catalog: EvidenceCatalog,
        contradictions: list[dict[str, Any]],
        warnings: list[str],
        component_scores: dict[str, float] | None = None,
    ) -> dict[str, Any]:
        zh = self.language == "zh"
        component_scores = component_scores or {}
        reasons: list[dict[str, Any]] = []
        product_ev = catalog.ids_for(["products"], limit=4)
        type_ev = catalog.ids_for(["customer_type", "manufacturing"], limit=4)
        identity_ev = catalog.ids_for(["identity"], limit=2)
        manufacturing_ev = catalog.ids_for(["manufacturing"], limit=3)
        confidence_ev = catalog.all_ids(external_only=True, limit=4)

        # Products
        relation_desc = "；".join(
            f"{self.kb.category_label(r.get('category'), self.language)}（{r.get('kind')}）"
            for r in product.category_relations[:3]
        ) or ("未识别" if zh else "not identified")
        terms = human_join(product.matched_terms, max_items=5, empty="无显著关键词")
        if product.score >= 60:
            text = (
                f"产品语义匹配 {product.score:.1f}/100：候选主营为“{product.best_product or '未披露'}”，"
                f"与“{case.user.product.name}”存在 {terms} 等交集；品类关系：{relation_desc}。"
                if zh
                else f"Product semantic match {product.score:.1f}/100: candidate offering "
                f"“{product.best_product or 'not disclosed'}” shares {terms} with "
                f"“{case.user.product.name}”; category relations: {relation_desc}."
            )
        else:
            text = (
                f"产品语义匹配 {product.score:.1f}/100：未发现足够的产品、应用或规格交集；"
                f"品类关系：{relation_desc}。"
                if zh
                else f"Product semantic match {product.score:.1f}/100: insufficient overlap in "
                f"product, application or specification; category relations: {relation_desc}."
            )
        reasons.append(
            _reason(
                "PRODUCT_MATCH",
                _direction(product.score, 60, 42),
                text,
                product_ev,
                impact=composite["component_contributions"].get("product_match", 0),
                basis="evidence+inference",
            )
        )

        # Supply chain
        path_labels = " → ".join(
            self.kb.category_label(c, self.language) for c in chain.relation_path
        ) or ("未建立路径" if zh else "no path")
        stage_zh = {
            "downstream_customer": "下游客户",
            "channel_customer": "渠道客户",
            "supplier": "上游供应商",
            "peer": "同环节同业",
            "adjacent": "相邻环节",
            "unrelated": "无供应链关系",
            "unknown": "关系未知",
        }.get(chain.stage, chain.stage)
        stage_en = {
            "downstream_customer": "downstream customer",
            "channel_customer": "channel customer",
            "supplier": "supplier",
            "peer": "same-stage peer",
            "adjacent": "adjacent stage",
            "unrelated": "unrelated",
            "unknown": "unknown",
        }.get(chain.stage, chain.stage)
        chain_text = (
            f"供应链匹配 {chain.score:.1f}/100：路径 {path_labels}；判定为{stage_zh}。"
            if zh
            else f"Supply-chain fit {chain.score:.1f}/100: path {path_labels}; role {stage_en}."
        )
        reasons.append(
            _reason(
                "SUPPLY_CHAIN_FIT",
                _direction(chain.score, 70, 30),
                chain_text,
                catalog.ids_for(["products", "manufacturing"], limit=3),
                knowledge_refs=[f"kb:category:{c}" for c in chain.relation_path[:2]],
                impact=composite["component_contributions"].get("supply_chain_fit", 0),
                basis="evidence+kb",
            )
        )

        # Customer type
        target_labels = human_join(
            [
                self.kb.type_label(
                    self.kb.normalize_customer_type(t) or t, self.language
                )
                for t in (case.user.target_customer_types or [])
            ],
            max_items=4,
            empty="未指定" if zh else "not specified",
        )
        type_text = (
            f"企业类型识别为{self.kb.type_label(type_detail.primary, 'zh')}"
            f"（置信度 {type_detail.confidence:.2f}）；目标类型：{target_labels}。"
            if zh
            else f"Enterprise type: {self.kb.type_label(type_detail.primary, 'en')} "
            f"(confidence {type_detail.confidence:.2f}); targets: {target_labels}."
        )
        reasons.append(
            _reason(
                "CUSTOMER_TYPE",
                _direction(component_scores.get("customer_type_fit", 50.0), 65, 40)
                if type_detail.primary != "unknown"
                else "negative",
                type_text,
                type_ev,
                impact=composite["component_contributions"].get("customer_type_fit", 0),
                basis="evidence+rules",
            )
        )

        # Market
        market_text = (
            f"市场匹配 {market.score:.1f}/100：候选位于"
            f"{self.kb.market_label(market.candidate_country, 'zh')}，目标市场"
            f"{self.kb.market_label(market.target, 'zh')}；准入：{_access_label(market.access, 'zh')}；"
            f"需求指数 {market.demand_index:.2f}。"
            if zh
            else f"Market fit {market.score:.1f}/100: candidate in "
            f"{self.kb.market_label(market.candidate_country, 'en')}; target "
            f"{self.kb.market_label(market.target, 'en')}; access: "
            f"{_access_label(market.access, 'en')}; demand index {market.demand_index:.2f}."
        )
        if market.compliance_gaps:
            market_text += (
                f" 合规缺口：{human_join(market.compliance_gaps)}。"
                if zh
                else f" Compliance gap: {human_join(market.compliance_gaps)}."
            )
        reasons.append(
            _reason(
                "MARKET_FIT",
                _direction(market.score, 72, 50),
                market_text,
                identity_ev,
                knowledge_refs=market.knowledge_refs,
                impact=composite["component_contributions"].get("market_fit", 0),
                basis="evidence+kb",
            )
        )

        # Procurement signal
        signal_label = _state_label(signal.state, self.language)
        signal_text = (
            f"采购信号 {signal.score:.1f}/100（{signal_label}）：实际信号 {signal.actual_count} 条，"
            f"推断性信号 {signal.inferred_count} 条，进口记录 {signal.trade_import_count} 条。"
            if zh
            else f"Procurement signal {signal.score:.1f}/100 ({signal_label}): "
            f"{signal.actual_count} actual, {signal.inferred_count} inferred, "
            f"{signal.trade_import_count} import records."
        )
        if signal.items:
            lead = signal.items[0]
            signal_text += (
                f" 最强信号：{lead.label}（{lead.date or '日期未知'}）。"
                if zh
                else f" Strongest: {lead.label} ({lead.date or 'date unknown'})."
            )
        reasons.append(
            _reason(
                "PROCUREMENT_SIGNAL",
                "positive"
                if signal.state == "observed"
                else ("neutral" if signal.state in {"inferred", "unknown"} else "negative"),
                signal_text,
                [item.evidence_id for item in signal.items[:4] if item.evidence_id],
                impact=composite["component_contributions"].get("procurement_signal", 0),
                basis="evidence" if signal.state == "observed" else "evidence+inference",
            )
        )

        # Scale
        reasons.append(
            _reason(
                "COMMERCIAL_SCALE",
                "positive" if scale.score >= 65 else ("negative" if scale.unknown else "neutral"),
                (
                    f"商业规模 {scale.score:.1f}/100（{scale.band}）：{human_join(scale.notes)}。"
                    if zh
                    else f"Commercial scale {scale.score:.1f}/100 ({scale.band}): {human_join(scale.notes)}."
                ),
                manufacturing_ev,
                impact=composite["component_contributions"].get("commercial_scale", 0),
                basis="evidence" if not scale.unknown else "prior",
            )
        )

        # Relationship
        rel_text = (
            f"关系判定：{_relationship_label(relationship.relationship, 'zh')}"
            f"（置信度 {relationship.confidence:.2f}）。"
            if zh
            else f"Relationship: {_relationship_label(relationship.relationship, 'en')} "
            f"(confidence {relationship.confidence:.2f})."
        )
        if relationship.relationship == "competitor":
            rel_text += (
                " 自有产品与贵司供给高度重叠，按竞争对手处理，优先级封顶。"
                if zh
                else " Product overlap indicates a competitor; priority is capped."
            )
        elif relationship.relationship == "supplier":
            rel_text += (
                " 该企业处于上游，不应作为客户开发。"
                if zh
                else " Upstream position means it is not a customer target."
            )
        reasons.append(
            _reason(
                "RELATIONSHIP",
                "negative" if relationship.relationship in {"competitor", "supplier", "unrelated"} else "neutral",
                rel_text,
                catalog.ids_for(["products", "customer_type"], limit=3),
                impact=0.0,
                basis="evidence+rules",
            )
        )

        # Confidence
        dims = confidence.get("dimensions", {})
        covered = sum(1 for d in dims.values() if d.get("coverage", 0) >= 0.9)
        conf_text = (
            f"证据可信度 {confidence['score']:.1f}/100：外部证据 {confidence['external_evidence_count']} 条，"
            f"覆盖 {covered}/{len(dims)} 个维度；"
            f"{len({row.domain for row in catalog.external() if row.domain})} 个独立域名。"
            if zh
            else f"Evidence confidence {confidence['score']:.1f}/100: "
            f"{confidence['external_evidence_count']} external items covering {covered}/{len(dims)} "
            f"dimensions across "
            f"{len({row.domain for row in catalog.external() if row.domain})} independent domains."
        )
        if confidence.get("no_external_evidence"):
            conf_text += (
                " 仅有企业自述/输入数据，未当作已证实事实。"
                if zh
                else " Input claims only; not treated as verified fact."
            )
        reasons.append(
            _reason(
                "EVIDENCE_CONFIDENCE",
                _direction(confidence["score"], 65, 40),
                conf_text,
                confidence_ev,
                impact=0.0,
                basis="evidence",
            )
        )

        # Contradictions are explicit reasons too.
        for contradiction in contradictions:
            code = contradiction.get("code", "CONTRADICTION")
            if zh:
                text = contradiction.get("text_zh") or contradiction.get("text") or "证据存在冲突。"
            else:
                text = contradiction.get("text_en") or contradiction.get("text") or "Evidence conflicts."
            reasons.append(
                _reason(
                    code,
                    "negative",
                    text,
                    contradiction.get("evidence_ids", []),
                    impact=0.0,
                    basis="evidence",
                )
            )

        reasons.sort(
            key=lambda r: (
                0 if r["code"] in {"COMPETITOR_OVERLAP", "MARKET_FIT", "PROCUREMENT_SIGNAL"} else 1,
                -abs(float(r["impact"])),
            )
        )
        top_reasons = [r for r in reasons if r["impact"] > 0][:4]

        # Unknowns: unknown is a state, not a negative fact.
        unknowns: list[dict[str, Any]] = []
        if type_detail.primary == "unknown":
            unknowns.append(
                _unknown(
                    "customer_type",
                    "企业类型未识别",
                    "Enterprise type unresolved",
                    "目标类型适配只能使用中性先验；优先级受限。",
                    "Target-type fit uses a neutral prior; priority is capped.",
                    "查官网“关于我们”、IATF 证书、客户案例与招聘信息。",
                    "Check About page, IATF certificate, customer references and job posts.",
                    self.language,
                )
            )
        if not product.user_category:
            unknowns.append(
                _unknown(
                    "user_product.category",
                    "贵司产品品类未识别",
                    "Supplier product category unresolved",
                    "供应链路径与部分语义匹配不可用。",
                    "Supply-chain path and part of semantic matching are unavailable.",
                    "在产品资料中补充品类或 HS 编码。",
                    "Add a category or HS code to the supplier product profile.",
                    self.language,
                )
            )
        if not market.eligible:
            unknowns.append(
                _unknown(
                    "market_access",
                    "目标市场准入未证实",
                    "Target-market access not evidenced",
                    "可能低估或误判跨境渠道客户；优先级封顶。",
                    "Cross-border channel potential may be misjudged; priority is capped.",
                    "核实当地子公司、客户、进口记录或代理关系。",
                    "Verify local subsidiary, customers, import records or agency.",
                    self.language,
                )
            )
        if signal.state == "unknown":
            unknowns.append(
                _unknown(
                    "procurement_signal",
                    "采购信号未检索",
                    "Procurement signal not searched",
                    "按中性值处理，不代表没有需求。",
                    "Neutral score used; this is not evidence of no demand.",
                    "检索海关进口、招标、RFQ、扩产/招聘新闻。",
                    "Search customs imports, tenders, RFQs, expansion and hiring news.",
                    self.language,
                )
            )
        if confidence.get("no_external_evidence"):
            unknowns.append(
                _unknown(
                    "evidence",
                    "缺少外部证据",
                    "No external evidence",
                    "可信度被限制在 30 分以内，优先级同步折减。",
                    "Confidence is capped at 30 and priority is discounted.",
                    "补充官网、海关、认证机构、新闻等可引用来源。",
                    "Add citable official-site, customs, certification-body or news sources.",
                    self.language,
                )
            )
        if product.unknowns:
            unknowns.append(
                _unknown(
                    "product_specs",
                    "产品/规格信息不完整",
                    "Product/spec information incomplete",
                    "语义匹配可能偏保守。",
                    "Semantic matching may be conservative.",
                    "补充 HS 编码、材料、工艺、应用场景。",
                    "Add HS codes, materials, processes and applications.",
                    self.language,
                )
            )

        # Next actions
        actions: list[dict[str, Any]] = []
        if relationship.relationship == "competitor":
            actions.append(
                {
                    "code": "STOP_AS_CUSTOMER",
                    "priority": 1,
                    "text": "停止按客户开发；如仍有价值，转入竞品情报或代工合作评估。"
                    if zh
                    else "Stop customer outreach; consider competitor intelligence or subcontracting instead.",
                }
            )
        if relationship.relationship == "supplier":
            actions.append(
                {
                    "code": "SUPPLIER_REVIEW",
                    "priority": 1,
                    "text": "转入供应商评估，不作为销售线索。"
                    if zh
                    else "Move to supplier evaluation; not a sales lead.",
                }
            )
        if relationship.relationship == "unknown":
            actions.append(
                {
                    "code": "VERIFY_ROLE",
                    "priority": 1,
                    "text": "先确认采购角色（自产/分销/终端使用）与采购品类，再投入开发。"
                    if zh
                    else "Confirm the buying role (manufacture/distribute/use) before investing.",
                }
            )
        if market.compliance_gaps:
            actions.append(
                {
                    "code": "CLOSE_COMPLIANCE_GAP",
                    "priority": 1,
                    "text": f"补齐目标市场要求的 {human_join(market.compliance_gaps)} 或准备等效审核材料。"
                    if zh
                    else f"Close the target-market requirement: {human_join(market.compliance_gaps)}.",
                }
            )
        if not market.eligible and relationship.is_customer:
            actions.append(
                {
                    "code": "VERIFY_MARKET_ACCESS",
                    "priority": 1,
                    "text": "核实其是否服务目标市场，再决定是否跨境开发。"
                    if zh
                    else "Verify that it serves the target market before cross-border outreach.",
                }
            )
        if signal.state in {"unknown", "absent"}:
            actions.append(
                {
                    "code": "SEARCH_BUYING_SIGNALS",
                    "priority": 2,
                    "text": "补充海关进口、招标、RFQ、扩产与采购招聘信号。"
                    if zh
                    else "Add customs, tender, RFQ, expansion and procurement-hiring signals.",
                }
            )
        elif signal.state == "inferred":
            actions.append(
                {
                    "code": "QUALIFY_SIGNAL",
                    "priority": 2,
                    "text": "以扩产/新品信号为切入点，向采购或项目负责人确认时间表与 RFQ。"
                    if zh
                    else "Use the expansion/launch signal to qualify timing and the RFQ owner.",
                }
            )
        if confidence.get("no_external_evidence"):
            actions.append(
                {
                    "code": "COLLECT_EVIDENCE",
                    "priority": 1,
                    "text": "先补齐可引用外部证据，再使用本评分做排序。"
                    if zh
                    else "Collect citable external evidence before ranking on this score.",
                }
            )
        if relationship.is_customer and composite["priority_band"] in {"A", "B"}:
            actions.append(
                {
                    "code": "CONTACT_PROCUREMENT",
                    "priority": 2,
                    "text": "联系采购/供应链负责人，提供同类零件案例、IATF 证书与 PPAP 能力说明。"
                    if zh
                    else "Contact procurement with comparable-part cases, IATF certificate and PPAP capability.",
                }
            )
        if not actions:
            actions.append(
                {
                    "code": "MONITOR",
                    "priority": 3,
                    "text": "保持监测，待出现明确采购信号后再评分。"
                    if zh
                    else "Monitor and rescore when a clear buying signal appears.",
                }
            )
        actions.sort(key=lambda item: item["priority"])

        # Summary
        band = composite["priority_band"]
        rel_label = _relationship_label(relationship.relationship, self.language)
        if zh:
            summary = (
                f"{case.candidate.name}（{self.kb.market_label(market.candidate_country, 'zh')}）"
                f"判定为{rel_label}，企业类型为{self.kb.type_label(type_detail.primary, 'zh')}。"
                f"匹配度 {composite['match_score']:.1f}，采购潜力 {composite['purchase_potential']:.1f}，"
                f"证据可信度 {confidence['score']:.1f}，采购信号为{_state_label(signal.state, 'zh')}。"
                f"开发优先级 {band}（{composite['priority']:.1f}/100，{composite['priority_label']}）。"
            )
            if top_reasons:
                summary += "主要依据：" + "；".join(
                    r["text"].split("：", 1)[0] for r in top_reasons[:2]
                ) + "。"
        else:
            summary = (
                f"{case.candidate.name} ({self.kb.market_label(market.candidate_country, 'en')}) is "
                f"classified as {rel_label}, type {self.kb.type_label(type_detail.primary, 'en')}. "
                f"Match {composite['match_score']:.1f}, potential {composite['purchase_potential']:.1f}, "
                f"evidence confidence {confidence['score']:.1f}, procurement signal: "
                f"{_state_label(signal.state, 'en')}. Priority {band} "
                f"({composite['priority']:.1f}/100)."
            )

        separation = {
            "match": (
                "匹配度只衡量产品、供应链、企业类型与目标市场的结构适配，不使用证据数量或采购信号。"
                if zh
                else "Match measures structural product, supply-chain, type and market fit only; "
                "evidence volume and buying signals are excluded."
            ),
            "evidence": (
                "证据可信度只衡量来源、覆盖、互证与时效，不提高匹配度，只折减优先级。"
                if zh
                else "Evidence confidence measures source quality, coverage, corroboration and recency; "
                "it discounts priority but never increases match."
            ),
            "procurement": (
                f"采购信号独立计算并经证据引用；当前状态为“{_state_label(signal.state, 'zh')}”。未知不视为无需求。"
                if zh
                else f"Procurement signal is scored separately and cited; state is "
                f"“{_state_label(signal.state, 'en')}”. Unknown is not treated as no demand."
            ),
        }

        risk_flags: list[str] = []
        if relationship.relationship in {"competitor", "supplier", "unrelated"}:
            risk_flags.append(relationship.relationship)
        if relationship.relationship == "unknown":
            risk_flags.append("relationship_unknown")
        if not market.eligible:
            risk_flags.append("market_ineligible")
        if confidence["score"] < 40:
            risk_flags.append("low_confidence")
        if confidence.get("no_external_evidence"):
            risk_flags.append("no_external_evidence")
        if signal.state == "unknown":
            risk_flags.append("signal_unknown")
        if signal.state == "inferred":
            risk_flags.append("signal_inferred_only")
        if market.compliance_gaps:
            risk_flags.append("compliance_gap")
        if type_detail.primary == "unknown":
            risk_flags.append("type_unknown")
        if contradictions:
            risk_flags.append("contradictory_evidence")

        return {
            "summary": summary,
            "separation": separation,
            "reasons": reasons,
            "top_drivers": [r["code"] for r in top_reasons],
            "unknowns": unknowns,
            "next_actions": actions,
            "risk_flags": risk_flags,
        }


def find_contradictions(
    case: Case,
    type_detail: TypeDetail,
    relationship: RelationshipDetail,
    catalog: EvidenceCatalog,
    language: str = "zh",
) -> list[dict[str, Any]]:
    contradictions: list[dict[str, Any]] = []
    declared = type_detail.declared
    if (
        declared
        and type_detail.primary != "unknown"
        and declared != type_detail.primary
        and type_detail.confidence >= 0.55
    ):
        evidence_ids = catalog.ids_for(["customer_type", "manufacturing"], limit=3)
        contradictions.append(
            {
                "code": "TYPE_MISMATCH",
                "severity": 0.7,
                "text_zh": (
                    f"企业自述类型为 {declared}，但文本证据更支持 "
                    f"{type_detail.primary}；已按证据类型评分并降低可信度。"
                ),
                "text_en": (
                    f"Declared type {declared} conflicts with detected {type_detail.primary}; "
                    "the detected type is used with a confidence penalty."
                ),
                "evidence_ids": evidence_ids,
            }
        )
    if declared and relationship.relationship == "competitor" and type_detail.confidence >= 0.5:
        contradictions.append(
            {
                "code": "DECLARED_BUYER_BUT_COMPETITOR",
                "severity": 0.8,
                "text_zh": "该企业自述为采购方，但产品目录与贵司供给高度重叠，竞争关系优先。",
                "text_en": "Declared as a buyer, but the product catalogue overlaps the supplier's offering; competitor relation takes precedence.",
                "evidence_ids": catalog.ids_for(["products"], limit=3),
            }
        )
    return contradictions
