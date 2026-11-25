"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { useCopy } from "@/lib/preferences";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { PageHeader, Pagination } from "./page-ui";
import { useProfile } from "./workspace";

type Entry = { id: string; line: number; name: string; domain: string | null; country: string;
  industry: string; notes: string; canonical_id?: string; error?: string; identity_review?: { evidence: string } };
type Match = { id: string; name: string; score: number; matched_terms: string[] };
type Batch = { id: string; status: string; source: { label: string; type: string; sha256: string };
  summary: { valid?: number; failed?: number; error?: string } };
type BatchDetail = Batch & { rows: Entry[]; next: number | null };
type CatalogPage = { items: Entry[]; total: number; page_size: number };
const fields = ["name", "domain", "country", "industry", "notes"] as const;

export function Catalog({ scoring = false }: { scoring?: boolean }) {
  const t = useCopy();
  const profile = useProfile();
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState("");
  const [list, setList] = useState<CatalogPage>();
  const [selected, setSelected] = useState<string[]>([]);
  const [results, setResults] = useState<Match[]>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [view, setView] = useState<"search" | "import">("search");
  const failure = t("无法完成操作，请检查输入后重试。", "The request failed. Check your input and try again.");

  useEffect(() => {
    const controller = new AbortController();
    api<CatalogPage>("/catalog/companies?page=" + page + "&" + filters, { signal: controller.signal })
      .then(setList, () => { if (!controller.signal.aborted) setError(failure); });
    return () => controller.abort();
  }, [page, filters, view, failure]);

  async function score(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setResults(undefined);
    const form = new FormData(event.currentTarget);
    try {
      setResults(await api<Match[]>("/catalog/match", { method: "POST", body: JSON.stringify({
        product: form.get("product"), country: form.get("market"), ids: selected,
      }) }));
    } catch { setError(failure); }
    finally { setBusy(false); }
  }

  return <>
    <PageHeader title={scoring ? t("数据库获客与评分", "Database acquisition and scoring") : t("全球企业库", "Company database")}
      summary={t("检索本组织已审核的企业来源，按产品关键词筛选目标企业。", "Search your organization’s reviewed records and shortlist companies by product.")} />
    {!scoring && <div className="flex flex-wrap gap-2 mb-4">
      <Button variant={view === "search" ? "default" : "outline"} onClick={() => setView("search")}>{t("企业检索", "Search catalog")}</Button>
      {profile?.role === "admin" && <Button variant={view === "import" ? "default" : "outline"} onClick={() => setView("import")}>{t("导入与审核", "Import and review")}</Button>}
      <Link className="self-center underline" href="/crm">{t("正式 CRM", "CRM records")}</Link>
    </div>}
    {view === "import" ? <CatalogImports /> : <>
      <section className="panel mb-4">
        <form className="catalog-controls" onSubmit={event => {
          event.preventDefault();
          setError("");
          setPage(1);
          setSelected([]);
          setFilters(new URLSearchParams(Array.from(new FormData(event.currentTarget), ([key, value]) => [key, String(value).trim()])).toString());
        }}>
          <label>{t("关键词", "Keywords")}<Input name="q" maxLength={160} /></label>
          <label>{t("国家或地区", "Country or region")}<Input name="country" maxLength={80} /></label>
          <label>{t("行业", "Industry")}<Input name="industry" maxLength={100} /></label>
          <label>{t("域名", "Domain")}<Input name="domain" maxLength={253} /></label>
          <Button>{t("检索", "Search")}</Button>
        </form>
        <form className="catalog-controls mt-4" onSubmit={score}>
          <label>{t("产品关键词", "Product keywords")}<Input name="product" required maxLength={160} /></label>
          <label>{t("目标市场", "Target market")}<Input name="market" maxLength={80} /></label>
          <Button variant="outline" disabled={busy}>{selected.length
            ? t("评分所选企业", "Score selected companies") + " (" + selected.length + ")"
            : t("匹配企业库", "Find matches in catalog")}</Button>
        </form>
        {scoring && <p className="muted mt-2">{t("评分依据为关键词覆盖率。", "Scores reflect product keyword coverage.")}</p>}
      </section>
      {error && <p role="alert" className="error">{error}</p>}
      {results && <section className="panel mb-4">
        <h2>{t("本地匹配结果", "Local match results")}</h2>
        {results.length ? <ul className="activity">{results.map(row => <li key={row.id}>
          <Link className="underline" href={"/companies/" + row.id}>{row.name}</Link>
          <span>{row.score}/100 {row.matched_terms.join(", ")}</span>
        </li>)}</ul> : <p>{t("没有匹配记录。", "No matching companies.")}</p>}
      </section>}
      <section className="table-panel">
        <div className="table-toolbar">{list ? t("企业数", "Companies") + " " + list.total : t("正在读取企业…", "Loading companies…")}</div>
        {!!list?.items.length && <div className="table-scroll"><table>
          <thead><tr><th>{t("选择", "Select")}</th><th>{t("企业", "Company")}</th><th>{t("域名", "Domain")}</th>
            <th>{t("国家或地区", "Country or region")}</th><th>{t("行业", "Industry")}</th></tr></thead>
          <tbody>{list.items.map(row => <tr key={row.id}><td>
            <input type="checkbox" aria-label={row.name} checked={selected.includes(row.id)}
              disabled={selected.length >= 100 && !selected.includes(row.id)}
              onChange={event => setSelected(event.target.checked ? [...selected, row.id] : selected.filter(id => id !== row.id))} />
          </td><td><Link className="underline" href={"/companies/" + row.id}>{row.name}</Link></td>
            <td>{row.domain ?? "—"}</td><td>{row.country || "—"}</td><td>{row.industry || "—"}</td></tr>)}</tbody>
        </table></div>}
        {!!list?.total && <Pagination page={page} pages={Math.ceil(list.total / list.page_size)} move={setPage} />}
      </section>
    </>}
  </>;
}

