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
  industry: string; notes: string; favorite?: boolean; canonical_id?: string; error?: string;
  identity_status: "confirmed" | "candidate" | "lead";
  identity_review?: { evidence: string; conflicts?: Record<string, { canonical: string; source: string }> } };
type Match = { id: string; name: string; matched_terms: string[]; scores: {
  priority: number; product_match: number; supply_chain_fit: number; data_confidence: number; purchase_potential: number;
}; relationship: string; recommended: boolean; summary: string; reviewed_evidence_count: number;
  website_purchase_evidence: boolean; purchase_record_ids: string[];
  evidence_layers: {company_products: string[]; application_matches: string[]};
  trade_history: { id: string; product_desc: string; date: string; hs_code: string }[] };
type Batch = { id: string; status: string; source: { label: string; type: string; sha256: string };
  summary: { valid?: number; failed?: number; error?: string } };
type SourceImportRow = { id: string; line: number; kind: "contacts" | "products" | "leads"; external_company_id: string;
  fields: Record<string, string>; error?: string };
type BatchDetail = Batch & { rows: (Entry | SourceImportRow)[]; next: number | null };
type CatalogPage = { items: Entry[]; total: number; page_size: number };
type Product = { id: string; name: string; specifications: string; applications: string; process: string;
  category: string; hs_candidates: { code: string; version: string; conditions: string; source: string }[] };
const fields = ["name", "domain", "country", "industry", "notes"] as const;

