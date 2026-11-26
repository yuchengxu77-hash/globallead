"use client";

import { TradeCenter } from "@/components/trade-center";
import { Building2, ContactRound, ListTodo } from "lucide-react";
import Link from "next/link";
import { Catalog, ProductCenter } from "./catalog";
import { useCopy } from "@/lib/preferences";
import { useRouter } from "next/navigation";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { SalesPage } from "./sales-workspace";
import type { Section } from "@/lib/navigation";
import { Notice, PageHeader, Pagination } from "./page-ui";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { useProfile } from "./workspace";
import { SaaSSettings } from "./saas-settings";
import { CandidateResults } from "./candidate-results";
import { ExtractionTemplates } from "./extraction-templates";
import { Acquisition } from "./acquisition";

export function Dashboard() {
  const t = useCopy();
  const router = useRouter();
  const [counts, setCounts] = useState<number[]>();
  const [error, setError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    Promise.all(["/companies", "/contacts", "/follow-up-tasks?status=todo", "/follow-up-tasks?status=in_progress"]
      .map(path => api<{ total: number }>(path + (path.includes("?") ? "&" : "?") + "page_size=1", { signal: controller.signal })))
      .then(([companies, contacts, todo, active]) => {
        if (!controller.signal.aborted) {
          setCounts([companies.total, contacts.total, todo.total + active.total]); setError(false);
        }
      }, problem => {
        if (controller.signal.aborted) return;
        if (problem instanceof ApiError && problem.status === 401) router.replace("/login");
        else setError(true);
      });
    return () => controller.abort();
  }, [router, attempt]);
  const metrics = [[t("CRM 企业", "CRM companies"), Building2], [t("联系人总数", "Contacts"), ContactRound], [t("待处理任务", "Open tasks"), ListTodo]] as const;
  return <>
    <PageHeader title={t("工作台", "Overview")} summary={t("查看当前组织的企业和客户开发进度。", "Track companies and sales work in your organization.")} />
    {error && <div><p role="alert">{t("无法读取工作台统计。", "Could not load workspace metrics.")}</p>
      <Button variant="outline" onClick={() => setAttempt(value => value + 1)}>{t("重试", "Retry")}</Button></div>}
    <nav className="mb-4 flex flex-wrap gap-4" aria-label={t("获客入口", "Acquisition shortcuts")}>
      <Link className="underline" href="/ai-lead-gen">{t("开始产品获客", "Find buyers by product")}</Link>
      <Link className="underline" href="/companies">{t("查找企业", "Find companies")}</Link>
      <Link className="underline" href="/crm">{t("跟进 CRM 客户", "Follow up in CRM")}</Link>
    </nav>
    <div className="metric-grid">{metrics.map(([label, Icon], index) => <div className="panel" key={label}>
      <div className="metric-label">{label}<span className="metric-icon"><Icon size={18} aria-hidden /></span></div>
      <p className="metric-value" aria-live="polite">{counts?.[index] ?? "—"}</p>
    </div>)}</div>
  </>;
}

type FixtureJob = {
  id: string; status: string; progress: number; error_summary: string | null; current_stage: string;
  product_keyword: string; target_countries: string[]; target_customer_types: string[]; created_at: string;
  actual_cost: string; budget_limit: string; fixture_call_count: number; external_call_count: number;
  query_count?: number; candidate_count?: number;
};
type FixtureQuery = { id: string; query_text: string; status: string; result_count: number; error_code: string | null };
const activeJob = (status: string) => status === "queued" || status === "running";
const stateLabel: Record<string, string> = {
  queued: "已排队", pending: "待执行", running: "执行中", retry_wait: "等待重试",
  completed: "已完成", partial: "部分成功", failed: "失败", cancelled: "已取消", reconcile: "待对账",
};
const stageLabel: Record<string, string> = {
  keyword_planning: "关键词规划", provider_search: "模拟检索", website_identification: "官网识别",
  website_extraction: "网页提取", ai_analysis: "企业分析", result_processing: "结果处理",
};

