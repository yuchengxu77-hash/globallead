"use client";

import { FormEvent, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useCopy } from "@/lib/preferences";
import { Button } from "@/components/ui/button";
import { Notice, PageHeader } from "@/components/page-ui";

type Trade = { id: string; product: string; hs_code: string; hs_version: string; origin: string; destination: string;
  importer: string; exporter: string; importer_key: string; exporter_key: string; trade_date: string; direction: string;
  quantity: string | null; quantity_unit: string | null; amount: string | null; currency: string | null };
type RecordPage = { items: Trade[]; has_more: boolean };
type Relationship = { nodes: { id: string; label: string; version?: string }[];
  edges: { exporter: string; importer: string; product: string; records: number }[]; records: number };
type Trend = { month: string; records: number; quantity: Record<string, number>; amount: Record<string, number>;
  change: { records: number; quantity: Record<string, number>; amount: Record<string, number> } | null };
type Alert = { id: string; trade: Trade; read_at: string | null };
type Subscription = { id: string; scope: string; filters: Record<string, string> };
type Evidence = { batch_id: string; line: number; locator: string; source: { label: string; sha256: string } };
type Score = { scores: Record<string, number>; explanation: { reasons: string[]; unknowns: string[] }; version: string; ai: { status: string; summary?: string } | null };
type Official = { source_url: string; retrieved_at: string; truncated: boolean;
  items: { period: string; hs_code: string; hs_version: string; reporter: string; partner: string; amount: number | null;
    currency: string; quantity: number | null; quantity_unit: string }[] };

const format = (values: Record<string, number>) => Object.entries(values).map(([unit, value]) => `${value} ${unit}`).join(" · ") || "—";
const post = (body: unknown): RequestInit => ({ method: "POST", body: JSON.stringify(body) });