export function Catalog({ scoring = false }: { scoring?: boolean }) {
  const t = useCopy();
  const profile = useProfile();
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState("");
  const [favorites, setFavorites] = useState(false);
  const [savingId, setSavingId] = useState<string>();
  const [listRevision, setListRevision] = useState(0);
  const [list, setList] = useState<CatalogPage>();
  const [selected, setSelected] = useState<string[]>([]);
  const [results, setResults] = useState<Match[]>();
  const [recommendedOnly, setRecommendedOnly] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [view, setView] = useState<"search" | "import" | "overview" | "products" | "leads">("search");
  const [products, setProducts] = useState<Product[]>([]);
  const [productId, setProductId] = useState("");
  const failure = t("无法完成操作，请检查输入后重试。", "The request failed. Check your input and try again.");

  useEffect(() => {
    const controller = new AbortController();
    api<{ items: Product[] }>("/catalog/products", { signal: controller.signal })
      .then(result => setProducts(result.items), () => { if (!controller.signal.aborted) setError(failure); });
    return () => controller.abort();
  }, [failure]);

  useEffect(() => {
    if (view !== "search") return;
    const controller = new AbortController();
    api<CatalogPage>("/catalog/companies?page=" + page + "&favorites=" + favorites + "&" + filters, { signal: controller.signal })
      .then(setList, () => { if (!controller.signal.aborted) setError(failure); });
    return () => controller.abort();
  }, [page, filters, view, failure, favorites, listRevision]);

  async function toggleFavorite(row: Entry) {
    setSavingId(row.id);
    setError("");
    try {
      await api("/catalog/companies/" + row.id + "/favorite?saved=" + !row.favorite, { method: "PUT" });
      if (favorites && list?.items.length === 1 && page > 1) setPage(page - 1);
      setListRevision(current => current + 1);
    } catch { setError(failure); }
    finally { setSavingId(undefined); }
  }

  async function score(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setResults(undefined);
    setRecommendedOnly(false);
    const form = new FormData(event.currentTarget);
    try {
      setResults(await api<Match[]>("/catalog/match", { method: "POST", body: JSON.stringify({
        product: products.find(item => item.id === productId)?.name || form.get("product"),
        product_id: productId || null, country: form.get("market"), ids: selected, language: t("zh", "en"), include_applications: true,
      }) }));
    } catch { setError(failure); }
    finally { setBusy(false); }
  }

  const displayed = results?.filter(row => !recommendedOnly || row.recommended);
  const relationships: Record<string, string> = {
    customer: t("潜在采购商", "Potential buyer"), channel_customer: t("中间商", "Intermediary"),
    supplier: t("供应商", "Supplier"), competitor: t("竞争对手", "Competitor"),
    unrelated: t("无关企业", "Unrelated"), unknown: t("待确认", "Unresolved"),
  };

  return <>
    <PageHeader title={scoring ? t("数据库获客与评分", "Database acquisition and scoring") : t("全球企业库", "Company database")}
      summary={t("检索本组织已审核的企业来源，按产品关键词筛选目标企业。", "Search your organization’s reviewed records and shortlist companies by product.")} />
    {!scoring && <div className="flex flex-wrap gap-2 mb-4">
      <Button variant={view === "search" ? "default" : "outline"} onClick={() => setView("search")}>{t("企业检索", "Search catalog")}</Button>
      <Button variant={view === "overview" ? "default" : "outline"} onClick={() => setView("overview")}>{t("数据总览", "Data overview")}</Button>
      {profile?.role === "admin" && <Button variant={view === "leads" ? "default" : "outline"} onClick={() => setView("leads")}>{t("线索与联系人", "Leads and contacts")}</Button>}
      <Button variant={view === "products" ? "default" : "outline"} onClick={() => setView("products")}>{t("产品资料", "Product profiles")}</Button>
      {profile?.role === "admin" && <Button variant={view === "import" ? "default" : "outline"} onClick={() => setView("import")}>{t("导入与审核", "Import and review")}</Button>}
      <Link className="self-center underline" href="/crm">{t("正式 CRM", "CRM records")}</Link>
    </div>}
    {view === "leads" ? <QualityRecords /> : view === "import" ? <CatalogImports /> : view === "overview" ? <CatalogOverview /> : view === "products"
      ? <ProductProfiles items={products} onSave={item => setProducts(current => [...current.filter(row => row.id !== item.id), item])} /> : <>
      <section className="panel mb-4">
        <form className="catalog-controls" onSubmit={event => {
          event.preventDefault();
          setError("");
          setPage(1);
          setSelected([]);
          setFilters(new URLSearchParams(Array.from(new FormData(event.currentTarget), ([key, value]) => [key, String(value).trim()]).filter(([, value]) => value)).toString());
        }}>
          <label>{t("关键词", "Keywords")}<Input name="q" maxLength={160} /></label>
          <label>{t("国家或地区", "Country or region")}<Input name="country" maxLength={80} /></label>
          <label>{t("行业", "Industry")}<Input name="industry" maxLength={100} /></label>
          <label>{t("企业身份", "Identity quality")}<select name="identity_status" className="filter-select">
            <option value="">{t("企业与候选", "Companies and candidates")}</option>
            <option value="confirmed">{t("身份可靠企业", "Reliable identity")}</option>
            <option value="candidate">{t("待验证企业", "Candidate identity")}</option>
            <option value="lead">{t("无企业身份线索", "Leads without company identity")}</option>
          </select></label>
          <label>{t("域名", "Domain")}<Input name="domain" maxLength={253} /></label>
          <Button>{t("检索", "Search")}</Button>
        </form>
        <form className="catalog-controls mt-4" onSubmit={score}>
          <label>{t("产品资料", "Product profile")}<select className="field" value={productId} onChange={event => setProductId(event.target.value)}>
            <option value="">{t("手动输入", "Enter product")}</option>
            {products.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select></label>
          {!productId && <label>{t("产品名称", "Product name")}<Input name="product" required maxLength={160} /></label>}
          <label>{t("目标市场", "Target market")}<Input name="market" maxLength={80} /></label>
          <Button variant="outline" disabled={busy}>{busy ? t("正在评分…", "Scoring…") : selected.length
            ? t("评分所选企业", "Score selected companies") + " (" + selected.length + ")"
            : t("匹配企业库", "Find matches in catalog")}</Button>
        </form>
      </section>
      {error && <p role="alert" className="error">{error}</p>}
      {results && <section className="panel mb-4" aria-label={t("本地匹配结果", "Local match results")}>
        <h2>{t("本地匹配结果", "Local match results")}</h2>
        <p role="status">{t("有采购证据的推荐", "Recommendations with purchase evidence")} {results.filter(row => row.recommended).length} / {results.length}</p>
        {!!results.length && <label className="block py-2"><input className="mr-2" type="checkbox" checked={recommendedOnly}
          onChange={event => setRecommendedOnly(event.target.checked)} />{t("只显示有采购证据的推荐", "Show only recommendations with purchase evidence")}</label>}
        {displayed?.length ? <ul className="activity">{displayed.map(row => <li key={row.id}>
          <Link className="underline" href={"/companies/" + row.id}>{row.name}</Link>
          <strong>{relationships[row.relationship] ?? relationships.unknown}</strong>
          <span>{t("优先级", "Priority")} {row.scores.priority}/100 · {t("产品", "Product")} {row.scores.product_match}
            {" · "}{t("供应链", "Supply chain")} {row.scores.supply_chain_fit}
            {" · "}{t("可信度", "Confidence")} {row.scores.data_confidence}</span>
          <span>{t("采购潜力", "Purchase potential")} {row.scores.purchase_potential}/100
            {" · "}{t("相关进口记录", "Relevant import records")} {row.purchase_record_ids.length}
            {" · "}{t("已关联研究证据", "Linked research evidence")} {row.reviewed_evidence_count}</span>
          {row.website_purchase_evidence && <small>{t("含已核验的官网采购声明", "Verified website procurement statement")}</small>}
          <details><summary>{t("查看评分依据", "View scoring rationale")}</summary><p>{row.summary}</p>
            <p>{t("企业产品记录", "Company product records")} · {row.evidence_layers.company_products.join(" · ") || "—"}</p>
            <p>{t("下游应用匹配（推断）", "Application match (inference)")} · {row.evidence_layers.application_matches.join(" · ") || "—"}</p>
            <p>{t("评分与关联产品本身不构成采购事实。", "Scores and related products alone do not establish procurement facts.")}</p>
          </details>
          {!!row.trade_history.length && <small>{t("关联贸易记录", "Linked trade records")} {row.trade_history.length}
            {" · "}{row.trade_history[0].date} {row.trade_history[0].product_desc}</small>}
        </li>)}</ul> : <p>{recommendedOnly ? t("暂无符合采购证据要求的推荐。", "No matches meet the purchase evidence requirement.")
          : t("企业库暂无匹配。可调整产品、市场或在获客工作台补查。", "No catalog matches. Change the product or market, or continue in the acquisition workspace.")}</p>}
      </section>}
      <section className="table-panel">
        {profile?.role === "admin" && <ListAnalysis ids={selected} />}
        <div className="table-toolbar">
          <span role="status">{list ? t("企业数", "Companies") + " " + list.total : t("正在读取企业…", "Loading companies…")}</span>
          <label className="ml-4"><input className="mr-2" type="checkbox" checked={favorites}
            onChange={event => { setList(undefined); setFavorites(event.target.checked); setPage(1); setSelected([]); }} />
            {t("只看我的收藏", "My favorites only")}</label>
        </div>
        {!!list?.items.length && <div className="table-scroll"><table>
          <thead><tr><th>{t("选择", "Select")}</th><th>{t("企业", "Company")}</th><th>{t("域名", "Domain")}</th>
            <th>{t("国家或地区", "Country or region")}</th><th>{t("行业", "Industry")}</th><th>{t("收藏", "Favorite")}</th></tr></thead>
          <tbody>{list.items.map(row => <tr key={row.id}><td>
            <input type="checkbox" aria-label={row.name} checked={selected.includes(row.id)}
              disabled={row.identity_status === "lead" || selected.length >= 100 && !selected.includes(row.id)}
              onChange={event => setSelected(event.target.checked ? [...selected, row.id] : selected.filter(id => id !== row.id))} />
          </td><td><Link className="underline" href={"/companies/" + row.id}>{row.name}</Link>
            <small className="block">{row.identity_status === "confirmed" ? t("身份可靠 · 采购待证", "Reliable identity · procurement unproven")
              : row.identity_status === "lead" ? t("无企业身份", "No company identity") : t("身份待验证", "Identity pending")}</small></td>
            <td>{row.domain ?? "—"}</td><td>{row.country || "—"}</td><td>{row.industry || "—"}</td>
            <td><Button variant="outline" disabled={savingId !== undefined || row.identity_status === "lead"} aria-pressed={!!row.favorite}
              onClick={() => void toggleFavorite(row)}>{row.favorite ? t("已收藏", "Favorited") : t("收藏", "Favorite")}</Button></td>
          </tr>)}</tbody>
        </table></div>}
        {list?.total === 0 && <p className="p-4">{favorites ? t("当前没有符合条件的收藏。", "No favorites match these filters.")
          : t("当前没有符合条件的企业。", "No companies match these filters.")}</p>}
        {!!list?.total && <Pagination page={page} pages={Math.ceil(list.total / list.page_size)} move={setPage} />}
      </section>
    </>}
  </>;
}

function ListAnalysis({ ids }: { ids: string[] }) {
  const t = useCopy();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [items, setItems] = useState<{id: string; status: string; reason?: string; cached?: boolean}[]>([]);
  const reasons: Record<string, string> = {
    dataset_ai_permission_required: t("缺少有效的数据 AI 使用许可", "Current dataset AI permission required"),
    reviewed_company_evidence_required: t("缺少已审核企业证据，请先补充并关联", "Link reviewed company evidence first"),
  };
  return <section className="p-4 space-y-2" aria-label={t("企业名单分析", "Company list analysis")}>
    <p>{t("由所选企业的已审核证据进行 AI 分析，每批最多 20 家。", "Analyze reviewed evidence for up to 20 selected companies.")}</p>
    <Button variant="outline" disabled={busy || !ids.length || ids.length > 20} onClick={async () => {
      setBusy(true); setMessage(""); setItems([]);
      try {
        const result = await api<{items: typeof items}>("/catalog/analyze-list", {
          method: "POST", body: JSON.stringify({ ids, model: "auto" }),
        });
        setItems(result.items);
      } catch { setMessage(t("分析失败，请检查权限与证据。", "Analysis failed. Check permissions and evidence.")); }
      finally { setBusy(false); }
    }}>{busy ? t("分析中…", "Analyzing…") : t("分析所选企业", "Analyze selected companies")} ({ids.length}/20)</Button>
    {message && <p role="alert">{message}</p>}
    {!!items.length && <ul className="activity">{items.map(item => <li key={item.id}>
      <Link className="underline" href={"/companies/" + item.id}>{t("企业画像", "Company profile")}</Link>
      {item.status === "completed" ? t("分析完成", "Analysis complete") : reasons[item.reason ?? ""] ?? item.reason}
      {item.cached && <span>{t("缓存命中", "Cache hit")}</span>}
    </li>)}</ul>}
  </section>;
}

function QualityRecords() {
  const t = useCopy();
  const [kind, setKind] = useState("leads");
  const [page, setPage] = useState<{items: {id: string; namespace: string; line: number; company_id: string | null; details: Record<string, string>}[]; next: string | null}>();
  const [after, setAfter] = useState("");
  const [error, setError] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    setPage(undefined); setError(false);
    api<NonNullable<typeof page>>("/catalog/quality-records?kind=" + kind + (after ? "&after=" + after : ""), {signal: controller.signal})
      .then(setPage, () => { if (!controller.signal.aborted) setError(true); });
    return () => controller.abort();
  }, [kind, after]);
  return <section className="panel space-y-3">
    <label>{t("记录类型", "Record type")}<select className="field" value={kind} onChange={event => {setKind(event.target.value); setAfter("");}}>
      <option value="leads">{t("无企业身份线索", "Leads without company identity")}</option>
      <option value="contacts">{t("联系人记录", "Contact records")}</option>
    </select></label>
    <p>{t("此处记录不计入有效企业或已核验采购商。", "These records do not count as valid companies or verified buyers.")}</p>
    {error && <p role="alert">{t("无法读取记录。", "Could not load records.")}</p>}
    {page && <ul className="activity">{page.items.map(row => <li key={row.id}>
      <span>{row.details.name || row.id}</span><span>{row.namespace} · {t("来源行", "Source row")} {row.line}</span>
      <span>{row.company_id || t("未关联企业", "No company identity")}</span>
    </li>)}</ul>}
    {page?.items.length === 0 && <p>{t("暂无已授权并审核的记录。", "No authorized and reviewed records.")}</p>}
    {page?.next && <Button variant="outline" onClick={() => setAfter(page.next!)}>{t("下一页", "Next page")}</Button>}
  </section>;
}

