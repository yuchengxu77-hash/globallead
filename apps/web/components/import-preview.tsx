"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { Button } from "./ui/button";

type Preview = {
  fixture: boolean; eligible: boolean; reasons: string[]; website: string; preview_hash: string;
  company_id: string | null; source_permission: string;
  fields: { name: string; domain: string; country: string } | null;
  evidence: { id: string; field: string; status: string; excerpt: string; url: string }[];
  duplicates: { id: string; name: string; domain: string | null }[];
  history: { operation_id: string; actor_id: string; created_at: string; record: { action: string } } | null;
};
const reasons: Record<string, string> = {
  fixture_only: "模拟候选禁止写入正式企业库", source_unapproved_or_expired: "来源未获许可或许可证据已过期",
  review_required: "需要确认官网候选", required_evidence_missing: "缺少可用于入库的企业名称或域名",
  permission_required: "仅组织管理员可入库", already_imported: "已有企业库关联",
};
const fields: Record<string, string> = {
  company_name_observed: "名称", location_statement_observed: "所在地自述",
  business_description_observed: "主营业务", product_category_observed: "产品",
  service_category_observed: "服务", business_activity_observed: "经营类型自述",
};

export function ImportPreview({ path, revision, onSaved }: { path: string; revision: number; onSaved: () => void }) {
  const [data, setData] = useState<Preview>();
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [saving, setSaving] = useState(false);
  const [link, setLink] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const operation = useRef<{ intent: string; id: string } | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    api<Preview>(path + "/import-preview", { signal: controller.signal }).then(
      value => {
        if (!controller.signal.aborted) {
          setData(value); setError(""); setConfirmed(false); setLink("");
        }
      },
      () => { if (!controller.signal.aborted) setError("无法读取入库预览。"); },
    );
    return () => controller.abort();
  }, [path, revision, attempt]);

  async function save() {
    if (!data?.eligible || !confirmed || saving) return;
    const intent = data.preview_hash + ":" + link;
    if (operation.current?.intent !== intent) operation.current = { intent, id: crypto.randomUUID() };
    setSaving(true);
    setError("");
    try {
      await api(path + "/import", {
        method: "POST", body: JSON.stringify({
          confirmation: true, operation_id: operation.current.id, preview_hash: data.preview_hash,
          link_company_id: link || null,
        }),
      });
      onSaved();
    } catch {
      setError("入库请求未确认。可重试本次请求，或重新读取预览检查状态。");
    } finally {
      setSaving(false);
    }
  }

  return <section aria-label="入库预览" className="my-3 space-y-2 rounded-md border p-4">
    <h4 className="font-semibold">{data?.fixture ? "模拟入库预览" : "入库预览"}</h4>
    {error && <p role="alert">{error} <Button variant="outline" onClick={() => setAttempt(value => value + 1)}>重新读取</Button></p>}
    {!data && !error && <p role="status">正在读取来源许可与重复企业…</p>}
    {data && <>
      <p>来源许可 · {data.source_permission === "fixture" ? "仅供模拟演示" :
        data.source_permission === "wikidata_cc0" ? "Wikidata CC0 · 允许 CRM 保存" :
        data.source_permission === "authorized" ? "允许 CRM 保存" : "暂无有效许可"}</p>
      <p>网站 · {data.website}</p>
      <p>可写入字段 · 企业名称 {data.fields?.name ?? "暂无证据"} · 域名 {data.fields?.domain ?? "未确定"}</p>
      <p>{data.source_permission === "wikidata_cc0" ? "德国国家字段随企业保存。经营类型、产品和业务描述供来源核查。" : "国家、经营类型、产品和业务描述仅供来源核查。"}</p>
      <ul>{data.reasons.map(reason => <li key={reason}>{reasons[reason] ?? reason}</li>)}</ul>
      <details><summary>入库参考证据 · {data.evidence.length} 条</summary>
        <ul>{data.evidence.map(item => <li key={item.id} className="py-1">
          {fields[item.field] ?? item.field} · {item.excerpt}<br />{item.url}
        </li>)}</ul>
      </details>
      <p>{data.duplicates.length ? "发现可能重复的企业" : "未发现重复企业"}</p>
      <ul>{data.duplicates.map(item => <li key={item.id}>
        <Link className="underline" href={"/companies?company=" + item.id}>{item.name}</Link> · {item.domain ?? "无域名"}
      </li>)}</ul>
      {data.history && <p>已记录{data.history.record.action === "linked" ? "关联" : "创建"}
        {" · " + new Date(data.history.created_at).toLocaleString() + " · " + data.history.actor_id}</p>}
      {data.company_id && <Link className="underline" href={"/companies?company=" + data.company_id}>查看已关联企业</Link>}
      {data.eligible && <>
        {data.duplicates.length > 0 && <label>关联已有企业<select className="field" value={link}
          onChange={event => { setLink(event.target.value); setConfirmed(false); }}>
          <option value="">请选择同一企业</option>
          {data.duplicates.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select></label>}
        <label className="flex items-center gap-2"><input type="checkbox" checked={confirmed}
          onChange={event => setConfirmed(event.target.checked)} />我已核对来源、字段和重复企业</label>
        <Button disabled={saving || !confirmed || (data.duplicates.length > 0 && !link)} onClick={() => void save()}>
          {saving ? "正在保存…" : link ? "确认关联" : "确认写入企业库"}
        </Button>
      </>}
    </>}
  </section>;
}