export function CatalogProfile({ id }: { id: string }) {
  const t = useCopy();
  const profile = useProfile();
  const [record, setRecord] = useState<Entry & { identity_records: Entry[]; possible_duplicates: Entry[]; sources: Batch["source"][];
    research_jobs: {job_id: string; normalized_host: string}[] }>();
  const [error, setError] = useState(false);
  const [saved, setSaved] = useState(false);
  const [crm, setCrm] = useState("");
  const [crmError, setCrmError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    api<NonNullable<typeof record>>("/catalog/companies/" + id, { signal: controller.signal })
      .then(setRecord, () => { if (!controller.signal.aborted) setError(true); });
    return () => controller.abort();
  }, [id]);
  const labels = [t("企业名称", "Company name"), t("域名", "Domain"), t("国家或地区", "Country or region"), t("行业", "Industry"), t("企业资料", "Company information")];
  return <>
    <PageHeader title={record?.name ?? t("企业商业画像", "Company profile")}
      action={<Link className="underline" href="/companies">{t("返回企业库", "Back to database")}</Link>} />
    {error && <p className="error" role="alert">{t("无法读取企业或保存归并。", "Could not load the company or save the identity decision.")}</p>}
    {record && <>
      <section className="panel mb-4"><dl className="detail-grid">{fields.map((field, index) =>
        <div key={field}><dt>{labels[index]}</dt><dd>{record[field] || "—"}</dd></div>)}</dl></section>
      <section className="panel mb-4"><h2>{t("身份与来源", "Identity and sources")}</h2>
        <ul className="activity">{record.identity_records.map(row => <li key={row.id}>
          <Link href={"/companies/" + row.id} className="underline">{row.name} {row.domain}</Link>
          <span className="catalog-source">{row.identity_review?.evidence || row.id}</span>
        </li>)}</ul>
        {!!record.research_jobs.length && <div className="mt-3">
          <h3>{t("已有获客证据与分析", "Existing acquisition evidence and analysis")}</h3>
          <ul className="activity">{record.research_jobs.map(job => <li key={job.job_id + job.normalized_host}>
            <Link className="underline" href={"/search?job=" + job.job_id}>{job.normalized_host} · {t("查看任务并按需分析", "Open research and analyze on demand")}</Link>
          </li>)}</ul>
        </div>}
        {record.sources.map(source => <p className="catalog-source" key={source.sha256}>{source.label} · SHA-256 {source.sha256}</p>)}
      </section>
      {profile?.role === "admin" && !record.canonical_id && <form className="panel catalog-controls" onSubmit={async event => {
        event.preventDefault();
        const data = Object.fromEntries(new FormData(event.currentTarget));
        setBusy(true);
        setError(false);
        setSaved(false);
        try {
          await api("/catalog/companies/" + id + "/identity", { method: "POST", body: JSON.stringify(data) });
          setRecord(await api<NonNullable<typeof record>>("/catalog/companies/" + id));
          setSaved(true);
        } catch { setError(true); }
        finally { setBusy(false); }
      }}>
        <label>{t("主企业记录 ID", "Canonical company ID")}<Input name="canonical_id" list="possible-catalog-matches" required />
          <datalist id="possible-catalog-matches">{record.possible_duplicates.map(row =>
            <option key={row.id} value={row.id}>{row.name} {row.domain}</option>)}</datalist>
        </label>
        <label>{t("同一法人证明", "Evidence of shared legal identity")}<Input name="evidence" required minLength={12} maxLength={1000} /></label>
        <Button disabled={busy}>{t("确认跨域归并", "Confirm identity link")}</Button>
        {saved && <p role="status">{t("归并记录已保存。", "Identity link saved.")}</p>}
      </form>}
      {profile?.role === "admin" && !record.canonical_id && <form className="panel catalog-controls mt-4" onSubmit={async event => {
        event.preventDefault();
        const form = new FormData(event.currentTarget);
        setBusy(true);
        setCrmError("");
        try {
          const result = await api<{ company_id: string }>("/catalog/companies/" + id + "/crm", {
            method: "POST", body: JSON.stringify({ request_id: crypto.randomUUID(), confirmation: form.has("confirmation"),
              link_company_id: form.get("link_company_id") || null }),
          });
          setCrm(result.company_id);
        } catch (error) { setCrmError(error instanceof Error ? error.message : t("审核失败", "Review failed")); }
        finally { setBusy(false); }
      }}>
        <label>{t("已有 CRM 记录 ID（匹配时填写）", "Existing CRM record ID, if matched")}<Input name="link_company_id" /></label>
        <label className="flex items-center"><input name="confirmation" type="checkbox" required />{t("我已复核企业身份及来源。", "I reviewed the company identity and source.")}</label>
        <Button disabled={busy || !!crm}>{t("审核入库", "Approve for CRM")}</Button>
        {crmError && <p role="alert" className="error">{crmError}</p>}
        {crm && <Link href={"/crm?company=" + crm} className="underline">{t("查看 CRM 企业", "Open CRM company")}</Link>}
      </form>}
    </>}
  </>;
}

