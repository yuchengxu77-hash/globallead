"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { Button } from "./ui/button";
import { Pagination } from "./page-ui";
import { useProfile } from "./workspace";

type Account = { id: string; address: string; display_name: string; connection_status: string; last_sync_at?: string };
type Draft = { id: string; subject: string; status: string; version: number };
type Job = {
  id: string; status: string; draft_id: string; draft_version: number; company_id: string; account_id: string;
  contact_id: string; scheduled_at: string; delivery_status: string; reply_status: string; message_id?: string;
  error_code?: string; followup_task_id?: string; privacy_review?: boolean;
};
type Event = { id: string; kind: string; source_type: string; event_at: string };
type Page<T> = { items: T[]; total: number; page_size: number };
type Summary = { plans: number; statuses: Record<string, number>; mock_events: Record<string, number>;
  linked_tasks: Record<string, number>; test_events: boolean };
type Rule = { enabled: boolean; interval_days: number; pause_on_reply: boolean; review_bounce: boolean };
const labels: Record<string, string> = {
  draft_not_approved: "草稿尚未审核", recipient_requires_reapproval: "接收人需重新审核",
  contact_suppressed: "禁止联系", contact_unverified: "邮箱未核验", contact_permission_unknown: "联系许可待验证",
  scheduled: "已计划", queued: "已排队", validating: "资格复验", submitting: "提交中",
  provider_accepted: "模拟供应商已接受", submission_failed: "明确未提交", outcome_unknown: "结果未知",
  cancelled: "已取消", blocked: "资格阻止", not_confirmed: "投递未确认", delivered: "模拟投递",
  replied: "模拟回复", bounced: "模拟退信", opted_out: "模拟退出", no_reply: "暂无模拟回复",
  mock: "测试账户已连接", disconnected: "已断开", reviewed_unknown: "已记录人工复核",
};
function write(path: string, data?: object, method = "POST") {
  return api(path, { method, body: data ? JSON.stringify(data) : undefined });
}