export function ProductCenter() {
  const t = useCopy();
  const [items, setItems] = useState<Product[]>([]);
  const [next, setNext] = useState<string | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    api<{ items: Product[]; next: string | null }>("/catalog/products", { signal: controller.signal })
      .then(result => { setItems(result.items); setNext(result.next); }, () => {
        if (!controller.signal.aborted) setError(true);
      });
    return () => controller.abort();
  }, []);
  return <>
    <PageHeader title={t("产品资料", "Product profiles")}
      action={<Link className="underline" href="/scoring">{t("匹配采购商", "Find buyers")}</Link>} />
    <ProductProfiles items={items} onSave={item => setItems(current => [...current.filter(row => row.id !== item.id), item])} />
    {next && <Button className="mt-3" variant="outline" onClick={async () => {
      setError(false);
      try {
        const page = await api<{ items: Product[]; next: string | null }>("/catalog/products?after=" + next);
        setItems(current => [...current, ...page.items.filter(item => !current.some(row => row.id === item.id))]);
        setNext(page.next);
      } catch { setError(true); }
    }}>{t("显示更多产品", "Show more products")}</Button>}
    {error && <p role="alert">{t("无法读取产品资料。", "Could not load product profiles.")}</p>}
  </>;
}

function ProductProfiles({ items, onSave }: { items: Product[]; onSave: (row: Product) => void }) {
  const t = useCopy();
  const [editing, setEditing] = useState<Product>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [formVersion, setFormVersion] = useState(0);
  const [candidates, setCandidates] = useState<Product["hs_candidates"]>([]);
  function edit(item?: Product) {
    setEditing(item);
    setCandidates(item?.hs_candidates ?? []);
    setFormVersion(current => current + 1);
  }
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true); setError("");
    try {
      const body = Object.fromEntries(new FormData(event.currentTarget));
      const saved = await api<Product>("/catalog/products" + (editing ? "/" + editing.id : ""), {
        method: editing ? "PUT" : "POST", body: JSON.stringify({ ...body, hs_candidates: candidates }),
      });
      onSave(saved); edit();
    } catch { setError(t("无法保存产品资料。", "Could not save the product profile.")); }
    finally { setBusy(false); }
  }
  const labels = {
    name: t("名称", "Name"), category: t("分类", "Category"), specifications: t("技术参数", "Specifications"),
    applications: t("应用场景", "Applications"), process: t("制造工艺", "Manufacturing process"),
  };
  return <section className="panel">
    <h2>{t("我的产品资料", "My product profiles")}</h2>
    <ul className="activity my-3">{items.map(item => <li key={item.id}>
      <span>{item.name}</span><Button variant="outline" onClick={() => edit(item)}>{t("编辑", "Edit")}</Button>
    </li>)}</ul>
    {editing && <Button className="my-2" variant="outline" onClick={() => edit()}>{t("新增产品", "New product")}</Button>}
    <form key={formVersion} className="grid gap-3" onSubmit={save}>
      {(["name", "category"] as const).map(field => <label key={field}>{labels[field]}
        <Input name={field} required={field === "name"} maxLength={160} defaultValue={editing?.[field]} />
      </label>)}
      {(["specifications", "applications", "process"] as const).map((field, index) => <label key={field}>{labels[field]}
        <textarea className="field" name={field} maxLength={[2000, 1000, 600][index]} defaultValue={editing?.[field]} />
      </label>)}
      <h3>{t("HS 编码候选", "HS code candidates")}</h3>
      {candidates.map((candidate, index) => <div key={index} className="catalog-controls">
        {(["code", "version", "conditions", "source"] as const).map((field, column) => <label key={field}>
          {[t("编码", "Code"), t("版本", "Version"), t("适用条件", "Conditions"), t("来源", "Source")][column]}
          <Input required value={candidate[field]} maxLength={[10, 24, 500, 500][column]}
            onChange={event => setCandidates(list => list.map((row, i) => i === index
              ? { ...row, [field]: event.target.value } : row))} />
        </label>)}
        <Button type="button" variant="outline" onClick={() => setCandidates(list => list.filter((_, i) => i !== index))}>
          {t("移除", "Remove")}
        </Button>
      </div>)}
      <div className="flex flex-wrap gap-2">
        <Button type="button" variant="outline" disabled={candidates.length === 20} onClick={() => setCandidates(list =>
          [...list, { code: "", version: "", conditions: "", source: "" }])}>{t("添加 HS 候选", "Add HS candidate")}</Button>
        <Button disabled={busy}>{t("保存产品", "Save product")}</Button>
      </div>
      {error && <p role="alert">{error}</p>}
    </form>
  </section>;
}