export function TradeCenter({ graph = false, admin = false }: { graph?: boolean; admin?: boolean }) {
  const t = useCopy();
  const [filters, setFilters] = useState(() => new URLSearchParams({ scope: "authorized_dataset" }));
  const [page, setPage] = useState(1);
  const [tab, setTab] = useState("records");
  const [result, setResult] = useState<RecordPage>();
  const [relations, setRelations] = useState<Relationship>();
  const [trends, setTrends] = useState<Trend[]>();
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [subscriptions, setSubscriptions] = useState<Subscription[]>([]);
  const [source, setSource] = useState<{ id: string; items: Evidence[] }>();
  const [assessment, setAssessment] = useState<Score>();
  const [selected, setSelected] = useState<Trade>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(true);
  const [message, setMessage] = useState("");
  const [refresh, setRefresh] = useState(0);
  const current = graph ? "relationships" : tab;
  const scope = filters.get("scope") ?? "authorized_dataset";

  useEffect(() => {
    const controller = new AbortController();
    const options = { signal: controller.signal };
    setBusy(true);
    setError("");
    const path = "/trade/" + current + "?" + filters;
    const request = current === "relationships" ? api<Relationship>(path, options).then(setRelations)
      : current === "trends" ? api<Trend[]>(path, options).then(setTrends)
      : current === "alerts" ? Promise.all([api<Alert[]>("/trade/alerts", options),
          api<Subscription[]>("/trade/subscriptions", options)]).then(([items, rules]) => { setAlerts(items); setSubscriptions(rules); })
      : current === "records" ? api<RecordPage>(path + "&page=" + page, options).then(setResult)
      : Promise.resolve();
    request.catch(err => { if (!controller.signal.aborted) setError(err.message); })
      .finally(() => { if (!controller.signal.aborted) setBusy(false); });
    return () => controller.abort();
  }, [current, filters, page, refresh]);

  function apply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const next = new URLSearchParams();
    for (const [key, value] of new FormData(event.currentTarget)) {
      const plain = String(value).trim();
      if (plain) next.set(key, key === "country" || key === "hs_version" ? plain.toUpperCase() : plain);
    }
    next.delete("party");
    filter(next);
  }

  function filter(next: URLSearchParams) {
    setSelected(undefined);
    setAssessment(undefined);
    setSource(undefined);
    setPage(1);
    setMessage("");
    setFilters(next);
  }

  async function action(work: () => Promise<unknown>) {
    setError("");
    setMessage("");
    try { await work(); }
    catch (err) { setError((err as Error).message); }
  }

  const tabs = [["records", t("企业贸易记录", "Company trade records")], ["trends", t("采购趋势", "Purchase trends")],
    ["alerts", t("商机提醒", "Opportunity alerts")], ["official", t("官方汇总统计", "Official aggregate statistics")],
    ...(admin ? [["imports", t("批量导入", "Bulk import")]] : [])];
  const empty = t("当前筛选下企业级数据不足。", "Insufficient company-level data for these filters.");
  return <>
    <PageHeader title={graph ? t("供应链关系图谱", "Supply chain relationships") : t("海关数据中心", "Customs data center")} />
    {!graph && <nav aria-label={t("海关视图", "Customs views")} className="catalog-controls mb-4">
      {tabs.map(([key, label]) => <Button key={key} variant={tab === key ? "default" : "outline"}
        aria-pressed={tab === key} onClick={() => { setTab(key); setError(""); setMessage(""); }}>{label}</Button>)}
    </nav>}
    {(graph || tab === "records" || tab === "trends") && <section className="panel mb-4">
      <form className="catalog-controls" onSubmit={apply}>
        <label>{t("数据范围", "Data scope")}<select className="field" name="scope" defaultValue={scope}>
          <option value="authorized_dataset">{t("授权数据", "Authorized data")}</option>
          <option value="synthetic">{t("合成演示", "Synthetic demo")}</option>
        </select></label>
        <label>{t("商品编码", "HS code")}<input className="field" name="hs_code" inputMode="numeric" /></label>
        <label>{t("编码版本", "HS version")}<input className="field" name="hs_version" /></label>
        <label>{t("产品关键词", "Product keyword")}<input className="field" name="keyword" maxLength={120} /></label>
        <label>{t("国家代码", "Country code")}<input className="field" name="country" maxLength={2} /></label>
        <label>{t("方向", "Direction")}<Direction optional /></label>
        <label>{t("开始日期", "Start date")}<input className="field" name="start" type="date" /></label>
        <label>{t("结束日期", "End date")}<input className="field" name="end" type="date" /></label>
        <Button type="submit">{t("筛选", "Filter")}</Button>
        <Button type="button" variant="outline" onClick={() => action(async () => {
          await api("/trade/subscriptions", post(Object.fromEntries(filters)));
          setMessage(t("已订阅当前筛选。", "Subscribed to current filters."));
        })}>{t("订阅筛选", "Subscribe")}</Button>
      </form>
      {scope === "synthetic" && <Notice>{t("当前显示隔离的合成演示数据。", "Showing isolated synthetic demo data.")}</Notice>}
      {filters.has("party") && <Button variant="outline" onClick={() => {
        const next = new URLSearchParams(filters); next.delete("party"); filter(next);
      }}>{t("清除企业筛选", "Clear company filter")}</Button>}
    </section>}
    {error && <p role="alert">{error}</p>}
    {message && <p role="status">{message}</p>}
    {busy && <p aria-live="polite">{t("正在加载…", "Loading…")}</p>}
    {!busy && !error && current === "records" && result && (result.items.length ? <section className="panel">
      <div className="overflow-x-auto"><table className="w-full text-left"><thead><tr>
        {[t("日期", "Date"), t("商品", "Product"), t("出口商", "Exporter"), t("进口商", "Importer"),
          t("数量", "Quantity"), t("金额", "Value"), t("记录", "Record")].map(label => <th key={label} className="p-2">{label}</th>)}
      </tr></thead><tbody>{result.items.map(row => <tr key={row.id} className="border-t">
        <td className="p-2">{row.trade_date} · {row.direction === "import" ? t("进口", "Import") : t("出口", "Export")}</td>
        <td className="p-2">{row.product}<br />{row.hs_code} · {row.hs_version}</td>
        <td className="p-2">{row.exporter} · {row.origin}</td><td className="p-2">{row.importer} · {row.destination}</td>
        <td className="p-2">{row.quantity ?? "—"} {row.quantity_unit}</td>
        <td className="p-2">{row.amount ?? "—"} {row.currency}</td>
        <td className="p-2"><Button variant="outline" onClick={() => action(async () => {
          setSelected(row); setAssessment(undefined); setSource(undefined);
          setSource({ id: row.id, items: await api<Evidence[]>(`/trade/records/${row.id}/evidence`) });
        })}>{t("查看", "View")}</Button></td>
      </tr>)}</tbody></table></div>
      <div className="catalog-controls mt-3">
        <Button variant="outline" disabled={page === 1} onClick={() => setPage(page - 1)}>{t("上一页", "Previous")}</Button>
        <Button variant="outline" disabled={!result.has_more} onClick={() => setPage(page + 1)}>{t("下一页", "Next")}</Button>
      </div>
    </section> : <Notice>{empty}</Notice>)}
    {current === "records" && selected && <section className="panel mt-4">
      <h2>{selected.product} · {t("来源和评分", "Evidence and scoring")}</h2>
      {source?.id === selected.id && <ul>{source.items.map(item => <li key={item.batch_id + item.line}>
        {item.source.label} · {t("行", "Line")} {item.line} · {item.locator} · <code className="break-all">{item.source.sha256}</code>
      </li>)}</ul>}
      <form className="catalog-controls mt-3" onSubmit={event => {
        event.preventDefault(); const data = Object.fromEntries(new FormData(event.currentTarget));
        void action(async () => setAssessment(await api<Score>(`/trade/records/${selected.id}/score`,
          post({ product: data.product, role: data.role, explain_with_deepseek: data.explain === "on" }))));
      }}>
        <label>{t("目标商品", "Target product")}<input name="product" className="field" defaultValue={selected.product} key={selected.id} required maxLength={160} /></label>
        <label>{t("企业角色", "Company role")}<select name="role" className="field">
          <option value="importer">{t("进口商", "Importer")}</option><option value="exporter">{t("出口商", "Exporter")}</option>
        </select></label>
        <label><input type="checkbox" name="explain" /> {t("用 DeepSeek 解读分数", "Explain scores with DeepSeek")}</label>
        <Button>{t("综合评分", "Composite score")}</Button>
      </form>
      {assessment && <div aria-live="polite"><p>{t("优先级", "Priority")} {assessment.scores.priority} / 100 · {assessment.version}</p>
        {assessment.ai && <p>{assessment.ai.summary ?? t("模型解读暂不可用。", "Model explanation unavailable.")}</p>}
        <ul>{[...assessment.explanation.reasons, ...assessment.explanation.unknowns].map((item, index) => <li key={index}>{item}</li>)}</ul>
      </div>}
      {admin && scope === "authorized_dataset" && <IdentityForm trade={selected} onMessage={setMessage} />}
    </section>}
    {!busy && !error && current === "relationships" && relations && (relations.records ? <section className="panel">
      <h2>{t("出口商 → 商品 → 进口商", "Exporter → Product → Importer")}</h2>
      <p className="muted">{relations.records} {t("条贸易记录。选择企业查看历史贸易伙伴。", "trade records. Select a company to see historical partners.")}</p>
      <RelationshipGraph data={relations} onParty={party => {
        const next = new URLSearchParams(filters); next.set("party", party); filter(next);
      }} />
    </section> : <Notice>{empty}</Notice>)}
    {!busy && !error && current === "trends" && trends && (trends.length ? <section className="panel overflow-x-auto">
      <table className="w-full text-left"><thead><tr>{[t("月份", "Month"), t("记录频次", "Records"),
        t("数量及月度变化", "Quantity and monthly change"), t("金额及月度变化", "Value and monthly change")]
        .map(label => <th className="p-2" key={label}>{label}</th>)}</tr></thead><tbody>
        {trends.map(row => <tr key={row.month} className="border-t"><td className="p-2">{row.month}</td>
          <td className="p-2">{row.records}{row.change && <small> · Δ {row.change.records}</small>}</td>
          <td className="p-2">{format(row.quantity)}{row.change && <small> · Δ {format(row.change.quantity)}</small>}</td>
          <td className="p-2">{format(row.amount)}{row.change && <small> · Δ {format(row.change.amount)}</small>}</td>
        </tr>)}</tbody></table>
    </section> : <Notice>{empty}</Notice>)}
    {!busy && current === "alerts" && <section className="panel">
      <Button variant="outline" onClick={() => setRefresh(refresh + 1)}>{t("刷新提醒", "Refresh alerts")}</Button>
      <h2 className="mt-3">{t("新增贸易提醒", "New trade alerts")}</h2>
      {!alerts.length && <Notice>{t("暂无商机提醒。", "No opportunity alerts yet.")}</Notice>}
      <ul>{alerts.map(alert => <li key={alert.id} className="my-2">
        {alert.trade.trade_date} · {alert.trade.product} · {alert.trade.exporter} → {alert.trade.importer}
        {!alert.read_at && <Button className="ml-2" variant="outline" onClick={() => action(async () => {
          await api(`/trade/alerts/${alert.id}/read`, { method: "POST" }); setRefresh(refresh + 1);
        })}>{t("标为已读", "Mark read")}</Button>}
      </li>)}</ul>
      <h2 className="mt-3">{t("我的订阅", "My subscriptions")}</h2>
      <ul>{subscriptions.map(rule => <li key={rule.id} className="my-2">
        {rule.scope === "synthetic" ? t("合成数据", "Synthetic data") : t("授权数据", "Authorized data")}
        {" · "}{Object.values(rule.filters).join(" · ") || t("全部记录", "All records")}
        <Button className="ml-2" variant="outline" onClick={() => action(async () => {
          await api(`/trade/subscriptions/${rule.id}`, { method: "DELETE" }); setRefresh(refresh + 1);
        })}>{t("取消订阅", "Unsubscribe")}</Button></li>)}</ul>
    </section>}
    {current === "official" && <OfficialStatistics />}
    {current === "alerts" && <SourceOpportunityAlerts />}
    {current === "imports" && admin && <TradeImports />}
  </>;
}