function CatalogImports() {
  const t = useCopy();
  const [file, setFile] = useState<File>();
  const [preview, setPreview] = useState<{ rows: { line: number; fields?: Partial<Entry>; error?: string }[] }>();
  const [pending, setPending] = useState("");
  const [batches, setBatches] = useState<Batch[]>([]);
  const [detail, setDetail] = useState<BatchDetail>();
  const [failedOnly, setFailedOnly] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const failure = t("无法处理导入。请检查 CSV、映射、数据授权和任务状态。", "Check the CSV, field mapping, permission and import status.");

  async function list() { setBatches(await api<Batch[]>("/catalog/imports")); }
  useEffect(() => { api<Batch[]>("/catalog/imports").then(setBatches, () => setError(failure)); }, [failure]);

  async function open(id: string, after = 0, failed = failedOnly) {
    setError("");
    try { setDetail(await api<BatchDetail>("/catalog/imports/" + id + "?failed=" + failed + "&after=" + after)); }
    catch { setError(failure); }
  }

  async function prepare(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setLoading(true);
    setError("");
    setPending("");
    setPreview(undefined);
    try {
      if (!file || file.size > 4_000_000) throw new Error();
      const mapping = Object.fromEntries(fields.map(field => [field, data.get(field)]).filter(([, column]) => column));
      const body = JSON.stringify({ request_id: crypto.randomUUID(), source_label: data.get("source_label"),
        source_type: data.get("source_type"), usage_authorized: data.has("usage_authorized"), mapping, content: new TextDecoder("utf-8", { fatal: true }).decode(await file.arrayBuffer()) });
      setPreview(await api("/catalog/imports/preview", { method: "POST", body }));
      setPending(body);
    } catch { setError(failure); }
    finally { setLoading(false); }
  }

  return <>
    <form className="panel grid gap-4 mb-4" onSubmit={prepare} onChange={() => { setPending(""); setPreview(undefined); }}>
      <h2>{t("导入 UTF-8 CSV", "Import UTF-8 CSV")}</h2>
      <p className="muted">{t("每批最多 4 MB、50,000 条。映射值须与 CSV 表头一致。", "Up to 4 MB and 50,000 rows per batch. Enter the CSV headers to map.")}</p>
      <label>{t("数据文件", "Data file")}<Input type="file" accept=".csv,text/csv" required onChange={event => setFile(event.target.files?.[0])} /></label>
      <label>{t("来源及使用依据", "Source and usage basis")}<Input name="source_label" required maxLength={200} /></label>
      <label>{t("来源类型", "Source type")}<select className="field" name="source_type">
        <option value="authorized_dataset">{t("已授权数据", "Authorized dataset")}</option>
        <option value="synthetic">{t("合成测试数据", "Synthetic test data")}</option>
      </select></label>
      <div className="catalog-controls">{fields.map((key, index) => <label key={key}>
        {[t("企业名", "Company name"), t("域名", "Domain"), t("国家", "Country"), t("行业", "Industry"), t("资料", "Notes")][index]}
        <Input name={key} placeholder={key} required={key === "name"} />
      </label>)}</div>
      <label className="flex items-center"><input name="usage_authorized" type="checkbox" required />{t("我已确认该批数据的使用权限。", "I confirm permission to use this dataset.")}</label>
      <Button disabled={loading}>{t("清洗预览", "Preview normalized rows")}</Button>
    </form>
    {error && <p role="alert" className="error mb-4">{error}</p>}
    {preview && <section className="panel mb-4">
      <ul className="activity">{preview.rows.map(row => <li key={row.line}>
        <span>{row.line} · {row.fields?.name ?? t("企业字段无效", "Invalid company fields")}</span>
        <span>{[row.fields?.domain, row.fields?.country, row.fields?.industry].filter(Boolean).join(" · ")}</span>
      </li>)}</ul>
      <Button disabled={!pending || loading} onClick={async () => {
        setLoading(true);
        setError("");
        try {
          const batch = await api<Batch>("/catalog/imports", { method: "POST", body: pending });
          setPending("");
          setPreview(undefined);
          await list();
          await open(batch.id, 0, false);
          setFailedOnly(false);
        } catch { setError(failure); }
        finally { setLoading(false); }
      }}>{t("提交异步处理", "Queue import")}</Button>
    </section>}
    <section className="panel mb-4">
      <div className="flex items-center justify-between gap-2">
        <h2>{t("导入历史", "Import history")}</h2>
        <Button variant="outline" onClick={() => { void list().catch(() => setError(failure)); if (detail) void open(detail.id); }}>{t("刷新状态", "Refresh status")}</Button>
      </div>
      <ul className="activity">{batches.map(batch => <li key={batch.id}>
        <span>{batch.source.label} · {batch.source.type === "synthetic" ? t("合成数据", "Synthetic data") : t("已授权", "Authorized")}</span>
        <Button variant="ghost" onClick={() => open(batch.id)}>{batch.status}</Button>
      </li>)}</ul>
    </section>
    {detail && <section className="panel">
      <h2>{detail.source.label}</h2>
      <p>{detail.status} · {t("有效", "Valid")} {detail.summary.valid ?? "—"} · {t("失败", "Failed")} {detail.summary.failed ?? "—"}</p>
      {detail.summary.error && <p role="alert">{detail.summary.error}</p>}
      <label className="flex items-center"><input type="checkbox" checked={failedOnly} onChange={event => {
        setFailedOnly(event.target.checked);
        void open(detail.id, 0, event.target.checked);
      }} />{t("仅显示失败行", "Failed rows only")}</label>
      <ul className="activity">{detail.rows.map(row => <li key={row.id}><span>{row.line} · {row.name || row.error}</span><span>{row.domain}</span></li>)}</ul>
      {detail.next && <Button variant="outline" onClick={() => open(detail.id, detail.next!)}>{t("下一页", "Next page")}</Button>}
      {detail.status === "review" && <div className="flex gap-2 mt-4">{(["approve", "reject"] as const).map(decision =>
        <Button key={decision} variant="outline" disabled={loading} onClick={async () => {
          setLoading(true);
          try {
            await api("/catalog/imports/" + detail.id + "/review", { method: "POST", body: JSON.stringify({ decision }) });
            await list();
            await open(detail.id);
          } catch { setError(failure); }
          finally { setLoading(false); }
        }}>{decision === "approve" ? t("批准导入", "Approve import") : t("拒绝", "Reject")}</Button>)}</div>}
    </section>}
  </>;
}