export function MailWorkbench({ companyId }: { companyId?: string }) {
  const admin = useProfile()?.role === "admin";
  const [data, setData] = useState<{ accounts: Account[]; drafts: Draft[]; jobs: Page<Job>; summary: Summary; rule: Rule }>();
  const [selected, setSelected] = useState<string>();
  const [detail, setDetail] = useState<{ job: Job; events: Event[] }>();
  const [page, setPage] = useState(1);
  const [revision, setRevision] = useState(0);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const operation = useRef<{ input: string; id: string } | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    const options = { signal: controller.signal };
    const queue = companyId ? "/companies/" + companyId + "/email-conversations" : "/email-send-jobs";
    Promise.all([
      api<Page<Account>>("/email-accounts?page_size=100", options),
      api<Page<Draft>>("/outreach-drafts?page_size=100" + (companyId ? "&company_id=" + companyId : ""), options),
      api<Page<Job>>(queue + "?page=" + page, options),
      api<Summary>("/email-activity-summary", options),
      api<Rule>("/followup-automation-rules", options),
    ]).then(([accounts, drafts, jobs, summary, rule]) => {
      if (!controller.signal.aborted) setData({ accounts: accounts.items, drafts: drafts.items, jobs, summary, rule });
    }, () => { if (!controller.signal.aborted) setError("无法读取模拟邮件工作台。"); });
    return () => controller.abort();
  }, [companyId, page, revision]);

  useEffect(() => {
    if (!data?.jobs.items.some(row => ["scheduled", "queued", "submitting"].includes(row.status))) return;
    const timer = setTimeout(() => setRevision(value => value + 1), 4000);
    return () => clearTimeout(timer);
  }, [data, revision]);

  useEffect(() => {
    if (!selected) return;
    const controller = new AbortController();
    const options = { signal: controller.signal };
    const path = "/email-send-jobs/" + selected;
    Promise.all([api<Job>(path, options), api<Page<Event>>(path + "/events", options)]).then(([job, events]) => {
      if (!controller.signal.aborted) setDetail({ job, events: events.items });
    }, () => { if (!controller.signal.aborted) setError("无法读取模拟事件。"); });
    return () => controller.abort();
  }, [selected, revision]);

  async function action(run: () => Promise<string>) {
    if (busy) return;
    setBusy(true); setError(""); setMessage("");
    try {
      setMessage(await run()); setRevision(value => value + 1);
    } catch (problem) {
      const reason = problem instanceof Error ? problem.message : "操作失败";
      setError(labels[reason] ?? reason);
    } finally { setBusy(false); }
  }

  function plan(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    const draft = data?.drafts.find(row => row.id === form.get("draft_id"));
    if (!draft) return;
    const date = String(form.get("scheduled_at") ?? "");
    const input = { draft_id: draft.id, draft_version: draft.version, account_id: form.get("account_id"),
      scheduled_at: date ? new Date(date).toISOString() : null };
    const serialized = JSON.stringify(input);
    if (operation.current?.input !== serialized) operation.current = { input: serialized, id: crypto.randomUUID() };
    const payload = { ...input, operation_id: operation.current.id };
    const preview = (e.nativeEvent as SubmitEvent).submitter?.getAttribute("value") === "preview";
    void action(async () => {
      if (preview) {
        const result = await write("/email-send-jobs/preview", payload) as { eligible: boolean; reason: string };
        return result.eligible ? "模拟发送资格检查通过" : "资格阻止 · " + (labels[result.reason] ?? result.reason);
      }
      await write("/email-send-jobs", payload);
      return "已创建模拟发送计划";
    });
  }

  const job = detail?.job;
  return <section className="panel mt-4 space-y-4" aria-label="模拟邮件工作台">
    <h2>模拟邮件工作台</h2>
    <p>真实邮箱连接、同步和发送均已关闭。队列及事件均标记为模拟。</p>
    {!data && !error && <p role="status">正在读取工作台…</p>}
    {error && <p role="alert">{error} <Button variant="outline" onClick={() => { setError(""); setRevision(value => value + 1); }}>刷新</Button></p>}
    {message && <p role="status">{message}</p>}
    {data && <>
      <p>计划 {data.summary.plans} · 取消 {data.summary.statuses.cancelled ?? 0} · 阻止 {data.summary.statuses.blocked ?? 0}
        {" · 模拟提交 " + (data.summary.mock_events.submitting ?? 0) + " · 模拟接受 " + (data.summary.mock_events.provider_accepted ?? 0)}
        {" · 模拟退信 " + (data.summary.mock_events.bounced ?? 0) + " · 模拟回复 " + (data.summary.mock_events.replied ?? 0)}
        {" · 未知 " + (data.summary.statuses.outcome_unknown ?? 0) + " · 完成跟进 " + (data.summary.linked_tasks.completed ?? 0)}</p>
      {!companyId && <details><summary>测试账户与跟进设置</summary>
        <ul className="activity">{data.accounts.map(account => <li key={account.id} className="flex-wrap">
          <span>{account.display_name} · {account.address} · {labels[account.connection_status]} · {account.last_sync_at ? new Date(account.last_sync_at).toLocaleString() : "尚无模拟同步"}</span>
          {admin && account.connection_status === "mock" && <Button variant="outline" disabled={busy}
            onClick={() => void action(async () => {
              await write("/email-accounts/" + account.id + "/disconnect"); return "已断开测试账户";
            })}>断开测试账户</Button>}
        </li>)}</ul>
        {admin && <>
          <form className="grid gap-2 sm:grid-cols-3" onSubmit={e => {
            e.preventDefault();
            const fields = Object.fromEntries(new FormData(e.currentTarget));
            void action(async () => { await write("/email-accounts/mock", fields); return "已创建测试账户"; });
          }}>
            <label>测试账户名称<input className="field" name="display_name" maxLength={100} required /></label>
            <label>模拟地址<input className="field" name="address" type="email" placeholder="qa@mock.invalid" required /></label>
            <Button disabled={busy}>创建测试账户</Button>
          </form>
          <form className="mt-3 grid gap-2" onSubmit={e => {
            e.preventDefault();
            const fields = new FormData(e.currentTarget);
            void action(async () => {
              await write("/followup-automation-rules", { enabled: fields.has("enabled"), interval_days: Number(fields.get("days")),
                pause_on_reply: fields.has("reply"), review_bounce: fields.has("bounce") }, "PUT");
              return "已保存跟进设置";
            });
          }}>
            <label><input type="checkbox" name="enabled" defaultChecked={data.rule.enabled} /> 自动创建应用内跟进</label>
            <label>跟进天数<input className="field" name="days" type="number" min={1} max={90} required defaultValue={data.rule.interval_days} /></label>
            <label><input type="checkbox" name="reply" defaultChecked={data.rule.pause_on_reply} /> 回复后停止提醒</label>
            <label><input type="checkbox" name="bounce" defaultChecked={data.rule.review_bounce} /> 退信后创建核查任务</label>
            <Button disabled={busy}>保存跟进规则</Button>
          </form>
        </>}
      </details>}
      {admin && <form className="grid gap-2 sm:grid-cols-3" onSubmit={plan}>
        <label>发送草稿<select className="field" aria-label="发送草稿" name="draft_id" required defaultValue="">
          <option value="">请选择已审核草稿</option>
          {data.drafts.filter(row => row.status === "approved").map(row => <option key={row.id} value={row.id}>{row.subject}</option>)}
        </select></label>
        <label>发件测试账户<select className="field" aria-label="发件测试账户" name="account_id" required defaultValue="">
          <option value="">请选择测试账户</option>
          {data.accounts.filter(row => row.connection_status === "mock").map(row => <option key={row.id} value={row.id}>{row.address}</option>)}
        </select></label>
        <label>计划时间<input className="field" name="scheduled_at" type="datetime-local" /></label>
        <Button value="preview" variant="outline" disabled={busy}>检查模拟发送资格</Button>
        <Button disabled={busy}>创建模拟发送计划</Button>
      </form>}
      <h3>邮件发送队列</h3>
      {data.jobs.items.length === 0 && <p>暂无模拟计划。</p>}
      <ul className="activity">{data.jobs.items.map(row => <li key={row.id} className="flex-wrap">
        <div><Link className="underline" href={"/emails/" + row.draft_id}>
          {data.drafts.find(draft => draft.id === row.draft_id)?.subject ?? "查看草稿"}</Link>
          {" · v" + row.draft_version + " · " + (labels[row.status] ?? row.status) + " · " + new Date(row.scheduled_at).toLocaleString()}
          <p><Link href={"/companies?company=" + row.company_id}>企业</Link> · <Link href={"/contacts/" + row.contact_id}>联系人</Link>
            {" · " + (data.accounts.find(account => account.id === row.account_id)?.address ?? "测试账户")}</p></div>
        <Button variant="outline" onClick={() => { if (selected !== row.id) setDetail(undefined); setSelected(row.id); setRevision(value => value + 1); }}>查看模拟事件</Button>
      </li>)}</ul>
      <Pagination page={page} pages={Math.max(1, Math.ceil(data.jobs.total / data.jobs.page_size))} move={setPage} />
    </>}
    {job && <section className="space-y-2 border-t pt-3" aria-label="邮件事件详情">
      <p>{labels[job.status]} · {labels[job.delivery_status]} · {labels[job.reply_status]} {job.error_code && " · " + (labels[job.error_code] ?? job.error_code)}</p>
      {job.privacy_review && <p>历史文本待人工隐私复核。</p>}
      {job.followup_task_id && <Link className="underline" href={"/tasks/" + job.followup_task_id}>查看自动跟进任务</Link>}
      <ul className="activity">{detail.events.map(event => <li key={event.id}>
        <span>{event.source_type === "mock" ? "Mock" : "系统"} · {labels[event.kind] ?? event.kind}</span>
        <span>{new Date(event.event_at).toLocaleString()}</span>
      </li>)}</ul>
      {admin && ["scheduled", "queued", "outcome_unknown"].includes(job.status) && <Button variant="outline" disabled={busy}
        onClick={() => void action(async () => {
          const unknown = job.status === "outcome_unknown";
          await write("/email-send-jobs/" + job.id + (unknown ? "/acknowledge-unknown" : "/cancel"));
          return unknown ? "已记录复核，结果仍为未知" : "已取消模拟计划";
        })}>{job.status === "outcome_unknown" ? "记录未知结果复核" : "取消模拟计划"}</Button>}
      {admin && data?.summary.test_events && job.message_id && <div className="flex flex-wrap gap-2">
        {["delivered", "replied", "bounced", "opted_out"].map(kind => <Button key={kind} variant="outline" disabled={busy}
          onClick={() => void action(async () => {
            await write("/email-send-jobs/" + job.id + "/mock-events", { kind, message_id: job.message_id });
            return "已记录" + labels[kind];
          })}>{labels[kind]}</Button>)}
      </div>}
    </section>}
  </section>;
}