type SourceWatch = { id: string; keyword: string; sources: string[]; next_run: string };
type SourceAlert = { id: string; excerpt: string; source: string; source_url: string; fetched_at: string; read_at: string | null };

function SourceOpportunityAlerts() {
  const t = useCopy();
  const [watches, setWatches] = useState<SourceWatch[]>([]);
  const [alerts, setAlerts] = useState<SourceAlert[]>([]);
  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);
  const [working, setWorking] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    const options = { signal: controller.signal };
    Promise.all([api<SourceWatch[]>("/opportunities/watches", options), api<SourceAlert[]>("/opportunities/alerts", options)])
      .then(([rules, items]) => { setWatches(rules); setAlerts(items); })
      .catch(err => { if (!controller.signal.aborted) setError(err.message); });
    return () => controller.abort();
  }, [refresh]);
  const run = async (action: () => Promise<unknown>) => {
    setError(""); setWorking(true);
    try { await action(); setRefresh(value => value + 1); }
    catch (err) { setError((err as Error).message); }
    finally { setWorking(false); }
  };
  const label = (source: string) => source === "ted" ? "TED" : t("获准官网", "Approved websites");
  return <section className="panel mt-4">
    <h2>{t("采购公告与企业动态", "Procurement notices and company updates")}</h2>
    <form className="catalog-controls mt-3" onSubmit={event => {
      event.preventDefault();
      const form = new FormData(event.currentTarget);
      void run(() => api("/opportunities/watches", post({ keyword: form.get("keyword"), sources: form.getAll("sources") })));
    }}>
      <label>{t("监控关键词", "Watch keyword")}<input className="field" name="keyword" required minLength={2} maxLength={160} /></label>
      <label><input type="checkbox" name="sources" value="ted" defaultChecked /> TED</label>
      <label><input type="checkbox" name="sources" value="website" defaultChecked /> {label("website")}</label>
      <Button disabled={working}>{t("保存监控条件", "Save watch")}</Button>
    </form>
    {!!watches.length && <ul className="activity my-3">{watches.map(watch => <li key={watch.id}>
      <span>{watch.keyword} · {watch.sources.map(label).join(" / ")}</span>
      <span>{t("下次检查", "Next check")} {new Date(watch.next_run).toLocaleString()}</span>
      <Button variant="outline" disabled={working} onClick={() => void run(() =>
        api("/opportunities/watches/" + watch.id, { method: "DELETE" }))}>{t("移除", "Remove")}</Button>
    </li>)}</ul>}
    <Button className="my-3" variant="outline" onClick={() => setRefresh(value => value + 1)}>{t("刷新公告提醒", "Refresh notice alerts")}</Button>
    {error && <p role="alert">{error}</p>}
    <ul className="activity">{alerts.map(alert => <li key={alert.id}>
      <a className="underline" href={alert.source_url} target="_blank" rel="noopener noreferrer">{alert.excerpt}</a>
      <span>{label(alert.source)} · {new Date(alert.fetched_at).toLocaleDateString()}</span>
      {!alert.read_at && <Button variant="outline" disabled={working} onClick={() => void run(() =>
        api("/opportunities/alerts/" + alert.id + "/read", { method: "POST" }))}>{t("标为已读", "Mark read")}</Button>}
    </li>)}</ul>
  </section>;
}

