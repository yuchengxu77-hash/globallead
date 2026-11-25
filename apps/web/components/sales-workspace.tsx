"use client";

import Link from "next/link";
import { type FormEvent, type ReactNode, useEffect, useState } from "react";
import { api, type Company } from "@/lib/api";
import { Notice, PageHeader, Pagination } from "./page-ui";
import { Button } from "./ui/button";
import { useProfile } from "./workspace";
import { MailWorkbench } from "./mail-workbench";

type Page<T> = { items: T[]; total: number; page_size: number };
type RecordRow = { id: string; version: number; company_id: string; status?: string; archived?: boolean };
type Contact = RecordRow & {
  full_name: string; job_title: string; department: string; business_email: string | null;
  verification_status: string; email_eligibility?: string; source_type: string; source_reference: string; collection_purpose: string;
  lawful_basis_reference: string; verification_reference: string; phone: string; country: string; preferred_language: string;
};
type Template = RecordRow & { name: string; category: string; subject_template: string; body_template: string };
type Draft = RecordRow & {
  subject: string; body_text: string; generation_method: string; template_version: number;
  evidence_references: { id: string; url: string }[]; missing_information: string[]; contact_id: string | null;
};
type Task = RecordRow & {
  title: string; description: string; task_type: string; priority: string; due_at: string | null;
  assigned_to: string | null; contact_id: string | null; outreach_draft_id: string | null; overdue: boolean;
};
type Activity = { id: string; activity_type: string; description: string; source_type: string; activity_at: string; created_by: string };
type Section = "contacts" | "emails" | "tasks";
const headings = { contacts: "联系人管理", emails: "AI 开发信", tasks: "任务中心" };
const paths = { contacts: "/contacts", emails: "/outreach-drafts", tasks: "/follow-up-tasks" };
const labels: Record<string, string> = {
  unknown: "未知", unverified: "未核验", verified: "已人工核验", invalid: "无效", opted_out: "已退出",
  allowed: "已记录允许联系", blocked: "禁止联系", suppressed: "禁止联系", permission_unknown: "联系权限待核查",
  archived: "已归档", no_contact: "未选联系人", draft: "草稿", needs_review: "待审核", approved: "已审核",
  revision_requested: "退回修改", todo: "待办", in_progress: "进行中", completed: "已完成", cancelled: "已取消",
  contact_created: "创建联系人", contact_updated: "更新联系人", contact_preference: "更新联系偏好",
  contact_verification: "人工核验邮箱", contact_archive: "归档联系人", contact_anonymize: "匿名化联系人",
  draft_generated: "生成草稿", draft_edited: "编辑草稿", draft_needs_review: "提交草稿审核",
  draft_approved: "审核通过", draft_revision_requested: "退回修改", draft_archived: "归档草稿",
  task_created: "创建跟进任务", task_updated: "修改跟进任务", task_completed: "完成跟进任务",
  task_cancelled: "取消跟进任务", external_contact: "外部渠道联络", reply_recorded: "记录客户回复",
  materials_prepared: "准备产品资料", meeting: "会议", follow_up_later: "稍后跟进", note: "沟通备注",
};
const categories = {
  first_contact: "初次开发信", product_introduction: "产品介绍", distributor_cooperation: "经销商合作邀请",
  follow_up: "跟进邮件", reconnection: "重新联系", custom: "自定义",
};
const taskTypes = {
  first_contact: "初次联系", follow_up: "跟进", quote_preparation: "准备报价", product_information: "产品资料",
  meeting_preparation: "准备会议", customer_research: "客户研究", other: "其他",
};

function useRead<T>(path: string | null, revision = 0) {
  const [result, setResult] = useState<{ path: string; data?: T; error?: string }>();
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    api<T>(path, { signal: controller.signal }).then(
      data => { if (!controller.signal.aborted) setResult({ path, data }); },
      error => { if (!controller.signal.aborted) setResult({ path, error: String(error.message) }); },
    );
    return () => controller.abort();
  }, [path, revision]);
  return result?.path === path ? result : undefined;
}

function Input({ name, label, value, required = false, type = "text", max = 160 }:
  { name: string; label: string; value?: string | null; required?: boolean; type?: string; max?: number }) {
  return <label>{label}<input className="field" name={name} defaultValue={value ?? ""} required={required}
    type={type} maxLength={max} /></label>;
}