function SearchPage() {
  const t = useCopy();
  const [feedback, setFeedback] = useState<{ error: boolean; text: string } | null>(null);
  const [job, setJob] = useState<FixtureJob | null>(null);
  const [queries, setQueries] = useState<FixtureQuery[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [jobId, setJobId] = useState<string>();
  const [history, setHistory] = useState<{ items: FixtureJob[]; total: number }>();
  const [historyPage, setHistoryPage] = useState(1);
  const [historyError, setHistoryError] = useState(false);
  const [cancelling, setCancelling] = useState(false);
  const [retryHistory, setRetryHistory] = useState(0);
  const [pollError, setPollError] = useState("");
  const sending = useRef(false);
  const request = useRef<{ input: string; id: string } | null>(null);
  const currentStatus = job?.status;
  useEffect(() => {
    const saved = new URL(window.location.href).searchParams.get("job");
    if (saved && /^[0-9a-f-]{36}$/i.test(saved)) setJobId(saved);
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    api<{ items: FixtureJob[]; total: number }>("/search-jobs?page_size=10&page=" + historyPage, {
      signal: controller.signal,
    }).then(
      result => { if (!controller.signal.aborted) { setHistory(result); setHistoryError(false); } },
      () => { if (!controller.signal.aborted) setHistoryError(true); },
    );
    return () => controller.abort();
  }, [historyPage, jobId, currentStatus, retryHistory]);
  useEffect(() => {
    if (!jobId) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    const path = "/search-jobs/" + jobId;
    async function poll() {
      try {
        const [current, rows] = await Promise.all([
          api<FixtureJob>(path, { signal: controller.signal }),
          api<FixtureQuery[]>(path + "/queries", { signal: controller.signal }),
        ]);
        if (controller.signal.aborted) return;
        setJob(current);
        setQueries(rows);
        setPollError("");
        if (activeJob(current.status)) timer = setTimeout(poll, 1500);
      } catch (error) {
        if (!controller.signal.aborted) {
          if (error instanceof ApiError && [401, 404, 422].includes(error.status)) {
            setPollError("无法访问此搜索任务。");
            return;
          }
          setPollError("暂时无法读取进度，正在重试。");
          timer = setTimeout(poll, 4000);
        }
      }
    }
    void poll();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [jobId]);

  function openJob(id: string, current?: FixtureJob) {
    if (id === jobId) return;
    setQueries([]);
    setPollError("");
    setJob(current ?? null);
    setJobId(id);
    const url = new URL(window.location.href);
    url.searchParams.set("job", id);
    window.history.replaceState(null, "", url);
  }

  async function validate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const keyword = String(data.get("keyword")).trim();
    const country = String(data.get("country")).trim();
    if (keyword.length < 2 || country.length < 2) {
      setFeedback({ error: true, text: "产品关键词与目标国家或地区各需至少 2 个字符。" });
      return;
    }
    if ((event.nativeEvent as SubmitEvent).submitter?.getAttribute("value") !== "run") {
      setFeedback({ error: false, text: "输入校验通过，未提交任务。" });
      return;
    }
    if (sending.current) return;
    sending.current = true;
    setSubmitting(true);
    try {
      const buyer = String(data.get("type"));
      const buyerNames: Record<string, string> = { "进口商": "Importer", "经销商": "Distributor", "制造商": "Manufacturer" };
      const input = {
        product_keyword: keyword, target_countries: [country === "德国" ? "Germany" : country],
        target_customer_types: [buyerNames[buyer] ?? buyer],
      };
      const serialized = JSON.stringify(input);
      if (request.current?.input !== serialized) request.current = { input: serialized, id: crypto.randomUUID() };
      const current = await api<FixtureJob>("/search-jobs", {
        method: "POST", body: JSON.stringify({ ...input, request_id: request.current.id }),
      });
      request.current = null;
      openJob(current.id, current);
      setFeedback(null);
    } catch (error) {
      setFeedback({ error: true, text: error instanceof Error ? error.message : "提交失败。" });
    } finally {
      sending.current = false;
      setSubmitting(false);
    }
  }
  async function cancel(jobId: string) {
    setCancelling(true);
    try {
      const result = await api<FixtureJob>("/search-jobs/" + jobId + "/cancel", { method: "POST" });
      setJob(current => current?.id === result.id ? result : current);
    } catch {
      setFeedback({ error: true, text: "取消请求失败，请重试。" });
    } finally {
      setCancelling(false);
    }
  }
  return <>
    <PageHeader title={t("AI 智能获客", "AI acquisition")} summary={t("填写产品和目标市场。", "Enter a product and target market.")} />
    <Link className="inline-block underline mb-4" href="/scoring">{t("企业库获客", "Database acquisition")}</Link>
    <Acquisition openJob={openJob} />
    <AutomotiveProductLookup />
    <section className="panel" aria-label="开放企业数据">
      <h2>德国汽车零部件 · 真实企业候选</h2>
      <p>使用 Wikidata CC0 结构化数据发现企业。官网和行业归属需核验，资料不足时仍可查看来源。</p>
      <Button type="button" disabled={submitting} onClick={async () => {
        setSubmitting(true);
        setFeedback(null);
        try {
          const open = await api<{id: string; count: number}>("/open-reference/german-auto-parts", {method:"POST"});
          window.history.replaceState(null, "", "?job=" + open.id);
          setJobId(open.id);
          setFeedback({error: false, text: `发现 ${open.count} 家开放数据候选`});
        } catch {
          setFeedback({error: true, text: "无法获取开放数据候选，请确认管理员权限及数据源状态。"});
        } finally {
          setSubmitting(false);
        }
      }}>发现真实企业</Button>
    </section>
    <DeepSeekSearch openJob={openJob} />
    <Notice>下方模拟搜索用于演示。</Notice>
    <form className="panel grid gap-4 max-w-3xl" onSubmit={validate} onChange={() => setFeedback(null)}>
      <label>产品关键词<Input name="keyword" required minLength={2} maxLength={120} placeholder="例如：工业阀门" /></label>
      <div className="detail-grid">
        <label>目标国家或地区<Input name="country" required minLength={2} maxLength={80} placeholder="例如：德国" /></label>
        <label>客户类型<select name="type" className="field" required defaultValue="">
          <option value="" disabled>请选择</option><option>进口商</option><option>经销商</option>
          <option>制造商</option><option>其他</option>
        </select></label>
      </div>
      {feedback && <p role={feedback.error ? "alert" : "status"} className={feedback.error ? "error" : "muted"}>{feedback.text}</p>}
      <div className="flex flex-wrap gap-2"><Button type="submit">校验输入</Button>
        <Button type="submit" value="run" disabled={submitting}>{submitting ? "正在提交…" : "运行模拟搜索"}</Button></div>
    </form>
    <section className="panel mt-4" aria-label="搜索任务历史">
      <h2>搜索任务历史</h2>
      {historyError && <div><p role="alert">无法读取任务历史。</p>
        <Button variant="outline" onClick={() => setRetryHistory(value => value + 1)}>重试</Button></div>}
      {!history && !historyError && <p role="status">正在读取历史任务…</p>}
      {history?.items.length === 0 && <p>暂无搜索任务。</p>}
      <ul className="activity">{history?.items.map(item => <li key={item.id} className="flex-wrap">
        <div><strong>{item.product_keyword}</strong>
          <p>{item.target_countries.join("、")} · {item.target_customer_types.join("、")} · {new Date(item.created_at).toLocaleString()}</p>
          <p>{item.external_call_count ? "外部数据" : "模拟搜索"} · {stateLabel[item.status]}（{item.progress}%） · {item.query_count ?? 0} 条查询 · {item.candidate_count ?? 0} 条候选</p>
          <p>USD {item.actual_cost} · 模拟调用 {item.fixture_call_count} 次 · 外部调用 {item.external_call_count} 次</p>
        </div>
        <Button variant="outline" disabled={submitting || cancelling} onClick={() => openJob(item.id, item)}>查看任务结果</Button>
      </li>)}</ul>
      {history && <Pagination page={historyPage} pages={Math.max(1, Math.ceil(history.total / 10))} move={setHistoryPage} />}
    </section>
    {pollError && <p role="alert">{pollError}</p>}
    {job && <section className="panel mt-4 max-w-3xl">
      <h2>{job.external_call_count ? "开放数据任务" : "模拟任务"}</h2>
      <p>{job.product_keyword} · {job.target_countries.join("、")} · {job.target_customer_types.join("、")}</p>
      <p>{stateLabel[job.status] ?? job.status} · {job.progress}% {job.error_summary && <span> · {job.error_summary}</span>}</p>
      <p>阶段 · {stageLabel[job.current_stage] ?? job.current_stage} · 预算 USD {job.budget_limit} · 已用 USD {job.actual_cost}</p>
      <ul className="activity">
        {queries.map(query => <li key={query.id}>
          <span>{query.query_text}</span>
          <span>{stateLabel[query.status] ?? query.status} · {query.result_count} 条模拟结果{query.error_code && ` · ${query.error_code}`}</span>
        </li>)}
      </ul>
      {activeJob(job.status) && <Button variant="outline" disabled={cancelling} onClick={() => void cancel(job.id)}>取消任务</Button>}
    </section>}
    {job && <CandidateResults key={job.id} jobId={job.id} progress={job.progress} />}
  </>;
}

type SearchSource = { url: string; title: string; snippet: string };
type SearchLead = { domain: string; sources: SearchSource[] };

type ProductReference = {
  version: string;
  hs_disclaimer: string;
  items: {
    id: string; name_zh: string; name_en: string; category_name: string;
    search_terms: Record<string, string>; buyer_archetypes: { id: string; name_zh: string; entry_offer: string }[];
    hs_candidates: { id: string; code_display: string; description_zh: string }[];
  }[];
};

function AutomotiveProductLookup() {
  const [result, setResult] = useState<ProductReference>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  return <section className="panel" aria-label="汽车零部件知识库">
    <h2>汽车零部件知识库</h2>
    <form className="flex flex-wrap items-end gap-2" onSubmit={async event => {
      event.preventDefault();
      const keyword = String(new FormData(event.currentTarget).get("product") ?? "").trim();
      if (busy || !keyword) return;
      setBusy(true);
      setError("");
      setResult(undefined);
      try {
        setResult(await api<ProductReference>("/automotive-knowledge/products?" + new URLSearchParams({ keyword })));
      } catch {
        setError("无法查询汽车零部件知识库。");
      } finally {
        setBusy(false);
      }
    }}>
      <label>产品名称<Input name="product" required maxLength={120} placeholder="例如：气缸体" /></label>
      <Button disabled={busy}>{busy ? "查询中…" : "查找产品术语"}</Button>
    </form>
    {error && <p role="alert">{error}</p>}
    {result && <p role="status">知识库 {result.version} · {result.items.length} 个匹配产品</p>}
    {result?.items.map(item => <details key={item.id} open>
      <summary>{item.name_zh} · {item.name_en} · {item.category_name}</summary>
      <dl className="detail-grid">{Object.entries(item.search_terms).map(([language, term]) =>
        <div key={language}><dt>{language}</dt><dd>{term}</dd></div>
      )}</dl>
      <ul>{item.buyer_archetypes.map(buyer => <li key={buyer.id}>{buyer.name_zh} · {buyer.entry_offer}</li>)}</ul>
      <ul>{item.hs_candidates.map(code => <li key={code.id}>{code.code_display} · {code.description_zh}</li>)}</ul>
    </details>)}
    {!!result?.items.length && <p className="muted">{result.hs_disclaimer}</p>}
  </section>;
}

function DeepSeekSearch({ openJob }: { openJob: (id: string) => void }) {
  const profile = useProfile();
  const [enabled, setEnabled] = useState(false);
  const [results, setResults] = useState<SearchLead[]>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const sending = useRef(false);
  useEffect(() => {
    if (profile?.role !== "admin") return;
    const controller = new AbortController();
    api<{ enabled: boolean; key_configured: boolean; search_enabled: boolean }>(
      "/deepseek/status", { signal: controller.signal },
    ).then(status => {
      if (!controller.signal.aborted) setEnabled(status.enabled && status.key_configured && status.search_enabled);
    }, () => {});
    return () => controller.abort();
  }, [profile?.role]);
  if (profile?.role !== "admin") return null;
  return <section className="panel mt-4" aria-label="DeepSeek 联网搜索">
    <h2>DeepSeek 联网搜索</h2>
    <p>候选按来源域名分组。搜索摘要和来源链接供人工核验。</p>
    {!enabled && <p>联网搜索尚未启用。请在系统设置检查连接及商业数据使用授权。</p>}
    <form onSubmit={async event => {
      event.preventDefault();
      if (!enabled || sending.current) return;
      const fields = new FormData(event.currentTarget);
      sending.current = true;
      setBusy(true);
      setError("");
      setResults(undefined);
      try {
        const response = await api<{ candidates: SearchLead[]; job_id: string }>("/deepseek/search", {
          method: "POST",
          body: JSON.stringify({ query: fields.get("query"), count: Number(fields.get("count")), save_job: true }),
        });
        setResults(response.candidates);
        openJob(response.job_id);
      } catch (problem) {
        setError(problem instanceof ApiError && problem.status === 429
          ? "供应商暂时限流，请稍后重试。" : "联网搜索未完成，请检查供应商权限与服务状态。");
      } finally {
        sending.current = false;
        setBusy(false);
      }
    }}>
      <label>搜索词<Input name="query" required maxLength={128} disabled={!enabled}
        placeholder="例如：automotive brake parts distributor Germany" /></label>
      <label>期望结果数<Input name="count" type="number" min={1} max={50} defaultValue={10} disabled={!enabled} /></label>
      <Button disabled={!enabled || busy}>{busy ? "正在查询…" : "运行联网搜索"}</Button>
    </form>
    {error && <p role="alert">{error}</p>}
    {results && <p role="status">{results.length} 个候选域名</p>}
    {results?.map(lead => <details key={lead.domain}>
      <summary>{lead.domain} · {lead.sources.length} 个来源</summary>
      <ul>{lead.sources.map(source => <li key={source.url}>
        <a className="underline" href={source.url} target="_blank" rel="noreferrer noopener">{source.title || source.url}</a>
        <p>{source.snippet}</p>
      </li>)}</ul>
    </details>)}
  </section>;
}

function Settings() {
  const t = useCopy();
  const profile = useProfile();
  return <>
    <PageHeader title={t("系统设置", "Settings")} summary={t("查看当前组织、账户与平台配置。", "Manage the current organization, account and platform settings.")} />
    <section className="panel mb-4">
      <h2 className="mb-4">基础配置</h2>
      <dl className="detail-grid">
        <div><dt>组织名称</dt><dd>{profile?.organization}</dd></div>
        <div><dt>登录邮箱</dt><dd>{profile?.email}</dd></div>
        <div><dt>账户角色</dt><dd>{profile?.role === "admin" ? "管理员" : profile?.role}</dd></div>
        <div><dt>{t("界面语言", "Interface language")}</dt><dd>{t("简体中文", "English")}</dd></div>
      </dl>
    </section>
    {profile?.role === "admin" && <><DeepSeekSettings /><DeepSeekUsage /></>}
    <SaaSSettings />
  </>;
}

type UsageEstimate = { off_peak: string; peak: string };

type DeepSeekUsageData = {
  model_calls: number;
  model_calls_without_cost: number;
  reported_search_cost_cny: string | null;
  search_calls_without_cost: number;
  cache_hit_tokens: number;
  cache_miss_tokens: number;
  application_analysis_cache_hits: number;
  search_calls: number;
  prompt_tokens: number;
  completion_tokens: number;
  reasoning_tokens?: number | null;
  known_cache_hit_ratio: number | null;
  estimated_cny: UsageEstimate;
  estimated_cache_savings_cny: UsageEstimate;
  period_estimates_cny?: Record<"today" | "month", UsageEstimate>;
  by_model?: Record<string, { calls: number; estimated_cny: UsageEstimate }>;
};

function DeepSeekUsage() {
  const t = useCopy();
  const [usage, setUsage] = useState<DeepSeekUsageData>();
  const [error, setError] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    api<DeepSeekUsageData>("/deepseek/usage", { signal: controller.signal }).then(setUsage, () => {
      if (!controller.signal.aborted) setError(true);
    });
    return () => controller.abort();
  }, []);
  const range = (value: UsageEstimate | undefined) =>
    value ? `¥${value.off_peak}–¥${value.peak}` : "暂无记录";
  return <section className="panel mb-4" aria-label="DeepSeek 用量">
    <h2>{t("DeepSeek 用量", "DeepSeek usage")}</h2>
    {error && <p role="alert">用量暂时无法读取。</p>}
    {!error && !usage && <p role="status">正在读取用量…</p>}
    {usage && <>
      <dl className="detail-grid">
        <div><dt>{t("模型调用", "Model calls")}</dt><dd>{usage.model_calls}</dd></div>
        <div><dt>{t("搜索调用", "Search calls")}</dt><dd>{usage.search_calls}</dd></div>
        <div><dt>{t("已报告搜索费用", "Reported search fees")}</dt><dd>{usage.reported_search_cost_cny === null ? "—" : "¥" + usage.reported_search_cost_cny}</dd></div>
        <div><dt>{t("未报告费用的搜索调用", "Search calls with unknown fees")}</dt><dd>{usage.search_calls_without_cost}</dd></div>
        <div><dt>{t("无法估算费用的模型调用", "Model calls without an estimate")}</dt><dd>{usage.model_calls_without_cost}</dd></div>
        <div><dt>{t("Token 缓存命中 / 未命中", "Token cache hits / misses")}</dt><dd>{usage.cache_hit_tokens} / {usage.cache_miss_tokens}</dd></div>
        <div><dt>{t("应用分析缓存命中", "Application analysis cache hits")}</dt><dd>{usage.application_analysis_cache_hits}</dd></div>
        <div><dt>{t("输入 Token", "Input tokens")}</dt><dd>{usage.prompt_tokens}</dd></div>
        <div><dt>{t("输出 Token", "Output tokens")}</dt><dd>{usage.completion_tokens}</dd></div>
        <div><dt>{t("已报告思考 Token", "Reported reasoning tokens")}</dt><dd>{usage.reasoning_tokens ?? "暂无记录"}</dd></div>
        <div><dt>{t("已报告缓存命中率", "Reported token cache hit rate")}</dt><dd>{usage.known_cache_hit_ratio === null ? "暂无记录" :
          new Intl.NumberFormat("zh-CN", { style: "percent", maximumFractionDigits: 2 }).format(usage.known_cache_hit_ratio)}</dd></div>
        <div><dt>{t("估算缓存节省", "Estimated token cache savings")}</dt><dd>{range(usage.estimated_cache_savings_cny)}</dd></div>
        <div><dt>{t("今日模型费用估算", "Estimated model fees today")}</dt><dd>{range(usage.period_estimates_cny?.today)}</dd></div>
        <div><dt>{t("本月模型费用估算", "Estimated model fees this month")}</dt><dd>{range(usage.period_estimates_cny?.month)}</dd></div>
        <div><dt>{t("累计模型费用估算", "Total estimated model fees")}</dt><dd>{range(usage.estimated_cny)}</dd></div>
      </dl>
      {Object.entries(usage.by_model ?? {}).map(([model, value]) =>
        <p key={model}>{model} · {value.calls} 次 · {range(value.estimated_cny)}</p>)}
      <p>{t("模型金额按空闲及高峰单价估算，统计使用北京时间。应用缓存从 V4.4 开始计数。", "Model estimates use off-peak and peak rates and Beijing time. Application cache counting starts in V4.4.")}</p>
    </>}
  </section>;
}