function IdentityForm({ trade, onMessage }: { trade: Trade; onMessage: (value: string) => void }) {
  const t = useCopy();
  const [error, setError] = useState("");
  return <details className="mt-3">
    <summary>{t("关联已审核企业", "Link a reviewed company")}</summary>
    <form className="catalog-controls mt-2" key={trade.id} onSubmit={async event => {
      event.preventDefault();
      setError("");
      const { role, catalog_id, evidence } = Object.fromEntries(new FormData(event.currentTarget));
      try {
        await api(`/trade/records/${trade.id}/identity/${role}`, post({ catalog_id, evidence }));
        onMessage(t("企业身份已关联。", "Company identity linked."));
      } catch (err) { setError((err as Error).message); }
    }}>
      <label>{t("企业角色", "Company role")}<select name="role" className="field">
        <option value="importer">{t("进口商", "Importer")}</option><option value="exporter">{t("出口商", "Exporter")}</option>
      </select></label>
      <label>{t("企业库档案 ID", "Catalog record ID")}<input name="catalog_id" className="field" required /></label>
      <label>{t("核对依据", "Review evidence")}<input name="evidence" className="field" minLength={12} maxLength={1000} required /></label>
      <Button>{t("确认关联", "Confirm link")}</Button>
    </form>
    {error && <p role="alert">{error}</p>}
  </details>;
}