function Select({ name, label, options, value, empty, onChange, required }:
  { name: string; label: string; options: Record<string, string>; value?: string | null;
    empty?: string; onChange?: (value: string) => void; required?: boolean }) {
  return <label>{label}<select className="field" aria-label={label} name={name} defaultValue={value ?? (empty ? "" : undefined)}
    required={required} onChange={event => onChange?.(event.target.value)}>
    {empty && <option value="">{empty}</option>}
    {Object.entries(options).map(([id, title]) => <option key={id} value={id}>{title}</option>)}
  </select></label>;
}

function TextBox({ name, label, value, required = false, max = 12000 }:
  { name: string; label: string; value?: string; required?: boolean; max?: number }) {
  return <label>{label}<textarea className="field" name={name} defaultValue={value} rows={4} required={required} maxLength={max} /></label>;
}

type FormValues = Record<string, FormDataEntryValue>;
function Editor({ children, submit, text, extras }: {
  children: ReactNode; submit: (values: FormValues, button?: string) => Promise<void>; text: string; extras?: ReactNode;
}) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const values = Object.fromEntries(new FormData(event.currentTarget));
    const button = (event.nativeEvent as SubmitEvent).submitter?.getAttribute("value") ?? undefined;
    setBusy(true);
    setError("");
    try { await submit(values, button); }
    catch (problem) { setError(problem instanceof Error ? problem.message : "操作失败"); }
    finally { setBusy(false); }
  }
  return <form className="grid gap-3" onSubmit={save}>
    <fieldset className="grid gap-3" disabled={busy}>{children}
      {error && <p role="alert" className="error">{error}</p>}
      <div className="flex flex-wrap gap-2"><Button type="submit">{busy ? "处理中…" : text}</Button>{extras}</div>
    </fieldset>
  </form>;
}

function write<T>(path: string, data: object, method = "POST") {
  return api<T>(path, { method, body: JSON.stringify(data) });
}

function CompanyPicker({ value, change, required = true }: { value?: string; change?: (id: string) => void; required?: boolean }) {
  const [query, setQuery] = useState("");
  const list = useRead<Page<Company>>("/companies?page_size=30&q=" + encodeURIComponent(query));
  const selected = useRead<Company>(value ? "/companies/" + value : null);
  const options = Object.fromEntries((list?.data?.items ?? []).map(row => [row.id, row.name]));
  if (value) options[value] = selected?.data?.name ?? options[value] ?? "当前企业";
  return <>
    {!value && <label>查找企业<input className="field" value={query} onChange={event => setQuery(event.target.value)} /></label>}
    <Select key={value ? "selected-" + value : "all"} name="company_id" label="CRM 企业" options={options}
      value={value} empty={required ? "请选择企业" : "所有企业"} required={required} onChange={change} />
    {list?.error && <p role="alert">{list.error}</p>}
  </>;
}

function RelatedFields({ companyId, contactId, draftId, drafts = false }:
  { companyId: string; contactId?: string | null; draftId?: string | null; drafts?: boolean }) {
  const contacts = useRead<Page<Contact>>(companyId ? "/contacts?page_size=100&company_id=" + companyId : null);
  const draftList = useRead<Page<Draft>>(drafts && companyId ? "/outreach-drafts?page_size=100&company_id=" + companyId : null);
  const options = Object.fromEntries((contacts?.data?.items ?? []).map(row => [row.id, row.full_name || row.job_title || "未命名联系人"]));
  if (contactId && !options[contactId]) options[contactId] = "已关联联系人";
  return <>
    <Select name="contact_id" label="联系人" empty="不指定联系人" options={options} value={contactId} />
    {drafts && <Select name="outreach_draft_id" label="关联草稿" empty="不指定草稿"
      options={Object.fromEntries((draftList?.data?.items ?? []).map(row => [row.id, row.subject]))} value={draftId} />}
    {(contacts?.error || draftList?.error) && <p role="alert">{contacts?.error ?? draftList?.error}</p>}
  </>;
}

const contactFields = [
  ["full_name", "联系人姓名", 160], ["job_title", "职位", 160], ["department", "部门", 120],
  ["business_email", "商务邮箱", 254], ["phone", "电话", 60], ["country", "国家或地区", 80],
  ["preferred_language", "偏好语言", 24],
] as const;

