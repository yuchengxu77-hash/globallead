"use client";

import { useEffect, useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { useCopy } from "@/lib/preferences";
import { Button } from "./ui/button";
import { useProfile } from "./workspace";

type Plan = { id: string; name: string; version: number; terms: {
  display_price_cents: number; features: string[]; limits: Record<string, number | null>;
} };
type Subscription = { status: string; version: number; renew: boolean };
type Org = { organization: { id: string; name: string }; plan: Plan | null; subscription: Subscription | null;
  access: string; platform_admin: boolean };
type Member = { id: string; email: string; role: string; active: boolean; joined_at: string };
type Invitation = { id: string; email: string; status: string; expires_at: string };
type Audit = { id: string; action: string; created_at: string; details: { billing?: { status: string } } };
type Page<T> = { items: T[]; total: number };
type Usage = { period_start: string; period_end: string; metrics: Record<string, {
  used: number; reserved: number; limit: number | null; remaining: number | null;
}> };
const metricLabels: Record<string, string> = {
  search_jobs: "搜索任务", search_queries: "搜索查询", ai_analyses: "AI 模拟分析",
  mock_mail_plans: "模拟邮件计划", companies: "企业", contacts: "联系人", seats: "成员席位",
};

const write = <T,>(path: string, data?: object, method = "POST") =>
  api<T>(path, { method, body: data ? JSON.stringify(data) : undefined });

export function SaaSSettings() {
  const t = useCopy();
  const profile = useProfile();
  const isAdmin = profile?.role === "admin";
  const [data, setData] = useState<{ org: Org; plans: Plan[]; usage: Usage }>();
  const [team, setTeam] = useState<{ members: Member[]; invitations: Invitation[]; audit: Audit[] }>();
  const [revision, setRevision] = useState(0);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState(false);
  const [overview, setOverview] = useState<{
    organization_count: number; subscription_statuses: Record<string, number>;
    usage: Record<string, { used: number; reserved: number }>; failures: Record<string, number>;
    acquisition_statuses: Record<string, number>; live_billing_enabled: boolean;
  }>();
  const [platformOrgs, setPlatformOrgs] = useState<{ id: string; name: string }[]>([]);
  const [platformAudit, setPlatformAudit] = useState<Audit[]>([]);
  const [selection, setSelection] = useState<Org & { usage: Usage }>();

  useEffect(() => {
    const controller = new AbortController();
    const options = { signal: controller.signal };
    Promise.all([api<Org>("/organizations/current", options), api<Plan[]>("/plans", options), api<Usage>("/usage/current", options)])
      .then(([org, plans, usage]) => { if (!controller.signal.aborted) setData({ org, plans, usage }); },
        () => { if (!controller.signal.aborted) setError("无法读取组织设置"); });
    if (isAdmin) {
      Promise.all([api<Page<Member>>("/organizations/current/members", options),
        api<Page<Invitation>>("/organization-invitations", options), api<Page<Audit>>("/subscriptions/current/history", options)])
        .then(([members, invitations, audit]) => {
          if (!controller.signal.aborted) setTeam({ members: members.items, invitations: invitations.items, audit: audit.items });
        }, () => { if (!controller.signal.aborted) setError("无法读取团队设置"); });
    }
    return () => controller.abort();
  }, [isAdmin, revision]);

  async function run(operation: () => Promise<void>) {
    if (busy) return;
    setBusy(true); setError(""); setNotice("");
    try {
      await operation();
      setRevision(value => value + 1);
    } catch (ex) {
      setError(ex instanceof Error ? ex.message : "操作失败");
    } finally { setBusy(false); }
  }

  function submit(event: FormEvent<HTMLFormElement>, action: (form: FormData) => Promise<void>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    void run(() => action(form));
  }

  return <section className="panel my-4 space-y-4" aria-label="组织与订阅">
    <h2>组织与订阅</h2>
    <p>当前为测试订阅，未启用真实支付。</p>
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    {!data && !error && <p role="status">正在加载组织设置…</p>}
    {data && <>
      <p>{data.org.organization.name} · {data.org.plan?.name ?? "旧组织权益"} · {data.org.access}
        {data.org.subscription && !data.org.subscription.renew ? " · 已取消续订" : ""}</p>
      {isAdmin && <form className="flex flex-wrap gap-2" onSubmit={event => submit(event, async values => {
        await write("/organizations/current", { name: values.get("name") }, "PATCH"); setNotice("组织名称已保存");
      })}>
        <label>组织名称<input className="field" name="name" defaultValue={data.org.organization.name} required maxLength={160} /></label>
        <Button disabled={busy}>保存组织名称</Button>
      </form>}
      <h3>套餐</h3>
      <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">{data.plans.map(plan => <details key={plan.id} className="rounded border p-3">
        <summary>{plan.name} · v{plan.version}</summary>
        <p>模拟价格 USD {(plan.terms.display_price_cents / 100).toFixed(2)}</p>
        <dl>{Object.entries(plan.terms.limits).map(([metric, limit]) =>
          <div key={metric} className="flex justify-between gap-2"><dt>{metricLabels[metric]}</dt><dd>{limit ?? "不限"}</dd></div>)}</dl>
      </details>)}</div>
      {isAdmin && <form className="grid gap-2 sm:grid-cols-3" onSubmit={event => submit(event, async values => {
        const action = String(values.get("action"));
        await write("/subscriptions/mock", { action, operation_id: crypto.randomUUID(),
          version: data.org.subscription?.version ?? 0, plan_id: action === "cancel" ? null : values.get("plan"),
          reason: values.get("reason") });
        setNotice("模拟订阅已更新");
      })}>
        <label>目标套餐<select className="field" name="plan" aria-label="目标套餐">
          {data.plans.map(plan => <option value={plan.id} key={plan.id}>{plan.name}</option>)}
        </select></label>
        <label>订阅操作<select className="field" name="action" aria-label="订阅操作"
          key={data.org.subscription ? "change" : "create"} defaultValue={data.org.subscription ? "change_plan" : "activate"}>
          <option value="activate">模拟激活</option><option value="trial">创建试用</option>
          <option value="change_plan">切换套餐</option><option value="cancel">取消续订</option>
        </select></label>
        <label>订阅操作原因<input className="field" name="reason" required maxLength={160} /></label>
        <Button disabled={busy}>保存模拟订阅</Button>
      </form>}
      <h3>本期用量</h3>
      <p>{data.usage.period_start.slice(0, 10)} 至 {data.usage.period_end.slice(0, 10)} UTC</p>
      <ul className="activity" aria-label="套餐用量">{Object.entries(data.usage.metrics).map(([metric, value]) =>
        <li key={metric}><span>{metricLabels[metric]}</span><span>已用 {value.used} · 预留 {value.reserved} · 上限 {value.limit ?? "不限"}
          {" · 剩余 " + (value.remaining ?? "不限")}</span></li>)}</ul>
      {isAdmin && team && <>
        <h3>成员与邀请</h3>
        <ul className="activity">{team.members.map(member => <li key={member.id}>
          <span>{member.email} · {member.role} · {member.active ? "启用" : "停用"}</span>
          {member.id !== profile?.id && <div className="flex gap-2">
            <Button variant="outline" disabled={busy} onClick={() => void run(async () => {
              await write("/organizations/current/members/" + member.id, { active: !member.active, role: member.role }, "PATCH");
            })}>{member.active ? "停用" : "恢复"}</Button>
            <Button variant="outline" disabled={busy} onClick={() => void run(async () => {
              await write("/organizations/current/members/" + member.id,
                { active: member.active, role: member.role === "admin" ? "member" : "admin" }, "PATCH");
            })}>{member.role === "admin" ? "设为成员" : "设为管理员"}</Button>
          </div>}
        </li>)}</ul>
        <form className="flex flex-wrap gap-2" onSubmit={event => submit(event, async values => {
          const result = await write<{ token: string }>("/organization-invitations", { email: values.get("email") });
          setToken(result.token); setNotice("邀请已创建");
        })}>
          <label>受邀邮箱<input className="field" name="email" type="email" required /></label>
          <Button disabled={busy}>创建邀请</Button>
        </form>
        {token && <div><p>一次性邀请令牌</p><code className="break-all">{token}</code>
          <Button variant="outline" onClick={() => setToken("")}>隐藏令牌</Button></div>}
        <ul className="activity">{team.invitations.map(item => <li key={item.id}>
          <span>{item.email} · {item.status} · {new Date(item.expires_at).toLocaleString()}</span>
          {item.status === "pending" && <Button variant="outline" disabled={busy} onClick={() => void run(async () => {
            await write("/organization-invitations/" + item.id + "/revoke"); setNotice("邀请已撤销");
          })}>撤销邀请</Button>}
        </li>)}</ul>
        <h3>订阅与管理审计</h3>
        <ul className="activity">{team.audit.map(row => <li key={row.id}>{row.action} · {row.details.billing?.status ?? ""}
          {" · " + new Date(row.created_at).toLocaleString()}</li>)}</ul>
      </>}
      {data.org.platform_admin && <section aria-label={t("平台运营", "Platform operations")} className="space-y-3 border-t pt-3">
        <h3>{t("平台运营", "Platform operations")}</h3>
        <Button variant="outline" disabled={busy} onClick={() => void run(async () => {
          const [stats, orgs, logs] = await Promise.all([api<NonNullable<typeof overview>>("/platform-admin/overview"),
            api<Page<{ id: string; name: string }>>("/platform-admin/organizations"),
            api<Page<Audit>>("/platform-admin/audit-logs")]);
          setOverview(stats); setPlatformOrgs(orgs.items); setPlatformAudit(logs.items);
        })}>{busy ? t("正在处理…", "Working…") : t("读取运营概览", "Load platform overview")}</Button>
        {overview && <p>组织 {overview.organization_count} · {Object.entries(overview.subscription_statuses).map(([status, count]) =>
          status + " " + count).join(" · ")}</p>}
        {overview && <ul className="activity">{Object.entries(overview.usage).map(([metric, value]) =>
          <li key={metric}>{metricLabels[metric]} · 已用 {value.used} · 预留 {value.reserved}</li>)}
          <li>搜索失败 {overview.failures.search} · 模拟邮件失败或未知 {overview.failures.mock_mail}</li>
        </ul>}
        {overview && <div>
          <h4>{t("当期联网获客任务", "Online acquisition this period")}</h4>
          <ul className="activity">
            <li>{t("排队或执行中", "Queued or running")} {(overview.acquisition_statuses.queued ?? 0) + (overview.acquisition_statuses.running ?? 0)}</li>
            <li>{t("待审核", "Awaiting review")} {overview.acquisition_statuses.needs_review ?? 0}</li>
            <li>{t("执行受阻", "Blocked")} {overview.acquisition_statuses.blocked ?? 0}</li>
          </ul>
          {!overview.live_billing_enabled && <p>{t("内测期间使用模拟计费。", "This pilot uses simulated billing.")}</p>}
        </div>}
        <ul className="activity">{platformOrgs.map(org => <li key={org.id}>{org.name}
          <Button variant="outline" disabled={busy} onClick={() => void run(async () => {
            setSelection(await api<Org & { usage: Usage }>("/platform-admin/organizations/" + org.id));
          })}>查看组织额度</Button>
        </li>)}</ul>
        {selection && <div><h4>{selection.organization.name} · {selection.access}</h4>
          <ul>{Object.entries(selection.usage.metrics).map(([key, metric]) =>
            <li key={key}>{metricLabels[key]} · {metric.used}/{metric.limit ?? "不限"}</li>)}</ul>
          <form className="grid gap-2 sm:grid-cols-3" onSubmit={event => submit(event, async values => {
            const path = "/platform-admin/organizations/" + selection.organization.id;
            const action = values.get("operator_action");
            await write(path + "/subscription", { operation_id: crypto.randomUUID(),
              version: selection.subscription?.version ?? 0, action, reason: values.get("operator_reason"),
              plan_id: ["activate", "trial", "change_plan"].includes(String(action)) ? values.get("operator_plan") : null });
            setSelection(await api<Org & { usage: Usage }>(path));
            setPlatformAudit((await api<Page<Audit>>("/platform-admin/audit-logs")).items);
            setNotice("已记录平台操作");
          })}>
            <label>平台订阅操作<select className="field" name="operator_action">
              <option value="activate">激活</option><option value="change_plan">切换套餐</option>
              <option value="trial">试用</option><option value="grace">宽限期</option>
              <option value="suspend">暂停</option><option value="resume">恢复</option>
              <option value="expire">到期</option><option value="payment_failed">模拟支付失败</option>
              <option value="refund">记录模拟退款</option>
            </select></label>
            <label>平台目标套餐<select className="field" name="operator_plan">
              {data.plans.map(plan => <option key={plan.id} value={plan.id}>{plan.name}</option>)}
            </select></label>
            <label>平台操作原因<input className="field" name="operator_reason" required maxLength={160} /></label>
            <Button disabled={busy}>执行模拟运营操作</Button>
          </form>
          <form className="grid gap-2 sm:grid-cols-3" onSubmit={event => submit(event, async values => {
            const path = "/platform-admin/organizations/" + selection.organization.id;
            await write(path + "/quota-adjustments", { operation_id: crypto.randomUUID(), metric: values.get("metric"),
              delta: Number(values.get("delta")), reason: values.get("adjustment_reason") });
            setSelection(await api<Org & { usage: Usage }>(path));
            setPlatformAudit((await api<Page<Audit>>("/platform-admin/audit-logs")).items);
            setNotice("已记录额度调整");
          })}>
            <label>调整额度<select className="field" name="metric">
              {Object.entries(metricLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
            </select></label>
            <label>调整数量<input className="field" type="number" name="delta" min={-10000} max={10000} required /></label>
            <label>调整原因<input className="field" name="adjustment_reason" required maxLength={160} /></label>
            <Button disabled={busy}>保存当期额度调整</Button>
          </form>
        </div>}
        {overview && <><h4>最近的平台审计</h4><ul className="activity">{platformAudit.map(row =>
          <li key={row.id}>{row.action} · {new Date(row.created_at).toLocaleString()}</li>)}</ul></>}
      </section>}
    </>}
  </section>;
}
