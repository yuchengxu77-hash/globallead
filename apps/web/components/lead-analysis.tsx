"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { Button } from "./ui/button";
import { useProfile } from "./workspace";

const labels: Record<string, string> = {
  manufacturer: "制造商", distributor: "经销商", importer: "进口商", wholesaler: "批发商",
  retailer: "零售商", exporter: "出口商", high: "高", medium: "中", low: "低", unknown: "未知",
  product: "产品匹配", buyer_type: "客户类型", market: "市场匹配", evidence: "证据覆盖",
  procurement: "采购证据", no_evidence: "暂无采购证据", observed_unverified_signal: "未经核实的采购信号",
  conflicting_evidence: "采购证据冲突", observed_match: "来源涉及目标市场",
  conflicting: "市场证据冲突", nonmatching_statement: "来源涉及其他市场",
  company_name: "企业名称", company_types: "企业类型", business_summary: "主营业务",
  product_match: "产品匹配", target_market: "目标市场", verified_procurement: "已核实采购证据",
  not_analyzed: "暂无分析", insufficient_evidence: "有效证据不足", invalidated: "评分已失效",
  failed: "分析失败", needs_review: "分析待核查", completed: "已完成",
};
const decisions: Record<string, string> = {
  confirm_type: "企业类型准确", reject_type: "企业类型错误", match_accurate: "产品匹配准确",
  match_inaccurate: "产品匹配错误", insufficient_reason: "依据不足", false_positive: "误判", false_negative: "漏判",
};
type Feedback = { id: string; decision: string; note: string };
type IndustryScore = {
  scores: Record<string, number>;
  relationship: string;
  company_type: string;
  priority_band: string;
  verified_procurement_evidence_ids: string[];
  reasons: { code: string; text: string; evidence_ids: string[] }[];
  unknowns: { field: string; label: string; next_check: string }[];
  evidence: { id: string; source_url: string; excerpt: string }[];
};
const industryMetrics: Record<string, string> = {
  product_match: "产品匹配", supply_chain_fit: "供应链适配", customer_type_fit: "客户类型适配",
  data_confidence: "数据可信度", priority: "开发优先级",
};
type Report = {
  id: string; status: string; model_version?: string; prompt_version?: string; rule_version?: string;
  error_code?: string; history?: { id: string; model_version: string; analysis_status: string }[];
  analysis: {
    company_name_observed: string | null;
    company_types: { type: string; confidence: string; supporting_evidence_ids?: string[] }[];
    business_summary: string[]; product_match: string; buyer_signal: string; market_alignment: string;
    total_score: number; score_cap: number; missing_information: string[];
    dimensions: Record<string, { score: number; max: number; evidence_ids: string[] }>;
    contradictions: { kind: string; label: string; evidence_id: string }[];
    claims: { kind: string; label: string; evidence_id: string }[];
  } | null;
  evidence?: { id: string; source_url: string; excerpt: string }[];
  feedback?: Feedback[];
};