function ContactForm({ companyId, row, saved }: { companyId?: string; row?: Contact; saved: (id: string) => void }) {
  return <Editor text="保存联系人" submit={async values => {
    const { company_id, ...fields } = values;
    const result = row
      ? await write<Contact>("/contacts/" + row.id, { ...fields, version: row.version }, "PATCH")
      : await write<Contact>("/contacts", { ...fields, company_id });
    saved(result.id);
  }}>
    {!row && <CompanyPicker value={companyId} />}
    <div className="detail-grid">{contactFields.map(([name, label, max]) => <Input key={name} name={name}
      label={label} value={row?.[name]} max={max} type={name === "business_email" ? "email" : "text"} />)}</div>
    <Select name="source_type" label="联系人来源" value={row?.source_type} options={{
      manual: "人工录入", authorized_business: "获授权业务往来", authorized_material: "经许可的业务资料",
    }} />
    <Input name="source_reference" label="来源依据" required max={500} value={row?.source_reference} />
    <Input name="collection_purpose" label="收集用途" required max={300} value={row?.collection_purpose} />
    <Input name="lawful_basis_reference" label="联系许可依据" max={500} value={row?.lawful_basis_reference} />
  </Editor>;
}

function Templates({ optionsChanged }: { optionsChanged: () => void }) {
  const [archived, setArchived] = useState(false);
  const [selected, setSelected] = useState<Template>();
  const [page, setPage] = useState(1);
  const [version, setVersion] = useState(0);
  const rows = useRead<Page<Template>>("/email-templates?archived=" + archived + "&page=" + page, version);
  const history = useRead<{ history: Page<{ id: string; version: number; content: { subject_template: string; body_template: string } }> }>(
    selected ? "/email-templates/" + selected.id : null, version);
  const [editing, setEditing] = useState(false);
  function changed(row?: Template) {
    setSelected(row); setVersion(value => value + 1); optionsChanged();
  }
  return <section className="panel my-4 space-y-3" aria-label="开发信模板">
    <h2>开发信模板</h2>
    <div className="flex gap-2">
      <Button onClick={() => { setSelected(undefined); setEditing(true); }}>新建模板</Button>
      <Button variant="outline" onClick={() => { setArchived(!archived); setPage(1); }}>{archived ? "查看有效模板" : "查看归档模板"}</Button>
    </div>
    {!rows && <p role="status">正在读取模板…</p>}
    {rows?.error && <p role="alert">{rows.error}</p>}
    {rows?.data?.items.length === 0 && <p>暂无模板。</p>}
    <ul className="activity">{rows?.data?.items.map(row => <li key={row.id}>
      <Button variant="ghost" onClick={() => { setSelected(row); setEditing(false); }}>{row.name}</Button>
      <span>{categories[row.category as keyof typeof categories]} · v{row.version}</span>
    </li>)}</ul>
    {rows?.data && <Pagination page={page} pages={Math.max(1, Math.ceil(rows.data.total / rows.data.page_size))} move={setPage} />}
    {editing && <Editor key={selected?.id ?? "new"} text="保存模板" submit={async values => {
      const row = selected
        ? await write<Template>("/email-templates/" + selected.id, { ...values, version: selected.version }, "PATCH")
        : await write<Template>("/email-templates", values);
      changed(row); setEditing(false);
    }}>
      <Input name="name" label="模板名称" value={selected?.name} required />
      <Select name="category" label="模板分类" options={categories} value={selected?.category} />
      <Input name="subject_template" label="主题模板" max={240} value={selected?.subject_template} required />
      <TextBox name="body_template" label="正文模板" value={selected?.body_template} required />
      <p className="muted">变量示例 · {"{{company_name}} · {{product_name}} · {{sender_name}}"}</p>
    </Editor>}
    {selected && !editing && <div className="space-y-3">
      <h3>{selected.name}</h3>
      <p>{selected.subject_template}</p><p className="whitespace-pre-wrap">{selected.body_template}</p>
      <Editor text="复制模板" submit={async (_values, action) => {
        changed(await write<Template>("/email-templates/" + selected.id + "/" + (action ?? "copy"), { version: selected.version }));
      }} extras={!selected.archived && <Button type="submit" variant="outline" value="archive">归档模板</Button>}>
        {!selected.archived && <Button type="button" variant="outline" onClick={() => setEditing(true)}>编辑模板</Button>}
      </Editor>
      <details><summary>模板版本历史</summary>
        {history?.data?.history.items.map(item => <details key={item.id}>
          <summary>版本 {item.version} · {item.content.subject_template}</summary>
          <p className="whitespace-pre-wrap">{item.content.body_template}</p>
        </details>)}
      </details>
    </div>}
  </section>;
}

