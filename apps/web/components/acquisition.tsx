"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useCopy } from "@/lib/preferences";
import { api } from "@/lib/api";
import { useProfile } from "./workspace";
import { Button } from "./ui/button";
import { Input } from "./ui/input";

type Task = {
  id: string;
  status: string;
  request: { product: string };
  queries: { key: string; query: string; status: string; error_code?: string;
    supplier_reported_results?: number; search_cost_cny?: string | null }[];
  candidates: { domain: string; collection_status: string; product_match_sources?: string[]; sources: {url: string; title: string; snippet: string}[] }[];
};

type Permission = { domain: string; status: string; terms: {
  expires_at: string; collection_status?: string; fetch_job_id?: string;
} };

export function Acquisition({ openJob }: { openJob: (id: string) => void }) {
  const t = useCopy();
  const profile = useProfile();
  const [matches, setMatches] = useState<{id: string; name: string; recommended: boolean; scores: {priority: number}}[]>();

  const [tasks, setTasks] = useState<Task[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let disposed = false;
    let timer: ReturnType<typeof setTimeout>;
    const controller = new AbortController();
    async function refresh() {
      try {
        const rows = await api<Task[]>("/acquisition/tasks", { signal: controller.signal });
        if (!disposed) setTasks(rows);
      } catch {
        if (!disposed) setError("无法读取自主获客任务。");
      } finally {
        if (!disposed) timer = setTimeout(refresh, 3000);
      }
    }
    void refresh();
    return () => { disposed = true; controller.abort(); clearTimeout(timer); };
  }, []);

  async function control(id: string, action: string) {
    setBusy(true);
    setError("");
    try {
      const updated = await api<Task>("/acquisition/tasks/" + id + "/" + action, { method: "POST" });
      setTasks(rows => rows.map(item => item.id === updated.id ? updated : item));
    } catch {
      setError("任务操作失败，请刷新状态后重试。");
    } finally {
      setBusy(false);
    }
  }

  return <section className="panel space-y-4" aria-label={t("自主获客", "Acquisition")}>
    <h2>{t("自主获客", "Acquisition")}</h2>
    <form className="grid gap-3" onSubmit={async event => {
      event.preventDefault();
      if (busy) return;
      const data = new FormData(event.currentTarget);
      setBusy(true);
      setError("");
      try {
        const submitter = (event.nativeEvent as SubmitEvent).submitter;
        if (submitter?.getAttribute("value") !== "online") {
          setMatches(undefined);
          setMatches(await api<NonNullable<typeof matches>>("/catalog/match", {
            method: "POST", body: JSON.stringify({ product: data.get("product"), country: data.get("market"), language: t("zh", "en") }),
          }));
          return;
        }
        const task = await api<Task>("/acquisition/tasks", {
          method: "POST", body: JSON.stringify({
            request_id: crypto.randomUUID(), product: data.get("product"),
            markets: [data.get("market")], buyer_types: [data.get("buyer")],
            candidate_target: data.get("candidate_target") ? Number(data.get("candidate_target")) : null,
          }),
        });
        setTasks(rows => [task, ...rows.filter(row => row.id !== task.id)]);
      } catch {
        setError(t("获客请求失败，请检查输入和服务状态。", "Acquisition failed. Check the inputs and service status."));
      } finally {
        setBusy(false);
      }
    }}>
      <label>{t("产品", "Product")}<Input name="product" required minLength={2} maxLength={120} /></label>
      <label>{t("目标市场", "Target market")}<Input name="market" defaultValue="DE" maxLength={80} required /></label>
      <label>{t("客户类型", "Buyer type")}<Input name="buyer" defaultValue="manufacturer" required /></label>
      <label>{t("目标候选数（具备初步企业身份及产品线索，可选）", "Candidate target (preliminary company identity and product evidence, optional)")}<Input name="candidate_target" type="number" min={1} /></label>
      <div className="flex flex-wrap gap-2">
        <Button disabled={busy} type="submit" value="database">{busy ? t("正在处理…", "Working…") : t("先查企业库", "Search company database")}</Button>
        {profile?.role === "admin" && <Button disabled={busy} type="submit" value="online" variant="outline">{t("启动联网获客", "Start online acquisition")}</Button>}
      </div>
    </form>
    {error && <p role="alert">{error}</p>}
    {matches && <div role="status"><h3>{t("企业库匹配", "Company database matches")}</h3>
      {matches.length ? <ul className="activity">{matches.map(row => <li key={row.id}>
        <Link className="underline" href={"/companies/" + row.id}>{row.name}</Link><span>{row.scores.priority}/100</span>
        {row.recommended && <strong>{t("有采购证据", "Purchase evidence available")}</strong>}
      </li>)}</ul> : <p>{t("企业库暂无匹配企业。", "No matches in the company database.")}</p>}
    </div>}
    {tasks.map(task => <details key={task.id} className="border-t py-3">
      <summary>{task.request.product} · {task.status} · {task.candidates.length} 个来源域名</summary>
      {task.candidates.length > 0 && <Button variant="outline" onClick={() => openJob(task.id)}>审核候选与证据</Button>}
      <p>搜索进度 {task.queries.filter(query => query.status !== "pending" && query.status !== "running").length}/{task.queries.length}</p>
      <div className="flex gap-2">
        {["queued", "running"].includes(task.status) && <Button disabled={busy} variant="outline" onClick={() => void control(task.id,"pause")}>暂停</Button>}
        {task.status === "paused" && <Button disabled={busy} variant="outline" onClick={() => void control(task.id,"resume")}>恢复</Button>}
        {["queued", "running", "paused"].includes(task.status) && <Button disabled={busy} variant="outline" onClick={() => void control(task.id,"cancel")}>取消</Button>}
      </div>
      <ul>{task.queries.map(query => <li key={query.key}>{query.query} · {query.status} {query.error_code}
        {query.supplier_reported_results !== undefined && <> · {query.supplier_reported_results} 条供应商结果 ·
          {query.search_cost_cny == null ? " 费用未知" : " ¥" + query.search_cost_cny}</>}
      </li>)}</ul>
      {task.candidates.map(candidate => <details key={candidate.domain}>
        <summary>{candidate.domain} · {candidate.collection_status}
          {!!candidate.product_match_sources?.length && <> · {t("含产品词的来源", "Sources mentioning the product")} {candidate.product_match_sources.length}</>}
        </summary>
        {candidate.sources.map(source => <p key={source.url}>
          <a href={source.url} target="_blank" rel="noreferrer" className="underline">{source.title || source.url}</a>
          <span className="block">{source.snippet}</span>
        </p>)}
      </details>)}
    </details>)}
    <DiscoveryDirectory openJob={openJob} />
    {profile?.role === "admin" && <>
      <ProcurementPilot openJob={openJob} />
      <PermissionReview />
    </>}
  </section>;
}

