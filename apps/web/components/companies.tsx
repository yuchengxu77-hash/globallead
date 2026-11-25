"use client";

import { Building2, Plus, Search } from "lucide-react";
import Link from "next/link";
import { useCopy } from "@/lib/preferences";
import { useRouter } from "next/navigation";
import { type FormEvent, useEffect, useState } from "react";
import { api, ApiError, type Company, type CompanyInput, type CompanyPage } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { PageHeader, Pagination } from "./page-ui";
import { CompanySales } from "./sales-workspace";

type Editor = { mode: "create" } | { mode: "view" | "edit" | "delete"; company: Company };

const fields = [
  ["name", "企业名称", 160], ["domain", "企业域名", 512],
  ["country", "国家或地区", 80], ["industry", "行业", 100],
] as const;
const pageSize = 10;

export function Companies() {
  const t = useCopy();
  const router = useRouter();
  const [list, setList] = useState<CompanyPage | null>(null);
  const [filter, setFilter] = useState({ q: "", page: 1, version: 0 });
  const [resolved, setResolved] = useState<typeof filter | null>(null);
  const [editor, setEditor] = useState<Editor | null>(null);
  const [error, setError] = useState("");
  const [detailError, setDetailError] = useState("");
  const [detailPending, setDetailPending] = useState(false);
  const loading = resolved !== filter;

  useEffect(() => {
    const id = new URL(window.location.href).searchParams.get("company");
    if (!id || !/^[0-9a-f-]{36}$/i.test(id)) return;
    const controller = new AbortController();
    api<Company>("/companies/" + id, { signal: controller.signal }).then(
      company => { if (!controller.signal.aborted) setEditor({ mode: "view", company }); },
      () => { if (!controller.signal.aborted) setDetailError("无法加载关联企业。"); },
    );
    return () => controller.abort();
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const params = new URLSearchParams({ q: filter.q, page: String(filter.page), page_size: String(pageSize) });

    async function load() {
      try {
        const result = await api<CompanyPage>("/companies?" + params, { signal: controller.signal });
        if (controller.signal.aborted) return;
        const last = Math.max(1, Math.ceil(result.total / result.page_size));
        if (filter.page > last) {
          setFilter(current => ({ ...current, page: last }));
          return;
        }
        setList(result);
        setError("");
      } catch (problem) {
        if (controller.signal.aborted) return;
        if (problem instanceof ApiError && problem.status === 401) router.replace("/login");
        else setError(problem instanceof Error ? problem.message : "无法加载企业");
      }
      if (!controller.signal.aborted) setResolved(filter);
    }

    void load();
    return () => controller.abort();
  }, [filter, router]);

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const value = String(new FormData(event.currentTarget).get("q")).trim();
    setFilter(current => ({ q: value, page: 1, version: current.version + 1 }));
  }

  function refresh() {
    setFilter(current => ({ ...current, version: current.version + 1 }));
  }

  async function view(id: string) {
    setDetailPending(true);
    setDetailError("");
    try {
      setEditor({ mode: "view", company: await api<Company>("/companies/" + id) });
    } catch (problem) {
      if (problem instanceof ApiError && problem.status === 401) router.replace("/login");
      setDetailError(problem instanceof Error ? problem.message : "无法加载企业详情");
    } finally {
      setDetailPending(false);
    }
  }

  return <>
    <PageHeader title={t("CRM 企业客户库", "CRM companies")} summary={t("维护组织内的正式客户档案。", "Manage your organization’s CRM records.")}
      action={<Button disabled={detailPending} onClick={() => setEditor({ mode: "create" })}><Plus size={17} />新增企业</Button>} />
    <div className="flex gap-4 mb-4"><Link className="underline" href="/contacts">{t("联系人", "Contacts")}</Link><Link className="underline" href="/tasks">{t("跟进任务", "Follow-up tasks")}</Link></div>
    {editor && <CompanyEditor key={editor.mode} editor={editor} change={setEditor} onSaved={refresh} />}
    <section className="table-panel" aria-label="企业列表">
      <div className="table-toolbar">
        <form className="search-form" onSubmit={search}>
          <Input name="q" aria-label="企业关键词" placeholder="企业名称、域名、国家或行业" maxLength={160} />
          <Button type="submit" variant="outline"><Search size={16} />筛选</Button>
        </form>
        {!loading && !error && list && <span className="muted">共 {list.total} 家企业</span>}
      </div>
      {detailPending && <p className="state" role="status">正在加载企业详情…</p>}
      {detailError && <p className="state error" role="alert">{detailError}</p>}
      {loading ? <p className="state" role="status">正在加载企业…</p> :
        error ? <div className="state"><p className="error" role="alert">{error}</p>
          <Button variant="outline" onClick={refresh}>重试</Button></div> :
        list?.items.length ? <>
          <div className="table-scroll">
            <table><thead><tr><th>企业名称</th><th>域名</th><th>国家或地区</th><th>行业</th><th>操作</th></tr></thead>
              <tbody>{list.items.map(company => <tr key={company.id}>
                <td><span className="company-name"><Building2 size={16} aria-hidden />{company.name}</span></td>
                <td>{company.domain ?? "—"}</td><td>{company.country || "—"}</td><td>{company.industry || "—"}</td>
                <td><Button variant="ghost" disabled={detailPending} aria-label={`查看 ${company.name}`}
                  onClick={() => view(company.id)}>查看</Button></td>
              </tr>)}</tbody></table>
          </div>
          <Pagination page={filter.page} pages={Math.ceil(list.total / list.page_size)}
            move={page => setFilter(current => ({ ...current, page }))} />
        </> : <p className="state">{filter.q ? "未找到匹配的企业。" : "企业库为空。可以从新增企业开始。"}</p>}
    </section>
  </>;
}

