'use client';

import { useEffect, useState } from 'react';
import {
  api,
  classifyAiBucket,
  formatDate,
  formatEstimatedCny,
  identityLabel,
  identityLevel,
  isValidFutureDate,
  safeUrl,
  type AnalysisItem,
  type Company,
  type MatchItem,
  type Profile,
  type WebsiteEvidenceResponse,
} from '../lib/api';

type Props = {
  company: Company;
  profile?: Profile;
  match?: MatchItem;
  aiResult?: AnalysisItem;
  crmCompanyId?: string;
  onRequestAi?: () => void;
  onRequestCrm?: () => void;
};

function Badge({ level, text }: { level: 'positive' | 'caution' | 'danger'; text: string }) {
  const ico = level === 'positive' ? '●' : level === 'caution' ? '▲' : '■';
  return <span className={`badge ${level}`}><span aria-hidden="true">{ico}</span> {text}</span>;
}

export function renderAiCostSummary(ai?: AnalysisItem) {
  const bucket = classifyAiBucket(ai);
  if (bucket === 'missing') {
    return (
      <>
        <div style={{ fontWeight: 600, color: 'var(--caution)' }}>结果缺失</div>
        <div className="kpi-sub">未匹配到返回 ID</div>
      </>
    );
  }
  if (bucket === 'blocked') {
    return (
      <>
        <div style={{ fontWeight: 600, color: 'var(--danger)' }}>已阻断（¥0）</div>
        <div className="kpi-sub">{ai?.reason ?? '缺授权或审核证据'}</div>
      </>
    );
  }
  if (bucket === 'cached') {
    const hist = formatEstimatedCny(ai?.historical_cny ?? ai?.estimated_cny);
    return (
      <>
        <div style={{ fontWeight: 600, color: 'var(--positive)' }}>应用缓存复用 ¥0</div>
        <div className="kpi-sub mono">{hist ? `历史估算 ${hist}` : '本次不产生新费用'}</div>
      </>
    );
  }
  if (bucket === 'completed') {
    const actual = ai?.actual_cny !== null && ai?.actual_cny !== undefined ? `实际 ¥${ai.actual_cny} CNY` : null;
    const est = formatEstimatedCny(ai?.estimated_cny);
    return (
      <>
        <div style={{ fontWeight: 600 }}>本次已完成</div>
        <div className="kpi-sub mono">{actual ?? (est ? `估算 ${est}` : '估算未提供')}</div>
      </>
    );
  }
  return (
    <>
      <div style={{ fontWeight: 500 }}>未调用</div>
      <div className="kpi-sub">以实际返回为准</div>
    </>
  );
}