function DraftForm({ companyId, templateRevision, saved }: {
  companyId?: string; templateRevision: number; saved: (id: string) => void;
}) {
  const [company, setCompany] = useState(companyId ?? "");
  const [preview, setPreview] = useState<Draft>();
  const profile = useProfile();
  const deepseek = useRead<{ enabled: boolean; key_configured: boolean }>(
    profile?.role === "admin" ? "/deepseek/status" : null,
  );
  const [selectedEvidence, setSelectedEvidence] = useState<string[]>([]);
  const templates = useRead<Page<Template>>("/email-templates?page_size=100", templateRevision);
  const evidence = useRead<{ id: string; url: string; excerpt: string }[]>(company ? "/companies/" + company + "/outreach-evidence" : null);
  return <Editor text="生成并保存草稿" extras={<Button type="submit" variant="outline" value="preview">生成预览</Button>}
    submit={async (values, action) => {
      const { ai_model, ai_thinking, ai_use_evidence, ...draftValues } = values;
      const body = { ...draftValues, contact_id: values.contact_id || null, selected_evidence_ids: selectedEvidence,
        ...(ai_model ? { ai_model, ai_thinking: ai_thinking === "enabled",
          ai_use_evidence: ai_use_evidence === "on" } : {}) };
      const row = await write<Draft>("/outreach-drafts/generate" + (action === "preview" ? "?preview=true" : ""), body);
      if (action === "preview") setPreview(row);
      else saved(row.id);
    }}>
    <CompanyPicker value={companyId} change={id => { setCompany(id); setSelectedEvidence([]); setPreview(undefined); }} />
    <RelatedFields key={company} companyId={company} />
    <Select name="template_id" label="英文开发信模板" empty="请选择模板" required
      options={Object.fromEntries((templates?.data?.items ?? []).map(row => [row.id, row.name]))} />
    <div className="detail-grid">
      <Input name="product_name" label="产品名称" required />
      <Input name="product_category" label="产品类别" />
      <Input name="target_market" label="目标市场" />
      <Input name="sender_name" label="发送方姓名" required />
      <Input name="sender_company" label="发送方公司" required />
      <Select name="tone" label="语气" options={{ professional: "商务", concise: "简洁" }} />
    </div>
    <TextBox name="product_description" label="已确认产品说明" max={2000} />
    {deepseek?.data?.enabled && deepseek.data.key_configured && <>
      <Select name="ai_model" label="草稿生成模型" empty="本地规则模板"
        options={{ "deepseek-flash": "DeepSeek Flash", "deepseek-v4-pro": "DeepSeek V4 Pro" }} />
      <Select name="ai_thinking" label="思考模式" options={{ disabled: "关闭", enabled: "开启" }} />
      <label><input type="checkbox" name="ai_use_evidence" /> 我确认所选企业证据允许发送给 DeepSeek</label>
      <p>选择 DeepSeek 后，生成并保存会发送已填写的产品名称、说明与语气，以及你确认获准的证据摘录。</p>
    </>}
    {company && <details><summary>选择已授权的企业证据</summary>
      {!evidence && <p role="status">正在核对证据用途…</p>}
      {evidence?.error && <p role="alert">{evidence.error}</p>}
      {evidence?.data?.length === 0 && <p>暂无获准用于草稿的企业证据。</p>}
      {evidence?.data?.map(ref => <label key={ref.id} className="block py-1">
        <input type="checkbox" checked={selectedEvidence.includes(ref.id)}
          disabled={selectedEvidence.length >= 8 && !selectedEvidence.includes(ref.id)}
          onChange={event => setSelectedEvidence(ids => event.target.checked ? [...ids, ref.id] : ids.filter(id => id !== ref.id))} />
        {" " + ref.excerpt} · {ref.url}
      </label>)}
    </details>}
    {preview && <section className="panel" aria-label="生成结果预览"><h3>{preview.subject}</h3>
      <p className="whitespace-pre-wrap">{preview.body_text}</p></section>}
  </Editor>;
}

function TaskForm({ companyId, row, saved }: { companyId?: string; row?: Task; saved: (id: string) => void }) {
  const [company, setCompany] = useState(row?.company_id ?? companyId ?? "");
  const assignees = useRead<Page<{ id: string; email: string }>>("/sales-assignees?page_size=100");
  const local = row?.due_at ? new Date(new Date(row.due_at).getTime() - new Date(row.due_at).getTimezoneOffset() * 60000)
    .toISOString().slice(0, 16) : "";
  return <Editor text="保存跟进任务" submit={async values => {
    const { company_id, ...fields } = values;
    const input = { ...fields, due_at: values.due_at ? new Date(String(values.due_at)).toISOString() : null,
      assigned_to: values.assigned_to || null, contact_id: values.contact_id || null, outreach_draft_id: values.outreach_draft_id || null };
    const result = row ? await write<Task>("/follow-up-tasks/" + row.id, { ...input, version: row.version }, "PATCH")
      : await write<Task>("/follow-up-tasks", { ...input, company_id });
    saved(result.id);
  }}>
    {!row && <CompanyPicker value={companyId} change={setCompany} />}
    <RelatedFields key={company} companyId={company} contactId={row?.contact_id} draftId={row?.outreach_draft_id} drafts />
    <Input name="title" label="任务标题" value={row?.title} required />
    <TextBox name="description" label="任务说明" value={row?.description} />
    <div className="detail-grid">
      <Select name="task_type" label="任务类型" options={taskTypes} value={row?.task_type ?? "follow_up"} />
      <Select name="priority" label="优先级" options={{ normal: "普通", high: "高", low: "低" }} value={row?.priority} />
      <Select name="status" label="任务状态" options={{ todo: "待办", in_progress: "进行中" }} value={row?.status} />
      <Input name="due_at" label="到期时间" type="datetime-local" value={local} />
      <Select name="assigned_to" label="负责人" empty="未分配" value={row?.assigned_to}
        options={Object.fromEntries((assignees?.data?.items ?? []).map(person => [person.id, person.email]))} />
    </div>
  </Editor>;
}