function ProcurementPilot({ openJob }: { openJob: (id: string) => void }) {
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");

  async function run(route: string, body: object) {
    setBusy(true);
    setStatus("");
    try {
      const result = await api<{ job_id: string; count?: number }>(route, { method: "POST", body: JSON.stringify(body) });
      setStatus(result.count === undefined ? "QA 采集任务已提交。" : `已保存 ${result.count} 份 TED 搜索公告。`);
      openJob(result.job_id);
    } catch {
      setStatus("公开来源操作失败，请检查许可范围和服务状态。");
    } finally {
      setBusy(false);
    }
  }

  return <details className="border-t py-3">
    <summary>德国采购公告与采集沙盒</summary>
    <form className="flex flex-wrap items-end gap-2" onSubmit={event => {
      event.preventDefault();
      if (busy) return;
      const page = Number(new FormData(event.currentTarget).get("page"));
      void run("/acquisition/procurement/ted/search", { request_id: crypto.randomUUID(), page });
    }}>
      <label>TED 公告页<Input type="number" name="page" min={1} max={200} defaultValue={1} required /></label>
      <Button disabled={busy}>查询德国汽车零部件公告</Button>
      <Button type="button" variant="outline" disabled={busy}
        onClick={() => void run("/acquisition/sandbox/books/collect", {})}>运行图书采集沙盒</Button>
    </form>
    {status && <p role="status">{status}</p>}
  </details>;
}

type CompanyPage = {
  items: { id: string; domain: string; company_name: string | null; job_id: string; batches: number }[];
  next_after: string | null;
};

