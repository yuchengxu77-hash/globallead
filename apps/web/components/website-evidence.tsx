"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Button } from "./ui/button";
import { useProfile } from "./workspace";

const labels: Record<string, string> = {
  success: "提取完成", partial: "部分提取", failed: "提取失败", empty: "正文为空",
  insufficient_evidence: "证据不足", not_collected: "未采集", withheld: "资料已隐藏",
  expired_or_removed: "资料已过期或移除", homepage: "首页", about: "企业介绍",
  products: "产品与服务", contact: "联系页面", other: "其他页面", not_found: "未发现",
  company_name_observed: "网站展示名称", business_description_observed: "业务描述",
  business_activity_observed: "业务自述", location_statement_observed: "所在地自述",
  product_category_observed: "产品类别", service_category_observed: "服务类别",
  page_heading_observed: "页面标题", observed: "已观察", verified: "已核验",
  discovery_only: "待核验的搜索来源", search_result: "搜索结果",
  search_title: "搜索标题", search_snippet: "搜索摘要",
  procurement_notice: "采购公告", sandbox_catalog: "QA 沙盒目录", sandbox_book_name: "虚构图书名称",
};

type EvidenceResponse = {
  status: string;
  missing?: Record<string, string>;
  pages: {
    id: string; source_url: string; source_type: string; fetched_at: string; retain_until: string;
    content_sha256: string; extractor_version: string;
    details: { status: string; page_type: string; language: string | null; render_required: boolean;
      template_version?: string; template_review_fields?: string[];
      items?: { name: string; url: string; price: string; availability: string }[];
      categories?: { name: string; url: string }[];
      discovered_pages?: Record<string, string> };
    evidence: { id: string; field_name: string; source_excerpt: string; verification_status: string }[];
  }[];
};

export function WebsiteEvidence({ path, revision }: { path: string; revision: string }) {
  const profile = useProfile();
  const [result, setResult] = useState<EvidenceResponse>();
  const [failed, setFailed] = useState(false);
  const [update, setUpdate] = useState(0);
  const [reviewError, setReviewError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    api<EvidenceResponse>(path, { signal: controller.signal }).then(
      value => { if (!controller.signal.aborted) { setResult(value); setFailed(false); } },
      () => { if (!controller.signal.aborted) { setResult(undefined); setFailed(true); } },
    );
    return () => controller.abort();
  }, [path, revision, update]);

  if (failed) return <p role="alert">无法读取网页证据。</p>;
  if (!result) return <p>正在读取网页证据…</p>;
  return <section className="mt-3" aria-label="网页资料与证据">
    <p>{labels[result.status] ?? result.status}</p>
    {reviewError && <p role="alert">{reviewError}</p>}
    {!result.pages.some(page => page.evidence.length > 0) && <p>暂无有效证据</p>}
    {Object.entries(result.missing ?? {}).map(([kind, reason]) => (
      <p key={kind}>{labels[kind] ?? kind} · {labels[reason] ?? reason}</p>
    ))}
    {result.pages.map(page => <div key={page.id} className="border-t py-2">
      <h4>{labels[page.details?.page_type] ?? page.details?.page_type} · {labels[page.details?.status] ?? page.details?.status}</h4>
      {page.source_type === "approved_test_html" && <p>批准测试来源 · 模拟网页</p>}
      {page.source_type === "qa_crawl_sandbox_html" && <p>Books to Scrape · QA 沙盒数据</p>}
      {page.source_type === "ted_notice_metadata" && <p>TED Search API · 公开公告字段</p>}
      <p>{page.source_url}</p>
      <p>语言 {page.details?.language ?? "未知"} · 提取于 {new Date(page.fetched_at).toLocaleString()}</p>
      <p>{page.extractor_version}{page.details?.template_version && ` · 模板 ${page.details.template_version}`} · 保留至 {new Date(page.retain_until).toLocaleDateString()}</p>
      {!!page.details?.template_review_fields?.length && <p>字段待核验 · {page.details.template_review_fields.join("、")}</p>}
      <details><summary>快照校验信息</summary><p className="break-all">{page.content_sha256}</p></details>
      {page.details?.render_required && <p>静态内容不足，可能需要动态渲染。</p>}
      {page.source_type === "qa_crawl_sandbox_html" && !!page.details?.items?.length && <details>
        <summary>目录 · {page.details.items.length} 本图书 · {page.details.categories?.length ?? 0} 个分类链接</summary>
        <ul>{page.details.items.map(book => <li key={book.url}>
          <a href={book.url} target="_blank" rel="noreferrer">{book.name}</a> · {book.price} · {book.availability}
        </li>)}</ul>
        {page.details.discovered_pages?.next && <a href={page.details.discovered_pages.next} target="_blank" rel="noreferrer">下一页来源</a>}
      </details>}
      <dl>{page.evidence.map(item => <div key={item.id} className="mt-2">
        <dt>{labels[item.field_name] ?? item.field_name} · {labels[item.verification_status] ?? item.verification_status}</dt>
        <dd>{item.source_excerpt}</dd>
        <dd className="muted">证据 ID {item.id}</dd>
        {profile?.role === "admin" && page.source_type === "approved_public_html" && <dd className="flex gap-2">
          {(["verified", "rejected"] as const).map(status => <Button key={status} variant="outline"
            disabled={busy || item.verification_status === status} onClick={async () => {
              setBusy(true);
              setReviewError("");
              try {
                await api(path + "/" + item.id, { method: "POST", body: JSON.stringify({ status }) });
                setUpdate(value => value + 1);
              } catch {
                setReviewError("字段审核失败，请刷新证据后重试。");
              } finally {
                setBusy(false);
              }
            }}>{status === "verified" ? "核验字段" : "拒绝字段"}</Button>)}
        </dd>}
      </div>)}</dl>
    </div>)}
  </section>;
}
