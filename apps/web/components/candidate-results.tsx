"use client";

import { type FormEvent, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Button } from "./ui/button";
import { useProfile } from "./workspace";
import { WebsiteEvidence } from "./website-evidence";
import { LeadAnalysis } from "./lead-analysis";
import { ImportPreview } from "./import-preview";
import { Pagination } from "./page-ui";

const names: Record<string, string> = {
  official_candidate: "疑似企业官网", business_directory: "企业目录", marketplace: "交易平台",
  social_platform: "社交平台", news_media: "新闻媒体", government: "政府网站", other: "其他", unknown: "未知",
};
const decisions = { confirmed: "确认候选", rejected: "拒绝候选", needs_review: "待进一步核查" };
const analysisStates = {
  not_analyzed: "待分析", completed: "分析有效", insufficient_evidence: "证据不足",
  invalidated: "分析已失效", needs_review: "分析待复核", failed: "分析失败",
};
const extractionStates: Record<string, string> = {
  success: "已提取", partial: "部分提取", no_valid_evidence: "无有效证据或已过期",
  withheld: "证据已隐藏", not_collected: "未采集", failed: "提取失败", insufficient_evidence: "证据不足",
};
const typeLabels = {
  manufacturer: "制造商", distributor: "经销商", importer: "进口商", wholesaler: "批发商",
  retailer: "零售商", service_provider: "服务商", trading_company: "贸易公司", other: "其他", unknown: "未知",
};
type Decision = keyof typeof decisions;
type Review = { id: string; decision: Decision; note: string; reviewer_id: string; reviewed_at: string; potential_duplicate: boolean };
type Candidate = {
  id: string; company_name?: string | null; website_url: string; normalized_host: string; registrable_domain: string | null;
  website_type: string; fixture: boolean; source_type: string;
  assessment: { status: string; confidence_score?: number; explanation?: string; source_url?: string; review_required?: boolean } | null;
  relationships: { candidate_id: string; kind: string }[];
  sources: { query_id: string; query_text: string }[];
  review: Review | null;
  extraction_status: string; analysis_status: keyof typeof analysisStates; match_score: number | null;
};
type Workbench = {
  items: Candidate[]; total: number; page: number; page_size: number;
  summary: Record<string, number>; stages: { name: string; status: string; error: string | null }[];
};
const stageNames: Record<string, string> = {
  keyword_planning: "关键词规划", provider_search: "模拟检索", website_identification: "官网识别",
  website_extraction: "网页提取", ai_analysis: "企业分析", result_processing: "结果处理",
};
const stageStates: Record<string, string> = {
  pending: "待执行", running: "执行中", completed: "已完成", failed: "失败",
  cancelled: "已取消", retry_wait: "等待重试",
};
const summaryLabels: Record<string, string> = {
  job_count: "组织任务", completed_jobs: "已完成任务", partial_jobs: "部分成功任务",
  candidate_count: "本任务候选", query_count: "查询词", pending_review: "待人工核查",
  with_evidence: "有证据", valid_analysis: "有效分析", imported: "已入库",
};

function CandidateFilter({ name, label, options }: { name: string; label: string; options: Record<string, string> }) {
  return <label>{label}<select className="field" name={name}>
    <option value="">{name === "sort" ? "默认顺序" : "全部"}</option>
    {Object.entries(options).map(([value, text]) => <option key={value} value={value}>{text}</option>)}
  </select></label>;
}