function Direction({ optional = false }: { optional?: boolean }) {
  const t = useCopy();
  return <select className="field" name="direction">{optional && <option value="">{t("全部", "All")}</option>}
    <option value="import">{t("进口", "Import")}</option><option value="export">{t("出口", "Export")}</option>
  </select>;
}

function RelationshipGraph({ data, onParty }: { data: Relationship; onParty: (id: string) => void }) {
  const t = useCopy();
  const [page, setPage] = useState(0);
  const pages = Math.ceil(data.edges.length / 20);
  const current = Math.min(page, pages - 1);
  const labels = new Map(data.nodes.map(node => [node.id, node]));
  return <div className="mt-3">
    {data.edges.slice(current * 20, (current + 1) * 20).map(edge => <div
      className="grid grid-cols-[1fr_auto_1fr_auto_1fr] items-center gap-1 border-b py-2 sm:gap-3"
      key={edge.exporter + edge.product + edge.importer}>
      <Button variant="outline" className="h-auto min-h-11 whitespace-normal break-all" onClick={() => { setPage(0); onParty(edge.exporter); }}>{labels.get(edge.exporter)?.label}</Button>
      <span aria-hidden="true">→</span>
      <div className="text-center"><strong>{labels.get(edge.product)?.label}</strong><br />
        <small>{labels.get(edge.product)?.version} · {edge.records} {t("条", "records")}</small></div>
      <span aria-hidden="true">→</span>
      <Button variant="outline" className="h-auto min-h-11 whitespace-normal break-all" onClick={() => { setPage(0); onParty(edge.importer); }}>{labels.get(edge.importer)?.label}</Button>
    </div>)}
    {pages > 1 && <div className="catalog-controls mt-3">
      <Button variant="outline" disabled={current <= 0} onClick={() => setPage(current - 1)}>{t("上一页", "Previous")}</Button>
      <span>{current + 1} / {pages}</span>
      <Button variant="outline" disabled={current + 1 >= pages} onClick={() => setPage(current + 1)}>{t("下一页", "Next")}</Button>
    </div>}
  </div>;
}

