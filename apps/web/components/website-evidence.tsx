"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

const labels: Record<string, string> = {
  success: "提取完成", partial: "部分提取", failed: "提取失败", empty: "正文为空",
  insufficient_evidence: "证据不足", not_collected: "未采集", withheld: "资料已隐藏",
  expired_or_removed: "资料已过期或移除", homepage: "首页", about: "企业介绍",
  products: "产品与服务", contact: "联系页面", other: "其他页面", not_found: "未发现",
  company_name_observed: "网站展示名称", business_description_observed: "业务描述",
  business_activity_observed: "业务自述", location_statement_observed: "所在地自述",
  product_category_observed: "产品类别", service_category_observed: "服务类别",
  page_heading_observed: "页面标题", observed: "已观察", verified: "已核验",
};

type EvidenceResponse = {
  status: string;
  missing?: Record<string, string>;
  pages: {
    id: string; source_url: string; source_type: string; fetched_at: string; retain_until: string;
    content_sha256: string; extractor_version: string;
    details: { status: string; page_type: string; language: string | null; render_required: boolean; template_version?: string; template_review_fields?: string[] };
    evidence: { id: string; field_name: string; source_excerpt: string; verification_status: string }[];
  }[];
};

export function WebsiteEvidence({ path, revision }: { path: string; revision: string }) {
  const [result, setResult] = useState<EvidenceResponse>();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    api<EvidenceResponse>(path, { signal: controller.signal }).then(
      value => { if (!controller.signal.aborted) { setResult(value); setFailed(false); } },
      () => { if (!controller.signal.aborted) { setResult(undefined); setFailed(true); } },
    );
    return () => controller.abort();
  }, [path, revision]);

  if (failed) return <p role="alert">无法读取网页证据。</p>;
  if (!result) return <p>正在读取网页证据…</p>;
  return <section className="mt-3" aria-label="网页资料与证据">
    <p>{labels[result.status] ?? result.status}</p>
    {!result.pages.some(page => page.evidence.length > 0) && <p>暂无有效证据</p>}
    {Object.entries(result.missing ?? {}).map(([kind, reason]) => (
      <p key={kind}>{labels[kind] ?? kind} · {labels[reason] ?? reason}</p>
    ))}
    {result.pages.map(page => <div key={page.id} className="border-t py-2">
      <h4>{labels[page.details.page_type] ?? page.details.page_type} · {labels[page.details.status] ?? page.details.status}</h4>
      {page.source_type === "approved_test_html" && <p>批准测试来源 · 模拟网页</p>}
      <p>{page.source_url}</p>
      <p>语言 {page.details.language ?? "未知"} · 提取于 {new Date(page.fetched_at).toLocaleString()}</p>
      <p>{page.extractor_version}{page.details.template_version && ` · 模板 ${page.details.template_version}`} · 保留至 {new Date(page.retain_until).toLocaleDateString()}</p>
      {!!page.details.template_review_fields?.length && <p>字段待核验 · {page.details.template_review_fields.join("、")}</p>}
      <details><summary>快照校验信息</summary><p className="break-all">{page.content_sha256}</p></details>
      {page.details.render_required && <p>静态内容不足，可能需要动态渲染。</p>}
      <dl>{page.evidence.map(item => <div key={item.id} className="mt-2">
        <dt>{labels[item.field_name] ?? item.field_name} · {labels[item.verification_status] ?? item.verification_status}</dt>
        <dd>{item.source_excerpt}</dd>
        <dd className="muted">证据 ID {item.id}</dd>
      </div>)}</dl>
    </div>)}
  </section>;
}