function DeepSeekSettings() {
  const [config, setConfig] = useState<{ enabled: boolean; key_configured: boolean;
    base_url: string; default_model: string; deep_model: string; search_enabled: boolean;
    can_configure_key: boolean }>();
  const [feedback, setFeedback] = useState("");
  const [checking, setChecking] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    api<NonNullable<typeof config>>("/deepseek/status", { signal: controller.signal }).then(setConfig, () => {
      if (!controller.signal.aborted) setFeedback("暂时无法读取 DeepSeek 配置。");
    });
    return () => controller.abort();
  }, []);
  return <section className="panel mb-4" aria-label="DeepSeek 配置">
    <h2>DeepSeek 配置</h2>
    {config && <>
      <p>{config.enabled && config.key_configured ? "已配置，等待连接测试" : "真实模型未启用"}</p>
      <p>{config.base_url} · {config.default_model} / {config.deep_model}</p>
      <p>应用额度默认为不限。已保存的密钥不会回显。</p>
      {config.can_configure_key && <form onSubmit={async event => {
        event.preventDefault();
        const form = event.currentTarget;
        const key = new FormData(form).get("key");
        form.reset();
        setChecking(true);
        try {
          await api("/deepseek/credential", {method: "PUT", body: JSON.stringify({key})});
          setConfig(current => current && {...current, key_configured: true});
          setFeedback("密钥已保存。可以测试 API 连接。");
        } catch {
          setFeedback("无法保存密钥，请检查格式后重试。");
        } finally {
          setChecking(false);
        }
      }}>
        <label>新 DeepSeek API Key<Input name="key" type="password" required minLength={19} maxLength={243}
          autoComplete="off" spellCheck={false} /></label>
        <Button disabled={checking}>{config.key_configured ? "更换密钥" : "保存密钥"}</Button>
      </form>}
      <p>联网搜索 {config.search_enabled ? "已获授权并启用" : "关闭，等待数据使用授权"}</p>
      <Button disabled={checking || !config.enabled || !config.key_configured}
        onClick={async () => {
          setChecking(true);
          try {
            const result = await api<{ models: string[] }>("/deepseek/check", { method: "POST" });
            setFeedback(result.models.length ? "账户返回模型：" + result.models.join("、") : "账户未返回受支持的模型。");
          } catch {
            setFeedback("连接测试失败，请检查服务器凭据或网络。");
          } finally {
            setChecking(false);
          }
        }}>测试 API 连接</Button>
    </>}
    {feedback && <p role="status">{feedback}</p>}
  </section>;
}