function DiscoveryDirectory({ openJob }: { openJob: (id: string) => void }) {
  const [page, setPage] = useState<CompanyPage>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function load(after = "") {
    setBusy(true);
    setError("");
    try {
      setPage(await api<CompanyPage>("/acquisition/companies?after=" + encodeURIComponent(after)));
    } catch {
      setError("无法读取企业候选库。");
    } finally {
      setBusy(false);
    }
  }

  return <details className="border-t py-3" onToggle={event => {
    if (event.currentTarget.open && !page && !busy) void load();
  }}>
    <summary>企业候选库</summary>
    {busy && <p role="status">正在读取企业候选…</p>}
    {error && <p role="alert">{error}</p>}
    {page?.items.length === 0 && <p>当前组织暂无企业候选。</p>}
    <ul>{page?.items.map(item => <li key={item.id} className="flex flex-wrap items-center gap-2">
      <span>{item.company_name ? `${item.company_name} · ${item.domain}` : item.domain} · {item.batches} 个批次 · 待核验</span>
      <Button variant="outline" onClick={() => openJob(item.job_id)}>查看证据</Button>
    </li>)}</ul>
    <Button variant="outline" disabled={busy} onClick={() => void load()}>刷新首页</Button>
    {page?.next_after && <Button variant="outline" disabled={busy} onClick={() => void load(page.next_after ?? "")}>下一页</Button>}
  </details>;
}

function PermissionReview() {
  const [rows, setRows] = useState<Permission[]>([]);
  const [feedback, setFeedback] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    api<Permission[]>("/acquisition/permissions", { signal: controller.signal })
      .then(setRows, () => { if (!controller.signal.aborted) setFeedback("无法读取网站许可。"); });
    return () => controller.abort();
  }, []);

  return <details className="border-t py-3">
    <summary>网站许可审核</summary>
    <form className="grid gap-3" onSubmit={async event => {
      event.preventDefault();
      if (busy) return;
      const fields = new FormData(event.currentTarget);
      setBusy(true);
      setFeedback("");
      try {
        const saved = await api<Permission>("/acquisition/permissions", {
          method: "POST", body: JSON.stringify({
            domain: fields.get("domain"), status: fields.get("status"), terms_url: fields.get("terms_url"),
            usage_basis: fields.get("usage_basis"), expires_at: new Date(String(fields.get("expires_at"))).toISOString(),
            website_url: fields.get("website_url") || null,
            allowed_paths: String(fields.get("allowed_paths")).split(",").map(path => path.trim()).filter(Boolean),
            allowed_patterns: fields.getAll("allowed_patterns"),
            template_id: String(fields.get("template_id")).trim() || null,
          }),
        });
        setRows(current => [...current.filter(row => row.domain !== saved.domain), saved]
          .sort((left, right) => left.domain.localeCompare(right.domain)));
        setFeedback("网站许可记录已保存。");
      } catch {
        setFeedback("保存失败，请核对域名、依据链接和有效期。");
      } finally {
        setBusy(false);
      }
    }}>
      <label>域名<Input name="domain" required maxLength={253} /></label>
      <label>审核状态<select name="status" defaultValue="pending">
        <option value="pending">待审核</option><option value="approved">已批准</option><option value="rejected">已拒绝</option>
      </select></label>
      <label>许可依据链接<Input name="terms_url" type="url" required maxLength={2048} /></label>
      <label>用途及授权范围<Input name="usage_basis" required maxLength={2000} /></label>
      <label>已核验官网 URL<Input name="website_url" type="url" /></label>
      <label>许可路径（英文逗号分隔）<Input name="allowed_paths" placeholder="/, /unternehmen, /produkte" /></label>
      <fieldset>
        <legend>限定来源路径（可选）</legend>
        {["/catalogue/*", "/en/notice/*/html", "/de/notice/*/html"].map(pattern =>
          <label key={pattern} className="block"><input type="checkbox" name="allowed_patterns" value={pattern} /> {pattern}</label>
        )}
      </fieldset>
      <label>已发布模板 ID（可选）<Input name="template_id" maxLength={80} /></label>
      <label>有效期（本地时间）<Input name="expires_at" type="datetime-local" required /></label>
      <Button disabled={busy}>{busy ? "正在保存…" : "保存审核"}</Button>
    </form>
    <p role="status">{feedback}</p>
    <ul>{rows.map(row => <li key={row.domain}>{row.domain} · {row.status} · {new Date(row.terms.expires_at).toLocaleString()}
      {row.terms.collection_status && <> · {row.terms.collection_status}</>}
    </li>)}</ul>
  </details>;
}
