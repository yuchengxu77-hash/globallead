"use client";

import { Building2, ContactRound, ListTodo } from "lucide-react";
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

export function Dashboard() {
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
  const metrics = [["企业总数", Building2], ["联系人总数", ContactRound], ["待处理任务", ListTodo]] as const;
  return <>
    <PageHeader title="工作台" summary="查看当前组织的企业库和客户开发进度。" />
    {error && <div><p role="alert">无法读取工作台统计。</p><Button variant="outline" onClick={() => setAttempt(value => value + 1)}>重试</Button></div>}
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
    <PageHeader title="AI 客户搜索" summary="填写产品和目标市场条件。" />
    <Notice>当前使用模拟搜索数据，不代表已发现真实海外客户。</Notice>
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
          <p>模拟搜索 · {stateLabel[item.status]}（{item.progress}%） · {item.query_count ?? 0} 条查询 · {item.candidate_count ?? 0} 条候选</p>
          <p>USD {item.actual_cost} · 模拟调用 {item.fixture_call_count} 次 · 外部调用 {item.external_call_count} 次</p>
        </div>
        <Button variant="outline" disabled={submitting || cancelling} onClick={() => openJob(item.id, item)}>查看任务结果</Button>
      </li>)}</ul>
      {history && <Pagination page={historyPage} pages={Math.max(1, Math.ceil(history.total / 10))} move={setHistoryPage} />}
    </section>
    {pollError && <p role="alert">{pollError}</p>}
    {job && <section className="panel mt-4 max-w-3xl">
      <h2>模拟任务</h2>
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

function Analytics() {
  const distribution = [["德国", 16], ["加拿大", 10], ["日本", 6]] as const;
  return <>
    <PageHeader title="数据分析" summary="查看未来的市场分布统计版式。" />
    <Notice>演示数据。以下统计未使用组织企业库。</Notice>
    <section className="panel max-w-3xl">
      <h2>企业市场分布</h2>
      <ul className="grid gap-4 mt-4">{distribution.map(([country, total]) => <li key={country}>
        <div className="flex justify-between mb-1"><span>{country}</span><span>{total} 家</span></div>
        <div className="bar-track" aria-hidden><div className="bar-fill" style={{ width: `${total / 32 * 100}%` }} /></div>
      </li>)}</ul>
    </section>
  </>;
}

function Settings() {
  const profile = useProfile();
  return <>
    <PageHeader title="系统设置" summary="查看当前组织、账户与平台配置。" />
    <section className="panel mb-4">
      <h2 className="mb-4">基础配置</h2>
      <dl className="detail-grid">
        <div><dt>组织名称</dt><dd>{profile?.organization}</dd></div>
        <div><dt>登录邮箱</dt><dd>{profile?.email}</dd></div>
        <div><dt>账户角色</dt><dd>{profile?.role === "admin" ? "管理员" : profile?.role}</dd></div>
        <div><dt>界面语言</dt><dd>简体中文</dd></div>
      </dl>
    </section>
    <SaaSSettings />
  </>;
}

export function SectionPage({ section }: { section: Exclude<Section, "dashboard" | "companies"> }) {
  switch (section) {
    case "search": return <SearchPage />;
    case "contacts":
    case "emails":
    case "tasks": return <SalesPage key={section} section={section} />;
    case "analytics": return <Analytics />;
    case "settings": return <Settings />;
  }
}