function CompanyEditor({ editor, change, onSaved }:
  { editor: Editor; change: (editor: Editor | null) => void; onSaved: () => void }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const company = editor.mode === "create" ? undefined : editor.company;
  const editing = editor.mode === "edit" || editor.mode === "create";
  const heading = editor.mode === "create" ? "新增企业" : editor.mode === "edit" ? "编辑企业" :
    editor.mode === "delete" ? "删除企业" : "企业详情";

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(event.currentTarget)) as CompanyInput;
    setBusy(true);
    setError("");
    try {
      const path = company ? "/companies/" + company.id : "/companies";
      if (editor.mode === "delete") {
        await api(path, { method: "DELETE" });
        change(null);
      } else {
        const saved = await api<Company>(path, {
          method: company ? "PUT" : "POST", body: JSON.stringify(data),
        });
        change({ mode: "view", company: saved });
      }
      onSaved();
    } catch (problem) {
      if (problem instanceof ApiError && problem.status === 401) router.replace("/login");
      setError(problem instanceof Error ? problem.message : "保存失败，请重试");
      setBusy(false);
    }
  }

  return <section className="panel mb-6" aria-label={heading}>
    <div className="flex justify-between items-center gap-3 mb-4">
      <h2>{heading}</h2><Button variant="ghost" disabled={busy} onClick={() => change(null)}>关闭</Button>
    </div>
    {editor.mode === "view" ? <>
      <dl className="detail-grid">
        {fields.map(([key, label]) => <div key={key}><dt>{label}</dt><dd>{editor.company[key] || "—"}</dd></div>)}
        <div><dt>人工备注</dt><dd className="whitespace-pre-wrap">{editor.company.notes || "—"}</dd></div>
      </dl>
      <div className="flex gap-2 mt-5">
        <Button variant="outline" onClick={() => change({ mode: "edit", company: editor.company })}>编辑</Button>
        <Button variant="outline" onClick={() => change({ mode: "delete", company: editor.company })}>删除</Button>
      </div>
      <CompanySales key={editor.company.id} companyId={editor.company.id} />
    </> : <form className="grid gap-4" onSubmit={submit}>
      {editing ? <>
        <div className="detail-grid">
          {fields.map(([key, label, max]) => <label key={key}>{label}
            <Input name={key} maxLength={max} required={key === "name"} defaultValue={company?.[key] ?? ""} />
          </label>)}
        </div>
        <label>人工备注<textarea className="field" name="notes" rows={3} maxLength={5000} defaultValue={company?.notes ?? ""} /></label>
      </> : <p>确认删除「{company?.name}」？删除后无法恢复。</p>}
      {error && <p className="error" role="alert">{error}</p>}
      <div className="flex gap-2">
        <Button type="submit" disabled={busy} variant={editing ? "default" : "destructive"}>
          {busy ? "正在处理…" : editing ? "保存企业" : "确认删除"}
        </Button>
        <Button type="button" variant="outline" disabled={busy}
          onClick={() => change(company ? { mode: "view", company } : null)}>取消</Button>
      </div>
    </form>}
  </section>;
}