export default function InlineEvidenceRibbon({
  company, profile, match, aiResult, crmCompanyId, onRequestAi, onRequestCrm,
}: Props) {
  const [detail, setDetail] = useState<Company | null>(null);
  const [web, setWeb] = useState<WebsiteEvidenceResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');
    api<Company>(`/catalog/companies/${company.id}`)
      .then(async d => {
        if (!active) return;
        setDetail(d);
        const link = d.reviewed_research?.[0];
        if (link) {
          const w = await api<WebsiteEvidenceResponse>(
            `/search-jobs/${link.job_id}/candidates/${link.candidate_id}/website-evidence`,
          );
          if (active) setWeb(w);
        }
      })
      .catch(e => { if (active) setError((e as Error).message); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [company.id]);

  // B4: Independently evaluate real backend fields for License, Review, Retention (handle revoked/rejected/expired/invalid dates)
  const firstPage = web?.pages?.[0];
  const firstEv = firstPage?.evidence?.[0];
  const retentionCheck = firstPage ? isValidFutureDate(firstPage.retain_until) : null;
  const webStatus = (web?.status ?? '').toLowerCase();
  const webBlocked = webStatus === 'revoked' || webStatus === 'rejected' || webStatus === 'expired';

  const sourcePerm = detail?.sources?.find(s => s.permission)?.permission;
  const sourcePermValidity = sourcePerm?.expires_at ? isValidFutureDate(sourcePerm.expires_at) : null;

  const licenseBadge: { level: 'positive' | 'caution' | 'danger'; text: string } = webStatus === 'revoked'
    ? { level: 'danger', text: '已撤销' }
    : webStatus === 'rejected'
      ? { level: 'danger', text: '已拒绝' }
      : webStatus === 'expired' || sourcePermValidity === 'expired'
        ? { level: 'danger', text: '许可已过期' }
        : sourcePermValidity === 'invalid'
          ? { level: 'danger', text: '许可日期无效' }
          : (webStatus === 'approved' || webStatus === 'active' || (sourcePerm && sourcePermValidity === 'valid'))
            ? { level: 'positive', text: '已获授权' }
            : { level: 'caution', text: '未知' };

  const evVer = (firstEv?.verification_status ?? '').toLowerCase();
  const reviewBadge: { level: 'positive' | 'caution' | 'danger'; text: string } =
    evVer === 'verified' || evVer === 'approved'
      ? { level: 'positive', text: '审核通过' }
      : evVer === 'rejected'
        ? { level: 'danger', text: '已拒绝' }
        : evVer === 'pending'
          ? { level: 'caution', text: '待审核' }
          : { level: 'caution', text: '未知' };

  const retentionBadge: { level: 'positive' | 'caution' | 'danger'; text: string } = !firstPage
    ? { level: 'caution', text: '未知' }
    : webBlocked
      ? { level: 'danger', text: '不可展示' }
      : retentionCheck === 'valid'
        ? { level: 'positive', text: '有效可引用' }
        : retentionCheck === 'expired'
          ? { level: 'danger', text: '已过期' }
          : { level: 'danger', text: '日期无效' };

  const canShowExcerpt = Boolean(firstPage && !webBlocked && retentionCheck === 'valid');
  const domainHref = safeUrl(company.domain);
  const webUrl = safeUrl(firstPage?.source_url);

  // Real backend CRM rule (catalog_routes.py:770-777): confirmed identity + admin role (no artificial website-evidence gate!)
  const isConfirmed = company.identity_status === 'confirmed';
  const isAdmin = !profile || profile.role === 'admin';
  const crmAllowed = isConfirmed && isAdmin && !crmCompanyId;

  const purchaseTradeCount = match?.evidence_layers?.purchase_facts?.trade_record_ids?.length ?? 0;
  const purchaseWebCount = match?.evidence_layers?.purchase_facts?.website_evidence_ids?.length ?? 0;

  const summaryText = typeof aiResult?.analysis === 'string'
    ? aiResult.analysis
    : (aiResult?.analysis as Record<string, unknown> | undefined)?.summary
      ? String((aiResult?.analysis as Record<string, unknown>).summary)
      : match?.summary || '勾选后可按需触发 DeepSeek 分析。';

  return (
    <>
      <div className="rib-card">
        <h3 className="rib-title">1. 四维独立状态</h3>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8, fontSize: 12.5 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
            <span>企业身份</span><Badge level={identityLevel(company.identity_status)} text={identityLabel(company.identity_status)} />
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
            <span>采集许可</span><Badge level={licenseBadge.level} text={licenseBadge.text} />
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
            <span>人工审核</span><Badge level={reviewBadge.level} text={reviewBadge.text} />
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
            <span>保留期限</span><Badge level={retentionBadge.level} text={retentionBadge.text} />
          </div>
        </div>
      </div>

      <div className="rib-card">
        <h3 className="rib-title">2. 商业证据与溯源</h3>
        {loading ? (
          <p className="kpi-sub" role="status">正在读取证据…</p>
        ) : error ? (
          <p className="badge danger" role="alert">{error}</p>
        ) : firstPage ? (
          <>
            {canShowExcerpt ? (
              <p style={{ margin: '0 0 8px', fontSize: 12.5, lineHeight: 1.55, borderLeft: '2.5px solid var(--accent)', paddingLeft: 10 }}>
                {firstEv?.source_excerpt || company.notes || '暂无摘录'}
              </p>
            ) : (
              <p className="badge danger" style={{ marginBottom: 8 }}>
                {webStatus === 'revoked' ? '证据已撤销，停止展示原文' : webStatus === 'rejected' ? '证据已拒绝，停止展示原文' : retentionCheck === 'invalid' ? '保留期限无效，停止展示原文' : '证据已过期，原文已隐藏'}
              </p>
            )}
            <div className="kpi-sub mono" style={{ wordBreak: 'break-all' }}>
              <div>来源：{firstPage.source_type} {webUrl && <a href={webUrl} target="_blank" rel="noreferrer">原链接 ↗</a>}</div>
              {firstEv?.source_locator && <div>定位：{firstEv.source_locator}</div>}
              <div>采集：{formatDate(firstPage.fetched_at)} · 保留至 {formatDate(firstPage.retain_until)}</div>
            </div>
          </>
        ) : (
          <>
            <p style={{ margin: '0 0 8px', fontSize: 12.5, lineHeight: 1.55, borderLeft: '2.5px solid var(--accent)', paddingLeft: 10 }}>
              {company.notes || '暂无官网摘录，当前为目录索引记录。'}
            </p>
            <div className="kpi-sub mono" style={{ wordBreak: 'break-all' }}>
              <div>目录定位：{company.import_id} #{company.line}</div>
              {domainHref && <div>候选域名：<a href={domainHref} target="_blank" rel="noreferrer">{company.domain} ↗</a></div>}
              <div>更新：{formatDate(detail?.updated_at ?? company.updated_at)}</div>
            </div>
          </>
        )}
        {(purchaseTradeCount > 0 || purchaseWebCount > 0) && (
          <div className="kpi-sub" style={{ marginTop: 8 }}>
            采购事实：企业级进口 {purchaseTradeCount} 笔 · 官网采购声明 {purchaseWebCount} 条
          </div>
        )}
      </div>

      <div className="rib-card">
        <h3 className="rib-title">3. DeepSeek 分析与 CRM</h3>
        <div style={{ marginBottom: 8, fontSize: 12 }}>{renderAiCostSummary(aiResult)}</div>
        <p style={{ margin: '0 0 12px', fontSize: 12.5, color: 'var(--secondary)', lineHeight: 1.55 }}>{summaryText}</p>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {onRequestAi && (
            <button className="btn-secondary" type="button" style={{ minHeight: 34, fontSize: 12, flex: 1 }} onClick={onRequestAi}>
              DeepSeek 分析
            </button>
          )}
          {onRequestCrm && (
            <button
              className="btn-primary"
              type="button"
              style={{ minHeight: 34, fontSize: 12, flex: 1 }}
              disabled={!crmAllowed}
              title={!isAdmin ? '需管理员权限' : !isConfirmed ? '需先确认企业身份' : crmCompanyId ? '已加入 CRM' : '确认加入 CRM'}
              onClick={onRequestCrm}
            >
              {crmCompanyId ? '已入 CRM ✓' : !isConfirmed ? '需确认身份' : !isAdmin ? '需管理员权限' : '加入 CRM'}
            </button>
          )}
        </div>
      </div>
    </>
  );
}