export function SalesPage({ section }: { section: Section }) {
  const [companyId, setCompanyId] = useState<string>();
  const [create, setCreate] = useState(false);
  const [templates, setTemplates] = useState(false);
  const [templateRevision, setTemplateRevision] = useState(0);
  const [page, setPage] = useState(1);
  const [filter, setFilter] = useState("");
  const [revision, setRevision] = useState(0);
  const pathname = paths[section];
  useEffect(() => {
    const company = new URLSearchParams(window.location.search).get("company");
    if (company && /^[a-f0-9-]{36}$/i.test(company)) setCompanyId(company);
  }, []);
  const params = new URLSearchParams(filter);
  params.set("page", String(page));
  if (companyId) params.set("company_id", companyId);
  const list = useRead<Page<Contact | Draft | Task>>(pathname + "?" + params, revision);
  const assignees = useRead<Page<{ id: string; email: string }>>(section === "tasks" ? "/sales-assignees?page_size=100" : null);
  const people = Object.fromEntries((assignees?.data?.items ?? []).map(person => [person.id, person.email]));
  function filterRows(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const next = new URLSearchParams();
    new FormData(event.currentTarget).forEach((value, key) => { if (value) next.set(key, String(value)); });
    setPage(1); setFilter(next.toString()); setRevision(value => value + 1);
  }
  function saved(id: string) {
    setCreate(false); setRevision(value => value + 1);
    window.location.assign("/" + section + "/" + id);
  }
  const action = section === "contacts" ? "新增联系人" : section === "emails" ? "生成开发信" : "创建跟进任务";
  return <>
    <PageHeader title={headings[section]} summary={section === "emails" ? "维护英文模板、草稿及审核记录。" : "查看组织内的客户开发记录。"}
      action={<Button onClick={() => setCreate(!create)}>{create ? "关闭表单" : action}</Button>} />
    {section === "emails" && <>
      <Notice>当前为草稿管理模式，尚未连接真实邮件发送服务。</Notice>
      <MailWorkbench companyId={companyId} />
      <Button variant="outline" onClick={() => setTemplates(!templates)}>{templates ? "收起模板管理" : "管理模板"}</Button>
      {templates && <Templates optionsChanged={() => setTemplateRevision(value => value + 1)} />}
    </>}
    {create && <section className="panel my-4" aria-label={action}>
      {section === "contacts" && <ContactForm companyId={companyId} saved={saved} />}
      {section === "emails" && <DraftForm companyId={companyId} templateRevision={templateRevision} saved={saved} />}
      {section === "tasks" && <TaskForm companyId={companyId} saved={saved} />}
    </section>}
    <section className="panel mt-4">
      {section !== "emails" && <form className="grid gap-3 sm:grid-cols-3" onSubmit={filterRows}>
        {!companyId && <CompanyPicker required={false} />}
        {section === "contacts" && <>
          <Input name="q" label="搜索联系人" /><Input name="job_title" label="按职位筛选" />
          <Select name="verification" label="邮箱核验状态" empty="全部状态"
            options={{ unknown: "未知", unverified: "未核验", verified: "已人工核验", invalid: "无效", opted_out: "已退出" }} />
          <label><input type="checkbox" name="archived" value="true" /> 归档联系人</label>
        </>}
        {section === "tasks" && <>
          <Select name="status" label="筛选任务状态" empty="全部状态"
            options={{ todo: "待办", in_progress: "进行中", completed: "已完成", cancelled: "已取消" }} />
          <Select name="assigned_to" label="按负责人筛选" empty="所有成员" options={people} />
          <Select name="sort" label="排序" options={{ due: "到期时间", newest: "最新创建" }} />
          <label><input type="checkbox" name="overdue" value="true" /> 仅已逾期</label>
        </>}
        <Button type="submit" variant="outline">筛选记录</Button>
      </form>}
      {!list && <p role="status">正在读取记录…</p>}
      {list?.error && <div><p role="alert">{list.error}</p>
        <Button variant="outline" onClick={() => setRevision(value => value + 1)}>重试</Button></div>}
      {list?.data?.items.length === 0 && <p>暂无记录。</p>}
      <ul className="activity">{list?.data?.items.map(row => <li key={row.id} className="flex-wrap">
        <Link className="underline" href={"/" + section + "/" + row.id}>
          {"full_name" in row ? row.full_name || "未命名联系人" : "subject" in row ? row.subject : row.title}
        </Link>
        <span>{"full_name" in row ? `${row.job_title || "职位未填写"} · ${labels[row.verification_status]} · ${labels[row.email_eligibility ?? "unknown"]}`
          : `${labels[row.status ?? ""]}${"overdue" in row && row.overdue ? " · 已逾期" : ""}`}
          {"due_at" in row && row.due_at && " · " + new Date(row.due_at).toLocaleString()}
          {"assigned_to" in row && row.assigned_to && " · " + (people[row.assigned_to] ?? row.assigned_to)}</span>
      </li>)}</ul>
      {list?.data && <Pagination page={page} pages={Math.max(1, Math.ceil(list.data.total / list.data.page_size))} move={setPage} />}
    </section>
  </>;
}