function OfficialStatistics() {
  const t = useCopy();
  const [result, setResult] = useState<Official>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [provider, setProvider] = useState("comtrade");
  const defaults = { comtrade: ["2023", "36", "0"], census: ["2023-01", "US", "5700"], eurostat: ["2023", "DK", "US"] };
  const [period, reporter, partner] = defaults[provider as keyof typeof defaults];
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const params = new URLSearchParams();
    for (const [key, value] of new FormData(event.currentTarget)) params.set(key, String(value).trim().toUpperCase());
    params.set("provider", provider);
    params.set("direction", (params.get("direction") ?? "").toLowerCase());
    setResult(undefined); setError(""); setBusy(true);
    try { setResult(await api<Official>("/trade/official?" + params)); }
    catch (err) { setError((err as Error).message); }
    finally { setBusy(false); }
  }
  return <section className="panel">
    <Notice>{t("官方统计呈现报告国与伙伴国的汇总数据。企业贸易关系需要企业级记录。", "Official statistics summarize reporter and partner trade. Company relationships require shipment-level records.")}</Notice>
    <form className="catalog-controls my-3" onSubmit={submit}>
      <label>{t("数据源", "Source")}<select className="field" value={provider} disabled={busy} onChange={event => {
        setProvider(event.target.value); setResult(undefined); setError("");
      }}>
        <option value="comtrade">UN Comtrade</option><option value="census">U.S. Census</option><option value="eurostat">Eurostat</option>
      </select></label>
      <label>{t("期间", "Period")}<input key={provider + "period"} name="period" className="field" defaultValue={period} required /></label>
      <label>{t("报告国代码", "Reporter code")}<input key={provider + "reporter"} name="reporter" className="field" defaultValue={reporter} required /></label>
      <label>{t("伙伴代码", "Partner code")}<input key={provider + "partner"} name="partner" className="field" defaultValue={partner} required /></label>
      <label>HS<input name="hs_code" className="field" defaultValue="8708" required /></label>
      <label>{t("方向", "Direction")}<Direction /></label>
      <Button disabled={busy}>{busy ? t("正在查询…", "Querying…") : t("查询官方统计", "Query statistics")}</Button>
    </form>
    {error && <p role="alert">{error}</p>}
    {result && <div aria-live="polite">
      <a className="underline" href={result.source_url} target="_blank" rel="noreferrer">{t("官方源查询", "Official source query")}</a> · {result.retrieved_at}
      {result.truncated && <Notice>{t("已达到源数据预览上限。", "Source preview limit reached.")}</Notice>}
      {!result.items.length && <Notice>{t("所选条件下无公开汇总记录。", "No public aggregate records for this selection.")}</Notice>}
      <ul>{result.items.map((row, index) => <li key={index}>{row.period} · {row.reporter} / {row.partner} · {row.hs_code}
        {row.hs_version && " · " + row.hs_version} · {row.amount ?? "—"} {row.currency}
        {row.quantity != null && ` · ${row.quantity} ${row.quantity_unit}`}</li>)}</ul>
    </div>}
  </section>;
}

type Batch = { id: string; status: string; source: { label: string; type: string }; summary: { added?: number; duplicates?: number; error?: string; valid?: number } };
type PreviewTrade = Pick<Trade, "trade_date" | "hs_code" | "product" | "origin" | "destination" | "direction">
  & { details: Pick<Trade, "importer" | "exporter"> };