function CommercialPage({ section }: { section: Section }) {
  const t = useCopy();
  const profile = useProfile();
  const labels = {
    crawlers: t("授权采集", "Approved collection"), usage: t("用量与成本", "Usage and costs"),
  } as const;
  return <>
    <PageHeader title={labels[section as keyof typeof labels] ?? ""} />
    {section === "usage" ? (profile?.role === "admin" ? <DeepSeekUsage /> : <Notice>{t("仅组织管理员可查看。", "Available to organization administrators.")}</Notice>)
      : <Acquisition openJob={id => window.location.assign("/search?job=" + id)} />}
  </>;
}

export function SectionPage({ section }: { section: Exclude<Section, "dashboard" | "companies" | "crm"> }) {
  switch (section) {
    case "search": return <SearchPage />;
    case "templates": return <ExtractionTemplates />;
    case "contacts":
    case "emails":
    case "tasks": return <SalesPage key={section} section={section} />;
    case "scoring": return <Catalog scoring />;
    case "crawlers": return <CommercialPage section={section} />;
    case "customs": return <CustomsPage />;
    case "supply-chain": return <TradeCenter graph />;
    case "products": return <ProductCenter />;
    case "usage": return <CommercialPage section={section} />;
    case "settings": return <Settings />;
  }
}

function CustomsPage() {
  const profile = useProfile();
  return <TradeCenter admin={profile?.role === 'admin'} />;
}