type ContactDetail = {
  contact: Contact; email_eligibility: string; phone_eligibility: string;
  preferences: { id: string; channel: string; status: string; basis: string; reason: string; actor_id: string; created_at: string }[];
};
type DraftDetail = {
  draft: Draft; contact_eligibility: string; evidence_current: boolean;
  history: Page<Activity & { revision: { version: number; subject: string; body_text: string } }>;
};

export function SalesDetail({ section, id }: { section: Section; id: string }) {
  const [revision, setRevision] = useState(0);
  const [message, setMessage] = useState("");
  const [historyPage, setHistoryPage] = useState(1);
  const profile = useProfile();
  const endpoint = paths[section] + "/" + id;
  const data = useRead<ContactDetail | DraftDetail | Task>(endpoint + (section === "emails" ? "?page=" + historyPage : ""), revision);
  const item = data?.data;
  const reload = () => { setRevision(value => value + 1); setMessage("已保存"); };
  const title = item ? ("contact" in item ? item.contact.full_name || "未命名联系人"
    : "draft" in item ? item.draft.subject : item.title) : "记录详情";
  const company = item ? ("contact" in item ? item.contact.company_id : "draft" in item ? item.draft.company_id : item.company_id) : null;
  return <>
    <PageHeader title={title} summary={headings[section]} action={<Button asChild variant="outline">
      <Link href={"/" + section}>返回列表</Link>
    </Button>} />
    {company && <Link className="underline" href={"/companies?company=" + company}>查看企业与活动时间线</Link>}
    {!data && <p role="status">正在读取详情…</p>}
    {message && <p role="status">{message}</p>}
    {data?.error && <p role="alert">{data.error}</p>}
    {item && "contact" in item && <section className="panel mt-4 space-y-4" aria-label="联系人详情">
      <div>
        <h2>联系人来源与偏好</h2>
        <p>{item.contact.business_email ?? "暂无商务邮箱"} · {labels[item.contact.verification_status]}</p>
        <p>邮件 · {labels[item.email_eligibility]} / 电话 · {labels[item.phone_eligibility]}</p>
        {!!item.contact.verification_reference && <p>核验依据 · {item.contact.verification_reference}</p>}
      </div>
      {!item.contact.archived && <ContactForm key={item.contact.version} row={item.contact} saved={reload} />}
      {profile?.role === "admin" && !item.contact.archived && <>
        <Editor text="保存联系偏好" submit={async values => {
          await write(endpoint + "/preference", { ...values, version: item.contact.version }); reload();
        }}>
          <h3>联系偏好</h3>
          <Select name="channel" label="联系渠道" options={{ email: "邮件", phone: "电话" }} />
          <Select name="status" label="联系许可" options={{ unknown: "未确定", allowed: "允许", blocked: "禁止", opted_out: "退出" }} />
          <Input name="basis" label="偏好依据" required max={500} /><Input name="reason" label="变更原因" required max={500} />
        </Editor>
        <Editor text="记录邮箱核验" submit={async values => {
          await write(endpoint + "/verification", { ...values, version: item.contact.version }); reload();
        }}>
          <Select name="status" label="人工核验结果" options={{ unverified: "未核验", verified: "已人工核验", invalid: "无效", unknown: "未知" }} />
          <Input name="reference" label="核验方法与记录" max={500} />
        </Editor>
        <Editor text="归档联系人" submit={async () => { await write(endpoint + "/archive", { version: item.contact.version }); reload(); }}><span /></Editor>
      </>}
      {profile?.role === "admin" && item.contact.archived && <Editor text="确认匿名化" submit={async () => {
        await write(endpoint + "/anonymize", { version: item.contact.version }); reload();
      }}><label><input type="checkbox" required /> 清除联系人当前身份和渠道信息</label></Editor>}
      <details><summary>联系偏好历史</summary><ul className="activity">{item.preferences.map(row => <li key={row.id}>
        {row.channel} · {labels[row.status]} · {row.basis} · {row.reason} · {row.actor_id} · {new Date(row.created_at).toLocaleString()}
      </li>)}</ul></details>
      <ContactLinks id={id} />
    </section>}
    {item && "draft" in item && <section className="panel mt-4 space-y-4" aria-label="草稿详情与审批状态">
      <Notice>当前为草稿管理模式，尚未连接真实邮件发送服务。</Notice>
      <p>{labels[item.draft.status ?? "draft"]} · 规则生成 · 模板版本 {item.draft.template_version}</p>
      <p>联系资格 · {labels[item.contact_eligibility]} · {item.evidence_current ? "证据校验通过" : "引用已失效，请重新生成"}</p>
      <p>待补充 · {item.draft.missing_information.join("、") || "无"}</p>
      <ul>{item.draft.evidence_references.map(ref => <li key={ref.id}>{ref.id} · {ref.url}</li>)}</ul>
      {item.draft.status !== "archived" ? <Editor key={item.draft.version} text="保存草稿修改" submit={async values => {
        await write(endpoint, { ...values, version: item.draft.version }, "PATCH"); reload();
      }}>
        <Input name="subject" label="邮件主题" value={item.draft.subject} required max={240} />
        <TextBox name="body_text" label="邮件正文" value={item.draft.body_text} required />
      </Editor> : <p className="whitespace-pre-wrap">{item.draft.body_text}</p>}
      <Button variant="outline" disabled={!item.evidence_current} onClick={() => {
        navigator.clipboard.writeText(item.draft.subject + "\n\n" + item.draft.body_text).then(
          () => setMessage("已复制草稿"), () => setMessage("无法读取剪贴板权限"),
        );
      }}>复制已保存草稿</Button>
      {item.draft.status !== "archived" && <Editor
        text={item.draft.status === "needs_review" && profile?.role === "admin" ? "审核通过" : "提交审核"}
        submit={async (values, action) => {
          const fallback = item.draft.status === "needs_review" && profile?.role === "admin" ? "approve" : "submit-review";
          await write(endpoint + "/" + (action ?? fallback), { ...values, version: item.draft.version }); reload();
        }}
        extras={profile?.role === "admin" && <>
          {item.draft.status === "needs_review" && <Button type="submit" variant="outline" value="return">退回修改</Button>}
          <Button type="submit" variant="outline" value="archive">归档草稿</Button>
        </>}>
        <Input name="note" label="审核备注" max={500} />
      </Editor>}
      <h3>草稿版本与审核记录</h3>
      {item.history.items.map(row => <details key={row.id}><summary>
        v{row.revision.version} · {labels[row.activity_type]} · {new Date(row.activity_at).toLocaleString()} · {row.created_by} · {row.description}
      </summary><p>{row.revision.subject}</p><p className="whitespace-pre-wrap">{row.revision.body_text}</p></details>)}
      <Pagination page={historyPage} pages={Math.max(1, Math.ceil(item.history.total / item.history.page_size))} move={setHistoryPage} />
    </section>}
    {item && "title" in item && <section className="panel mt-4 space-y-4" aria-label="任务详情">
      <p>{labels[item.status ?? ""]} {item.due_at && " · " + new Date(item.due_at).toLocaleString()}</p>
      {!["completed", "cancelled"].includes(item.status ?? "") ? <>
        <TaskForm key={item.version} row={item} saved={reload} />
        <Editor text="标记完成" extras={<Button type="submit" variant="outline" value="cancel">取消任务</Button>}
          submit={async (_values, action) => { await write(endpoint + "/" + (action ?? "complete"), { version: item.version }); reload(); }}><span /></Editor>
      </> : <p className="whitespace-pre-wrap">{item.description}</p>}
    </section>}
  </>;
}