function TradeImports() {
  const t = useCopy();
  const [items, setItems] = useState<Batch[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [mode, setMode] = useState("native");
  const [preview, setPreview] = useState<{ body: Record<string, unknown>; count: number }>();
  const [review, setReview] = useState<{ id: string; sample: PreviewTrade[] }>();
  async function reload() {
    try { setItems(await api<Batch[]>("/trade/imports")); }
    catch (err) { setError((err as Error).message); }
  }
  useEffect(() => { void reload(); }, []);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const file = data.get("file");
    if (!(file instanceof File) || file.size > 4000000) {
      setError(t("请选择 4 MB 以内的 CSV。", "Choose a CSV up to 4 MB.")); return;
    }
    setBusy(true); setError(""); setPreview(undefined);
    try {
      const body = { ...Object.fromEntries(data), file: undefined, request_id: crypto.randomUUID(),
        usage_authorized: true, require_review: true, content: await file.text() };
      const result = await api<{ count: number }>("/trade/imports/preview", post(body));
      setPreview({ body, count: result.count });
    } catch (err) { setError((err as Error).message); }
    finally { setBusy(false); }
  }
  async function enqueue() {
    if (!preview) return;
    setBusy(true); setError("");
    try { await api("/trade/imports", post(preview.body)); setPreview(undefined); await reload(); }
    catch (err) { setError((err as Error).message); }
    finally { setBusy(false); }
  }
  async function decide(decision: "approve" | "reject") {
    if (!review) return;
    setBusy(true); setError("");
    try {
      await api("/trade/imports/" + review.id + "/review", post({ decision }));
      setReview(undefined);
      await reload();
    } catch (err) { setError((err as Error).message); }
    finally { setBusy(false); }
  }
  return <section className="panel">
    <form className="catalog-controls" onSubmit={submit} onChange={() => setPreview(undefined)}>
      <label>{t("来源名称", "Source label")}<input className="field" name="source_label" required maxLength={200} /></label>
      <label>{t("来源标识（跨批固定）", "Stable source namespace")}<input className="field" name="source_namespace"
        pattern="[a-z0-9][a-z0-9._\-]{0,79}" required /></label>
      <label>{t("数据范围", "Data scope")}<select name="source_type" className="field">
        <option value="authorized_dataset">{t("授权数据", "Authorized data")}</option>
        <option value="synthetic">{t("合成演示", "Synthetic demo")}</option>
      </select></label>
      <label>{t("格式", "Format")}<select name="format" className="field" value={mode} onChange={event => setMode(event.target.value)}>
        <option value="native">{t("贸易 CSV", "Trade CSV")}</option><option value="cleaning_engine">Data Cleaning Engine</option>
      </select></label>
      {mode === "cleaning_engine" && <>
        <label>HS<input name="hs_code" className="field" required /></label>
        <label>{t("编码版本", "HS version")}<input name="hs_version" className="field" required /></label>
        <label>{t("方向", "Direction")}<Direction /></label>
      </>}
      <label>CSV<input name="file" className="field" type="file" accept=".csv,text/csv" required /></label>
      <label><input type="checkbox" required /> {t("确认拥有该数据的使用授权", "I confirm authorization to use this data")}</label>
      <Button disabled={busy}>{t("预览", "Preview")}</Button>
    </form>
    {error && <p role="alert">{error}</p>}
    {preview && <div className="catalog-controls my-3"><span>{preview.count} {t("条通过校验", "validated rows")}</span>
      <Button disabled={busy} onClick={enqueue}>{t("提交审核", "Submit for review")}</Button></div>}
    <Button className="my-3" variant="outline" disabled={busy} onClick={reload}>{t("刷新批次", "Refresh batches")}</Button>
    <ul>{items.map(item => <li key={item.id}>{item.source.label} · {item.source.type} · {item.status}
      {item.summary.added != null && ` · ${t("新增", "Added")} ${item.summary.added} · ${t("重复", "Duplicates")} ${item.summary.duplicates}`}
      {item.status === "review" && <Button className="ml-2" variant="outline" disabled={busy} onClick={async () => {
        setReview(undefined); setError("");
        try { setReview(await api<{ id: string; sample: PreviewTrade[] }>("/trade/imports/" + item.id)); }
        catch (err) { setError((err as Error).message); }
      }}>{t("审核", "Review")} ({item.summary.valid})</Button>}
      {item.summary.error && " · " + item.summary.error}</li>)}</ul>
    {review && <section className="mt-4">
      <h2>{t("贸易记录样本", "Trade record sample")}</h2>
      <ul>{review.sample.map((row, index) => <li key={index}>
        {row.trade_date} · {row.hs_code} · {row.product} · {row.direction} · {row.details.exporter} ({row.origin})
        {" → "}{row.details.importer} ({row.destination})
      </li>)}</ul>
      <div className="mt-2 flex gap-2">
        <Button disabled={busy} onClick={() => void decide("approve")}>{t("批准导入", "Approve import")}</Button>
        <Button variant="outline" disabled={busy} onClick={() => void decide("reject")}>{t("拒绝批次", "Reject batch")}</Button>
      </div>
    </section>}
  </section>;
}