type Overview = {
  identity_tiers: Record<string, number>; valid_enterprises: number;
  company_count: number; company_rows: number; complete_companies: number; merged_duplicate_rows: number;
  trades: Record<string, number>;
  distributions: Record<"country" | "industry", { value: string; count: number }[]>;
  imports: Record<"catalog" | "trade", { scope: string; status: string; count: number }[]>;
  sources: Record<"catalog" | "trade", { scope: string; label: string; batches: number }[]>;
  pending_review_rows: number;
};

function CatalogOverview() {
  const t = useCopy();
  const [data, setData] = useState<Overview>();
  const [error, setError] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    api<Overview>("/catalog/overview", { signal: controller.signal })
      .then(setData, () => { if (!controller.signal.aborted) setError(true); });
    return () => controller.abort();
  }, []);
  if (error) return <p role="alert">{t("无法读取数据总览。", "Could not load the data overview.")}</p>;
  if (!data) return <p>{t("正在读取数据总览…", "Loading data overview…")}</p>;
  const rate = (value: number, total: number) => total ? (100 * value / total).toFixed(1) + "%" : "—";
  return <>
    <section className="panel mb-4"><dl className="detail-grid">
      <div><dt>{t("身份可靠企业", "Reliable company identity")}</dt><dd>{data.valid_enterprises}</dd></div>
      <div><dt>{t("身份待验证", "Identity pending")}</dt><dd>{data.identity_tiers.candidate ?? 0}</dd></div>
      <div><dt>{t("无企业身份行", "Rows without company identity")}</dt><dd>{data.identity_tiers.lead ?? 0}</dd></div>
      <div><dt>{t("已审核企业", "Reviewed companies")}</dt><dd>{data.company_count.toLocaleString()}</dd></div>
      <div><dt>{t("授权贸易记录", "Authorized trade records")}</dt><dd>{(data.trades.authorized_dataset ?? 0).toLocaleString()}</dd></div>
      <div><dt>{t("合成贸易记录", "Synthetic trade records")}</dt><dd>{(data.trades.synthetic ?? 0).toLocaleString()}</dd></div>
      <div><dt>{t("域名、国家及行业完整率", "Domain, country and industry completeness")}</dt>
        <dd>{rate(data.complete_companies, data.company_count)}</dd></div>
      <div><dt>{t("已归并记录占比", "Share of company rows merged")}</dt>
        <dd>{rate(data.merged_duplicate_rows, data.company_rows)}</dd></div>
      <div><dt>{t("待审核有效记录", "Valid rows pending review")}</dt><dd>{data.pending_review_rows.toLocaleString()}</dd></div>
    </dl></section>
    {(["country", "industry"] as const).map(field => <section key={field} className="panel mb-4">
      <h2>{field === "country" ? t("国家或地区", "Countries or regions") : t("行业", "Industries")}</h2>
      <ul className="activity">{data.distributions[field].map(row => <li key={row.value}>
        <span>{row.value || t("未填写", "Missing")}</span><span>{row.count.toLocaleString()}</span>
      </li>)}</ul>
    </section>)}
    <section className="panel mb-4"><h2>{t("导入批次", "Import batches")}</h2>
      <ul className="activity">{(["catalog", "trade"] as const).flatMap(kind => data.imports[kind].map(row =>
        <li key={[kind, row.scope, row.status].join("/")}>
          <span>{kind === "catalog" ? t("企业", "Companies") : t("贸易", "Trade")} · {row.scope} · {row.status}</span>
          <span>{row.count.toLocaleString()}</span>
        </li>))}</ul>
    </section>
    <section className="panel"><h2>{t("数据来源", "Data sources")}</h2>
      <ul className="activity">{(["catalog", "trade"] as const).flatMap(kind => data.sources[kind].map(row =>
        <li key={[kind, row.scope, row.label].join("/")}>
          <span className="break-all">{row.label}</span>
          <span>{row.scope === "synthetic" ? t("合成", "Synthetic") : t("授权", "Authorized")} · {row.batches}</span>
        </li>))}</ul>
    </section>
  </>;
}