function ContactLinks({ id }: { id: string }) {
  const drafts = useRead<Page<Draft>>("/outreach-drafts?contact_id=" + id);
  const tasks = useRead<Page<Task>>("/follow-up-tasks?contact_id=" + id);
  return <div className="detail-grid">
    <div><h3>相关草稿</h3>
      {drafts?.data?.items.map(row => <p key={row.id}><Link className="underline" href={"/emails/" + row.id}>{row.subject}</Link></p>)}
      {drafts?.data?.items.length === 0 && <p>暂无草稿。</p>}
    </div>
    <div><h3>跟进任务</h3>
      {tasks?.data?.items.map(row => <p key={row.id}><Link className="underline" href={"/tasks/" + row.id}>{row.title}</Link></p>)}
      {tasks?.data?.items.length === 0 && <p>暂无任务。</p>}
    </div>
  </div>;
}

export function CompanySales({ companyId }: { companyId: string }) {
  const [page, setPage] = useState(1);
  const [revision, setRevision] = useState(0);
  const [showActivity, setShowActivity] = useState(false);
  const timeline = useRead<Page<Activity>>("/companies/" + companyId + "/activities?page=" + page, revision);
  const contacts = useRead<Page<Contact>>("/contacts?page_size=5&company_id=" + companyId);
  const drafts = useRead<Page<Draft>>("/outreach-drafts?page_size=5&company_id=" + companyId);
  const tasks = useRead<Page<Task>>("/follow-up-tasks?page_size=5&company_id=" + companyId);
  return <section aria-label="客户开发时间线" className="mt-6 space-y-4 border-t pt-4">
    <div className="detail-grid">
      <div><Link className="underline" href={"/contacts?company=" + companyId}>企业联系人</Link>
        {contacts?.data?.items.map(row => <p key={row.id}><Link href={"/contacts/" + row.id}>
          {row.full_name || "未命名联系人"} · {row.job_title || "未知职位"} · {labels[row.verification_status]} · {labels[row.email_eligibility ?? "unknown"]}
        </Link></p>)}</div>
      <div><Link className="underline" href={"/emails?company=" + companyId}>企业开发信</Link>
        {drafts?.data?.items.map(row => <p key={row.id}><Link href={"/emails/" + row.id}>
          {row.subject} · {labels[row.status ?? ""]}
        </Link></p>)}</div>
      <div><Link className="underline" href={"/tasks?company=" + companyId}>企业跟进任务</Link>
        {tasks?.data?.items.map(row => <p key={row.id}><Link href={"/tasks/" + row.id}>
          {row.title} · {labels[row.status ?? ""]}{row.overdue ? " · 已逾期" : ""}
        </Link></p>)}</div>
    </div>
    <h3>客户开发时间线</h3>
    <Button variant="outline" onClick={() => setShowActivity(!showActivity)}>{showActivity ? "收起记录表单" : "添加沟通记录"}</Button>
    {showActivity && <Editor text="保存人工记录" submit={async values => {
      await write("/companies/" + companyId + "/activities", {
        ...values, contact_id: values.contact_id || null, related_draft_id: values.related_draft_id || null,
        activity_at: values.activity_at ? new Date(String(values.activity_at)).toISOString() : null,
      });
      setPage(1); setRevision(value => value + 1); setShowActivity(false);
    }}>
      <Select name="activity_type" label="活动类型" options={{
        note: "沟通备注", external_contact: "外部渠道联络", reply_recorded: "记录客户回复",
        materials_prepared: "准备产品资料", meeting: "会议", follow_up_later: "稍后跟进",
      }} />
      <RelatedFields companyId={companyId} />
      <Input name="activity_at" label="实际活动时间" type="datetime-local" />
      <TextBox name="description" label="活动说明" required />
    </Editor>}
    {timeline?.error && <p role="alert">{timeline.error}</p>}
    {!timeline && <p role="status">正在读取时间线…</p>}
    {timeline?.data?.items.length === 0 && <p>暂无活动。</p>}
    <ul className="activity">{timeline?.data?.items.map(row => <li key={row.id} className="flex-wrap">
      <span>{labels[row.activity_type] ?? row.activity_type.replace(/^mail_/, "邮件 · ")} · {row.description}</span>
      <span>{row.source_type === "manual" ? "人工记录" : row.source_type === "mock" ? "Mock 邮件事件" : "系统记录"} · {new Date(row.activity_at).toLocaleString()}</span>
    </li>)}</ul>
    {timeline?.data && <Pagination page={page} pages={Math.max(1, Math.ceil(timeline.data.total / timeline.data.page_size))} move={setPage} />}
  </section>;
}