export function CandidateResults({ jobId, progress }: { jobId: string; progress: number }) {
  const profile = useProfile();
  const [rows, setRows] = useState<Candidate[] | null>(null);
  const [workbench, setWorkbench] = useState<Workbench>();
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState("");
  const [revision, setRevision] = useState(0);
  const [history, setHistory] = useState<{ id: string; reviews: Review[] }>();
  const [preview, setPreview] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<string | null>(null);
  const [analysis, setAnalysis] = useState<string | null>(null);
  const path = "/search-jobs/" + jobId + "/candidates";
  useEffect(() => {
    const controller = new AbortController();
    const params = new URLSearchParams(filters);
    params.set("page", String(page));
    api<Workbench>("/search-jobs/" + jobId + "/workbench?" + params, { signal: controller.signal }).then(
      data => { if (!controller.signal.aborted) { setRows(data.items); setWorkbench(data); setError(""); } },
      () => { if (!controller.signal.aborted) setError("无法读取候选网站。"); },
    );
    return () => controller.abort();
  }, [jobId, progress, filters, page, revision]);

  function filter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const params = new URLSearchParams();
    new FormData(event.currentTarget).forEach((value, key) => { if (value) params.set(key, String(value)); });
    setPage(1);
    setFilters(params.toString());
    setRevision(current => current + 1);
  }

  async function review(id: string, decision: Decision, note: string, duplicate: boolean) {
    setBusy(id);
    setError("");
    try {
      const saved = await api<NonNullable<Candidate["review"]>>(path + "/" + id + "/review", {
        method: "POST", body: JSON.stringify({ decision, note, potential_duplicate: duplicate }),
      });
      setRows(current => current?.map(row => row.id === id ? { ...row, review: saved } : row) ?? null);
      setHistory(undefined);
      setRevision(current => current + 1);
    } catch {
      setError("审核提交失败，记录未能确认。");
    } finally {
      setBusy(null);
    }
  }

  async function readHistory(id: string) {
    if (history?.id === id) { setHistory(undefined); return; }
    try {
      const detail = await api<{ review_history: Review[] }>(path + "/" + id);
      setHistory({ id, reviews: detail.review_history });
    } catch {
      setError("无法读取审核历史。");
    }
  }

  return <section className="panel mt-4" aria-label="候选网站">
    <h2>候选网站</h2>
    {workbench && <>
      <dl className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5">
        {Object.entries(workbench.summary).map(([key, count]) => <div key={key}>
          <dt className="muted">{summaryLabels[key] ?? key}</dt><dd className="font-semibold">{count}</dd>
        </div>)}
      </dl>
      <ol className="my-3 grid gap-1 border-y py-3 sm:grid-cols-2 lg:grid-cols-3" aria-label="执行阶段">
        {workbench.stages.map(stage => <li key={stage.name}>
          {stageNames[stage.name]} · {stageStates[stage.status]} {stage.error && " · " + stage.error}
        </li>)}
      </ol>
    </>}
    <form className="my-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4" onSubmit={filter}>
      <CandidateFilter name="website_type" label="网站类型" options={names} />
      <CandidateFilter name="review" label="候选审核状态" options={{ pending: "未审核", confirmed: "已确认", rejected: "已拒绝", needs_review: "待复核" }} />
      <CandidateFilter name="analysis" label="企业分析状态" options={analysisStates} />
      <CandidateFilter name="has_evidence" label="有效证据" options={{ true: "有", false: "无" }} />
      <CandidateFilter name="duplicate" label="疑似重复" options={{ true: "有", false: "无" }} />
      <CandidateFilter name="product_match" label="产品匹配" options={{ high: "高", medium: "中", low: "低", unknown: "未知" }} />
      <CandidateFilter name="customer_type" label="分析所得客户类型" options={typeLabels} />
      <CandidateFilter name="sort" label="候选排序" options={{ score: "客户匹配评分", identity: "官网候选置信度", discovered: "发现时间", reviewed: "审核时间" }} />
      <label>最低匹配评分<input className="field" name="min_score" type="number" min={0} max={100} /></label>
      <label>最低官网候选置信度<input className="field" name="min_identity" type="number" min={0} max={100} /></label>
      <Button type="submit">筛选候选</Button>
    </form>
    {error && <div><p role="alert">{error}</p><Button variant="outline" onClick={() => setRevision(value => value + 1)}>重试</Button></div>}
    {!rows && !error && <p role="status">正在读取候选网站…</p>}
    {rows?.length === 0 && <p>暂无候选网站。</p>}
    {rows?.map(row => <article key={row.id} className="border-t py-3 break-words">
      <h3 className="font-medium">{row.company_name ?? row.website_url}</h3>
      {row.company_name && <p>{row.website_url}</p>}
      <p>{row.fixture ? "Fixture / 模拟数据 · " : row.source_type === "authorized" ? "授权来源 · " : row.source_type === "wikidata" ? "Wikidata CC0 · " : "来源待核查 · "}
        {names[row.website_type] ?? row.website_type}</p>
      <p>{row.normalized_host}{row.registrable_domain && ` · 可注册域 ${row.registrable_domain}`}</p>
      <p>{row.assessment?.status === "completed" ? `官网候选置信度 ${row.assessment.confidence_score}/100` :
        row.assessment?.status === "failed" ? "分析失败" : "待分析"} · {row.review ? decisions[row.review.decision] : "待审核"}</p>
      <p>{extractionStates[row.extraction_status] ?? row.extraction_status} · {analysisStates[row.analysis_status]}
        {row.match_score !== null && ` · 客户匹配评分 ${row.match_score}/100`}</p>
      <details><summary>候选与来源标识 · {row.sources.length} 条关键词</summary>
        <p className="muted">{row.id}</p>
        {row.relationships.map(link => <p key={link.candidate_id}>{link.kind} · {link.candidate_id}</p>)}
      </details>
      {row.source_type === "wikidata" && <OpenReferenceDetail endpoint={path + "/" + row.id}
        source={row.assessment?.source_url} />}
      {row.assessment?.explanation && <p>{row.assessment.explanation}</p>}
      {row.source_type === "deepseek_search" && <a className="underline" href={row.website_url}
        target="_blank" rel="noreferrer noopener">打开搜索来源</a>}
      {row.relationships.length > 0 && <p>疑似相关网址 {row.relationships.length} 条</p>}
      {row.review?.potential_duplicate && <p>人工标记疑似重复</p>}
      <ul>{row.sources.map(source => <li key={source.query_id}>来源关键词 · {source.query_text}</li>)}</ul>
      <Button variant="outline" aria-expanded={expanded === row.id}
        onClick={() => setExpanded(expanded === row.id ? null : row.id)}>网页资料与证据</Button>
      {row.source_type === "ted_notice" && profile?.role === "admin" && <Button variant="outline" disabled={busy === row.id}
        onClick={async () => {
          setBusy(row.id);
          setError("");
          try {
            await api("/acquisition/procurement/ted/" + row.id + "/collect", { method: "POST" });
            setExpanded(row.id);
            setRevision(value => value + 1);
          } catch {
            setError("公告采集未提交，请检查 TED 许可和队列状态。");
          } finally {
            setBusy(null);
          }
        }}>采集获准的公告页面</Button>}
      {expanded === row.id && <WebsiteEvidence key={row.id}
        path={path + "/" + row.id + "/website-evidence"}
        revision={progress + ":" + revision + ":" + (row.review?.decision ?? "pending")} />}
      <Button variant="outline" className="ml-2" aria-expanded={analysis === row.id}
        onClick={() => setAnalysis(analysis === row.id ? null : row.id)}>{row.fixture ? "模拟分析报告" : "企业分析报告"}</Button>
      {analysis === row.id && <LeadAnalysis fixture={row.fixture} path={path + "/" + row.id + "/analysis"}
        revision={progress + ":" + (row.review?.decision ?? "pending")} />}
      <div className="my-2 flex flex-wrap gap-2">
        <Button variant="outline" onClick={() => void readHistory(row.id)}>审核历史</Button>
        <Button variant="outline" aria-expanded={preview === row.id}
          onClick={() => setPreview(preview === row.id ? null : row.id)}>{row.fixture ? "模拟入库预览" : "入库预览"}</Button>
      </div>
      {history?.id === row.id && <ul aria-label="网站审核历史">
        {history.reviews.length === 0 && <li>暂无审核操作</li>}
        {history.reviews.map(item => <li key={item.id}>{decisions[item.decision]} · {new Date(item.reviewed_at).toLocaleString()}
          {" · " + item.reviewer_id} {item.potential_duplicate && " · 疑似重复"} {item.note}</li>)}
      </ul>}
      {preview === row.id && <ImportPreview path={path + "/" + row.id} revision={revision}
        onSaved={() => setRevision(current => current + 1)} />}
      {profile?.role === "admin" && <form className="mt-2 flex flex-wrap items-end gap-2" onSubmit={event => {
        event.preventDefault();
        const decision = (event.nativeEvent as SubmitEvent).submitter?.getAttribute("value") as Decision;
        const values = new FormData(event.currentTarget);
        if (decision) void review(row.id, decision, String(values.get("note") ?? ""), values.has("duplicate"));
      }}>
        <label>网站审核备注<input name="note" className="field" maxLength={500} /></label>
        <label className="flex items-center gap-2"><input type="checkbox" name="duplicate"
          defaultChecked={row.review?.potential_duplicate} />标记疑似重复</label>
        {Object.entries(decisions).map(([decision, label]) => (
          <Button key={decision} type="submit" value={decision} variant="outline" disabled={busy !== null}>{label}</Button>
        ))}
      </form>}
    </article>)}
    {workbench && <Pagination page={page} pages={Math.max(1, Math.ceil(workbench.total / workbench.page_size))} move={setPage} />}
  </section>;
}

function OpenReferenceDetail({ endpoint, source }: { endpoint: string; source?: string }) {
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const [match, setMatch] = useState<{ legal_name: string; lei: string; source: string; registered_address: string; status: string }>();
  return <div className="my-2">
    {source && <a className="underline" href={source} target="_blank" rel="noreferrer">Wikidata CC0 原始记录</a>}
    <Button variant="outline" className="ml-2" disabled={busy} onClick={async () => {
      setBusy(true);
      setMatch(undefined);
      setStatus("");
      try {
        const result = await api<{ match: typeof match | null }>(endpoint + "/gleif", {method: "POST"});
        setMatch(result.match ?? undefined);
        if (!result.match) setStatus("GLEIF 未返回唯一的德国法定名称精确匹配。");
      } catch {
        setStatus("暂时无法核验 GLEIF。");
      } finally {
        setBusy(false);
      }
    }}>核验 GLEIF</Button>
    {status && <p role="status">{status}</p>}
    {match && <p><a className="underline" href={match.source} target="_blank" rel="noreferrer">{match.legal_name} · LEI {match.lei}</a>
      {" · "}{match.status}{" · "}{match.registered_address}</p>}
  </div>;
}