export function LeadAnalysis({ path, revision, fixture = true }: { path: string; revision: string; fixture?: boolean }) {
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const profile = useProfile();
  const [modelEnabled, setModelEnabled] = useState(false);
  const [modelBusy, setModelBusy] = useState(false);
  const [industry, setIndustry] = useState<IndustryScore>();
  const [industryBusy, setIndustryBusy] = useState(false);
  const [modelResult, setModelResult] = useState<{ model: string; analysis: NonNullable<Report["analysis"]>;
    usage: Record<string, number>; cached?: boolean }>();
  const sources = useRef<HTMLDetailsElement>(null);

  useEffect(() => {
    if (profile?.role !== "admin") return;
    const controller = new AbortController();
    api<{ enabled: boolean; key_configured: boolean }>("/deepseek/status", {signal: controller.signal})
      .then(status => {
        if (!controller.signal.aborted) setModelEnabled(status.enabled && status.key_configured);
      }, () => {});
    return () => controller.abort();
  }, [profile?.role]);

  useEffect(() => {
    const controller = new AbortController();
    api<Report>(path, { signal: controller.signal }).then(
      data => { if (!controller.signal.aborted) { setReport(data); setError(""); } },
      () => { if (!controller.signal.aborted) { setReport(null); setError("无法读取分析报告。"); } },
    );
    return () => controller.abort();
  }, [path, revision]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!report) return;
    const form = event.currentTarget;
    const data = new FormData(form);
    setSaving(true);
    setError("");
    try {
      const feedback = await api<Feedback>(path + "/" + report.id + "/feedback", {
        method: "POST", body: JSON.stringify({ decision: data.get("decision"), note: data.get("note") }),
      });
      setReport(current => current?.id === report.id
        ? { ...current, feedback: [feedback, ...(current.feedback ?? [])] } : current);
      form.reset();
    } catch {
      setError("反馈提交失败。请检查报告是否仍然有效。");
    } finally {
      setSaving(false);
    }
  }

  const analysis = report?.analysis;
  const evidence = report?.evidence ?? [];
  const refs = (ids: string[]) => evidence.flatMap((item, index) => ids.includes(item.id) ? [
    <a key={item.id} className="ml-1 underline" href={"#source-" + item.id}
      onClick={() => { if (sources.current) sources.current.open = true; }}
      aria-label={`查看证据 ${index + 1}`}>[{index + 1}]</a>,
  ] : []);
  const claimRefs = (kind: string, label?: string) => refs((analysis?.claims ?? [])
    .filter(claim => claim.kind === kind && (label === undefined || claim.label === label))
    .map(claim => claim.evidence_id));
  return <section aria-label={fixture ? "模拟分析报告" : "企业分析报告"} className="mt-3 space-y-3 rounded-md border p-4">
    <h4 className="font-semibold">{fixture ? "模拟分析 · Fixture" : "企业商业画像"}</h4>
    {!fixture && <Button variant="outline" disabled={industryBusy} onClick={async () => {
      setIndustryBusy(true);
      setError("");
      setIndustry(undefined);
      try {
        setIndustry(await api<IndustryScore>(path + "/industry-score"));
      } catch {
        setError("行业评分需要可用的企业名称证据。");
      } finally {
        setIndustryBusy(false);
      }
    }}>{industryBusy ? "正在评分…" : "计算行业评分"}</Button>}
    {industry && <section aria-label="行业评分结果" className="space-y-2">
      <p>推断客户类型 {industry.company_type} · 关系 {industry.relationship} · 优先等级 {industry.priority_band}</p>
      <dl className="detail-grid">{Object.entries(industry.scores).map(([key, score]) =>
        <div key={key}><dt>{industryMetrics[key] ?? key}</dt><dd>{score}/100</dd></div>
      )}</dl>
      <p>已核实采购信号 · {industry.verified_procurement_evidence_ids.length} 条</p>
      <details><summary>评分依据和待核验信息</summary>
        <ul className="space-y-2">{industry.reasons.map(reason => <li key={reason.code}>
          <p>{reason.text}</p>
          {industry.evidence.filter(item => reason.evidence_ids.includes(item.id)).map(item =>
            <a key={item.id} className="block underline" href={item.source_url} target="_blank" rel="noreferrer">
              {item.excerpt}
            </a>)}
        </li>)}</ul>
        {industry.unknowns.length > 0 && <ul>{industry.unknowns.map(item =>
          <li key={item.field}>{item.label} · {item.next_check}</li>
        )}</ul>}
      </details>
    </section>}
    {modelEnabled && profile?.role === "admin" && <form onSubmit={async event => {
      event.preventDefault();
      const values = new FormData(event.currentTarget);
      setModelBusy(true);
      setModelResult(undefined);
      setError("");
      try {
        const result = await api<NonNullable<typeof modelResult>>(path + "/deepseek-preview", {
          method: "POST", body: JSON.stringify({ model: values.get("model"), thinking: values.has("thinking") }),
        });
        setModelResult(result);
      } catch {
        setError("DeepSeek 分析未完成，请检查权限、证据与服务器配置。");
      } finally {
        setModelBusy(false);
      }
    }}>
      <label>分析模型 <select name="model" className="field">
        <option value="auto">自动选择 Flash / Pro</option>
        <option value="deepseek-flash">DeepSeek Flash</option>
        <option value="deepseek-v4-pro">DeepSeek V4 Pro</option>
      </select></label>
      <label><input name="thinking" type="checkbox" /> 开启思考</label>
      <Button disabled={modelBusy}>{fixture ? "试算合成证据评分" : "分析企业证据"}</Button>
    </form>}
    {modelResult && <p role="status">{modelResult.model} · {fixture ? "合成证据" : "企业证据"}匹配评分 {modelResult.analysis.total_score}/100
      {modelResult.cached && " · 复用历史分析"}
      {modelResult.usage.total_tokens !== undefined && ` · ${modelResult.usage.total_tokens} Token`}</p>}
    {error && <p role="alert">{error}</p>}
    {!report && !error && <p role="status">正在读取分析报告…</p>}
    {report?.model_version && <p>模型 {report.model_version} · 提示词 {report.prompt_version} · 规则 {report.rule_version}</p>}
    {report && !analysis && <p>{labels[report.status] ?? report.status}{report.error_code && " · " + report.error_code}</p>}
    {analysis && <>
      <p><strong>匹配评分 {analysis.total_score}/100</strong> · 当前上限 {analysis.score_cap}</p>
      <p>来源自述名称 · {analysis.company_name_observed ?? "未知"}{claimRefs("company_name")}</p>
      <ul>{analysis.company_types.map(type => <li key={type.type}>
        企业类型 · {labels[type.type] ?? type.type}（置信度{labels[type.confidence] ?? type.confidence}）
        {refs(type.supporting_evidence_ids ?? [])}
      </li>)}</ul>
      {analysis.business_summary.length > 0 && <ul>{analysis.business_summary.map(summary =>
        <li key={summary}>主营业务 · {summary}{claimRefs("summary", summary)}</li>
      )}</ul>}
      <p>产品匹配 · {labels[analysis.product_match]}</p>
      <p>目标市场 · {labels[analysis.market_alignment]}</p>
      <p>采购信号 · {labels[analysis.buyer_signal]}</p>
      <dl>{Object.entries(analysis.dimensions).map(([key, dimension]) => <div className="flex gap-2" key={key}>
        <dt>{labels[key] ?? key}</dt><dd>{dimension.score}/{dimension.max}
          {refs(dimension.evidence_ids)}
        </dd>
      </div>)}</dl>
      {analysis.missing_information.length > 0 && <p>待补证 · {analysis.missing_information.map(item => labels[item] ?? item).join("、")}</p>}
      {analysis.contradictions.map(item => <p key={item.kind + item.label + item.evidence_id}>
        证据冲突 · {labels[item.label] ?? item.label} {refs([item.evidence_id])}
      </p>)}
      <details ref={sources}>
        <summary>查看证据来源</summary>
        <ol className="list-decimal pl-5">{evidence.map(item => <li key={item.id} id={"source-" + item.id} className="py-1">
          <p>{item.excerpt}</p><p className="break-all text-sm">{item.source_url}</p>
        </li>)}</ol>
      </details>
      <form className="flex flex-wrap items-end gap-2" onSubmit={submit}>
        <label className="grid gap-1">分析反馈
          <select className="rounded border p-2" name="decision">
            {Object.entries(decisions).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        <label className="grid gap-1">反馈说明
          <input className="rounded border p-2" name="note" maxLength={500} />
        </label>
        <Button type="submit" variant="outline" disabled={saving}>提交分析反馈</Button>
      </form>
      {report?.feedback?.map(item => <p key={item.id}>已记录反馈 · {decisions[item.decision]} {item.note}</p>)}
    </>}
    {!!report?.history?.length && <details>
      <summary>历史版本</summary>
      <ul>{report.history.map(item => <li key={item.id}>{item.model_version} · {labels[item.analysis_status]}</li>)}</ul>
    </details>}
  </section>;
}