export function CatalogProfile({ id }: { id: string }) {
  const t = useCopy();
  const profile = useProfile();
  const [record, setRecord] = useState<Entry & { identity_records: Entry[]; possible_duplicates: Entry[]; sources: Batch["source"][];
    research_jobs: {job_id: string; normalized_host: string}[];
    reviewed_research: {job_id: string; candidate_id: string; normalized_host: string}[];
    related_records: { id: string; kind: string; line: number; source: Batch["source"]; fields: Record<string, string> }[] }>();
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
      {profile?.role === "admin" && record.domain && record.identity_status !== "lead" && <form className="panel catalog-controls mb-4" onSubmit={async event => {
        event.preventDefault(); setBusy(true); setError(false);
        const data = new FormData(event.currentTarget);
        try {
          const result = await api<{job_id: string}>("/catalog/companies/" + id + "/research-seed", {
            method: "POST", body: JSON.stringify({request_id: crypto.randomUUID(), product: data.get("product")}),
          });
          window.location.assign("/search?job=" + result.job_id);
        } catch { setError(true); }
        finally { setBusy(false); }
      }}>
        <label>{t("待核实采购产品", "Product to verify")}<Input name="product" minLength={2} maxLength={120} required /></label>
        <Button disabled={busy}>{t("由此企业补充证据", "Research this company")}</Button>
        <p>{t("创建企业调查记录；官网采集仍须来源许可及证据审核。", "Create a company research record; website collection requires permission and evidence review.")}</p>
      </form>}
      <section className="panel mb-4"><dl className="detail-grid">{fields.map((field, index) =>
        <div key={field}><dt>{labels[index]}</dt><dd>{record[field] || "—"}</dd></div>)}</dl></section>
      {!!record.related_records?.length && <section className="panel mb-4">
        <h2>{t("已审核联系人与产品", "Reviewed contacts and products")}</h2>
        <ul className="activity">{record.related_records.map(row => <li key={row.id}>
          <span>{row.kind === "contacts"
            ? [row.fields.name, row.fields.title, row.fields.email, row.fields.phone].filter(Boolean).join(" · ")
            : row.fields.product_name}</span>
          <small>{row.source.label} · {t("分片行号", "Shard row")} {row.line}</small>
        </li>)}</ul>
      </section>}
      <section className="panel mb-4"><h2>{t("身份与来源", "Identity and sources")}</h2>
        <ul className="activity">{record.identity_records.map(row => <li key={row.id}>
          <Link href={"/companies/" + row.id} className="underline">{row.name} {row.domain}</Link>
          <span className="catalog-source">{row.identity_review?.evidence || row.id}</span>
          {row.identity_review?.conflicts && !!Object.keys(row.identity_review.conflicts).length && <details>
            <summary>{t("归并时的字段差异", "Field differences at merge")}</summary>
            <dl className="detail-grid">{Object.entries(row.identity_review.conflicts).map(([field, values]) =>
              <div key={field}><dt>{labels[fields.indexOf(field as typeof fields[number])] ?? field}</dt>
                <dd>{t("主记录", "Canonical")} {values.canonical}</dd><dd>{t("源记录", "Source")} {values.source}</dd>
              </div>)}</dl>
          </details>}
        </li>)}</ul>
        {!!record.reviewed_research?.length && <ul className="activity my-3">
          {record.reviewed_research.map(candidate => <li key={candidate.candidate_id}>
            <Link className="underline" href={"/search?job=" + candidate.job_id}>{candidate.normalized_host}</Link>
            <span>{t("已审核关联", "Reviewed identity link")}</span>
          </li>)}
        </ul>}
        {profile?.role === "admin" && !record.canonical_id && <details className="my-3">
          <summary>{t("关联已确认的调查候选", "Link a confirmed research candidate")}</summary>
          <form className="catalog-controls mt-3" onSubmit={async event => {
            event.preventDefault();
            setBusy(true); setError(false);
            const body = Object.fromEntries(new FormData(event.currentTarget));
            try {
              await api("/catalog/companies/" + id + "/research", { method: "POST", body: JSON.stringify(body) });
              setRecord(await api<NonNullable<typeof record>>("/catalog/companies/" + id));
            } catch { setError(true); }
            finally { setBusy(false); }
          }}>
            <label>{t("候选 ID", "Candidate ID")}<Input name="candidate_id" maxLength={36} required /></label>
            <label>{t("有效企业名称证据 ID", "Current company name evidence ID")}<Input name="evidence_id" maxLength={36} required /></label>
            <label>{t("同一企业的核对依据", "Evidence for shared company identity")}<Input name="rationale" minLength={12} maxLength={1000} required /></label>
            <Button disabled={busy}>{t("保存关联", "Save link")}</Button>
          </form>
        </details>}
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
      {profile?.role === "admin" && !record.canonical_id && <CatalogOutreachPanel id={id} />}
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

type CatalogDraft = {
  id: string; status: string; draft: {subject: string; body_text: string};
  result: {company_id: string; draft_id: string} | null;
};

function CatalogOutreachPanel({ id }: { id: string }) {
  const t = useCopy();
  const route = "/catalog/companies/" + id + "/outreach";
  const [open, setOpen] = useState(false);
  const [products, setProducts] = useState<Product[]>([]);
  const [templates, setTemplates] = useState<{ id: string; name: string }[]>([]);
  const [drafts, setDrafts] = useState<CatalogDraft[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    const options = { signal: controller.signal };
    Promise.all([api<{ items: Product[] }>("/catalog/products", options),
      api<{ items: { id: string; name: string }[] }>("/email-templates?page_size=50", options),
      api<CatalogDraft[]>(route, options)]).then(([items, choices, messages]) => {
      setProducts(items.items); setTemplates(choices.items); setDrafts(messages);
    }).catch(err => { if (!controller.signal.aborted) setError(err.message); });
    return () => controller.abort();
  }, [open, route]);
  async function write(path: string, payload: Record<string, unknown>) {
    setBusy(true); setError("");
    try {
      const saved = await api<CatalogDraft>(path, { method: "POST", body: JSON.stringify(payload) });
      setDrafts(current => [saved, ...current.filter(row => row.id !== saved.id)]);
    } catch (err) { setError((err as Error).message); }
    finally { setBusy(false); }
  }
  return <details className="panel mt-4" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>{t("开发信草稿与入库审核", "Outreach draft and CRM review")}</summary>
    {open && <div className="mt-3">
      <form className="catalog-controls" onSubmit={event => {
        event.preventDefault();
        void write(route, Object.fromEntries(new FormData(event.currentTarget)));
      }}>
        <label>{t("产品", "Product")}<select className="field" name="product_id" required>
          <option value="">{t("选择产品", "Choose a product")}</option>
          {products.map(row => <option key={row.id} value={row.id}>{row.name}</option>)}
        </select></label>
        <label>{t("开发信模板", "Outreach template")}<select className="field" name="template_id" required>
          <option value="">{t("选择模板", "Choose a template")}</option>
          {templates.map(row => <option key={row.id} value={row.id}>{row.name}</option>)}
        </select></label>
        <label>{t("发件人姓名", "Sender name")}<Input name="sender_name" maxLength={160} required /></label>
        <label>{t("发件企业", "Sender company")}<Input name="sender_company" maxLength={160} required /></label>
        <Button disabled={busy || !products.length || !templates.length}>{t("生成待审核草稿", "Generate draft for review")}</Button>
      </form>
      {error && <p className="error" role="alert">{error}</p>}
      {drafts.map(row => <article key={row.id} className="mt-4 border-t pt-3">
        <h3>{row.draft.subject}</h3><p className="whitespace-pre-wrap">{row.draft.body_text}</p>
        {row.status === "review" && <form className="catalog-controls mt-3" onSubmit={event => {
          event.preventDefault();
          const form = new FormData(event.currentTarget);
          void write(route + "/" + row.id + "/review", { decision: "approve", link_company_id: form.get("link_company_id") || null });
        }}>
          <label>{t("已有 CRM 记录 ID（匹配时填写）", "Existing CRM record ID, if matched")}<Input name="link_company_id" maxLength={36} /></label>
          <label><input type="checkbox" required /> {t("我已复核草稿、企业身份及来源。", "I reviewed the draft, identity and sources.")}</label>
          <Button disabled={busy}>{t("批准并写入 CRM", "Approve and save to CRM")}</Button>
          <Button type="button" disabled={busy} variant="outline" onClick={() => void write(route + "/" + row.id + "/review",
            { decision: "reject" })}>{t("拒绝草稿", "Reject draft")}</Button>
        </form>}
        {row.result && <Link className="underline" href={"/crm?company=" + row.result.company_id}>{t("查看 CRM 企业", "Open CRM company")}</Link>}
        {row.status === "rejected" && <p>{t("已拒绝", "Rejected")}</p>}
      </article>)}
    </div>}
  </details>;
}

function CatalogImports() {
  const t = useCopy();
  const [kind, setKind] = useState("companies");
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
        source_type: data.get("source_type"), usage_authorized: data.has("usage_authorized"), mapping: kind === "companies" ? mapping : {},
        kind, source_namespace: data.get("source_namespace") || null,
        permission: data.get("permission_reference") ? {reference: data.get("permission_reference"), source_locator: data.get("source_locator"),
          expires_at: new Date(String(data.get("expires_at"))).toISOString(), ai_allowed: data.has("ai_allowed")} : null,
        content: new TextDecoder("utf-8", { fatal: true }).decode(await file.arrayBuffer()) });
      setPreview(await api("/catalog/imports/preview", { method: "POST", body }));
      setPending(body);
    } catch { setError(failure); }
    finally { setLoading(false); }
  }

  return <>
    <form className="panel grid gap-4 mb-4" onSubmit={prepare} onChange={() => { setPending(""); setPreview(undefined); }}>
      <h2>{t("导入 UTF-8 CSV", "Import UTF-8 CSV")}</h2>
      <label>{t("分片类型", "Shard type")}<select className="field" value={kind} onChange={event => setKind(event.target.value)}>
        <option value="companies">{t("企业及候选", "Companies and candidates")}</option>
        <option value="products">{t("企业产品", "Company products")}</option>
        <option value="contacts">{t("联系人", "Contacts")}</option>
        <option value="leads">{t("无企业身份线索", "Leads")}</option>
      </select></label>
      <label>{t("来源命名空间", "Source namespace")}<Input name="source_namespace" required={kind !== "companies"} maxLength={80} /></label>
      <label>{t("许可引用或审核单", "Permission reference")}<Input name="permission_reference" minLength={12} maxLength={1000} /></label>
      <label>{t("原始来源定位", "Original source locator")}<Input name="source_locator" maxLength={1000} /></label>
      <label>{t("许可截止时间", "Permission expiry")}<Input name="expires_at" type="datetime-local" /></label>
      <label><input name="ai_allowed" type="checkbox" />{t("许可明确包含 AI 使用", "Permission explicitly allows AI use")}</label>
      <p className="muted">{t("每批最多 4 MB、50,000 条。映射值须与 CSV 表头一致。", "Up to 4 MB and 50,000 rows per batch. Enter the CSV headers to map.")}</p>
      <label>{t("数据文件", "Data file")}<Input type="file" accept=".csv,text/csv" required onChange={event => setFile(event.target.files?.[0])} /></label>
      <label>{t("来源及使用依据", "Source and usage basis")}<Input name="source_label" required maxLength={200} /></label>
      <label>{t("来源类型", "Source type")}<select className="field" name="source_type">
        <option value="authorized_dataset">{t("已授权数据", "Authorized dataset")}</option>
        <option value="synthetic">{t("合成测试数据", "Synthetic test data")}</option>
      </select></label>
      <div className="catalog-controls">{fields.map((key, index) => <label key={key}>
        {[t("企业名", "Company name"), t("域名", "Domain"), t("国家", "Country"), t("行业", "Industry"), t("资料", "Notes")][index]}
        <Input name={key} placeholder={key} disabled={kind !== "companies"} required={kind === "companies" && key === "name"} />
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
      <ul className="activity">{detail.rows.map(row => {
        if ("kind" in row) {
          const value = row.kind === "contacts"
            ? [row.fields.name, row.fields.title, row.fields.email, row.fields.phone].filter(Boolean).join(" · ")
            : row.fields.product_name;
          return <li key={row.id}><span>{row.line} · {row.error ? t("附属资料字段无效", "Invalid related record") : value}</span>
            <span>{row.external_company_id}</span></li>;
        }
        return <li key={row.id}><span>{row.line} · {row.name || row.error}</span><span>{row.domain}</span></li>;
      })}</ul>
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
