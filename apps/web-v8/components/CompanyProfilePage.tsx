'use client';

import React, { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import {
  ArrowLeft,
  Building2,
  ExternalLink,
  Globe,
  Package,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import AppShell from './AppShell';
import CompanyProfileContactsCard from './crm/CompanyProfileContactsCard';
import CompanyProfileCrmSection from './crm/CompanyProfileCrmSection';
import {
  api,
  ApiError,
  formatDate,
  identityLabel,
  type Company,
  type CrmCompany,
  type LocalCompanyDetail,
  type Profile,
} from '../lib/api';

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export default function CompanyProfilePage({ rawId }: { rawId: string }) {
  const companyId = useMemo(() => {
    try { return decodeURIComponent(rawId); } catch { return rawId; }
  }, [rawId]);
  const isTenantUuid = UUID_RE.test(companyId);

  const [profile, setProfile] = useState<Profile>();
  const [authError, setAuthError] = useState('');
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState('');

  const [localDetail, setLocalDetail] = useState<LocalCompanyDetail | null>(null);
  const [tenantDetail, setTenantDetail] = useState<Company | null>(null);
  const [crmDetail, setCrmDetail] = useState<CrmCompany | null>(null);
  const [crmBusy, setCrmBusy] = useState(false);
  const [crmMsg, setCrmMsg] = useState('');
  const [productFilter, setProductFilter] = useState('');

  async function handleQuickAddCrm(): Promise<CrmCompany | null> {
    if (crmDetail) return crmDetail;
    if (crmBusy) return null;
    setCrmBusy(true);
    setCrmMsg('');
    try {
      const created = await api<CrmCompany>('/companies', {
        method: 'POST',
        body: JSON.stringify({
          name: displayName,
          domain: domain || null,
          country: country || '',
          industry: industry || off?.industries_served?.[0] || '',
          notes: (off?.main_business || tenantDetail?.notes || '').slice(0, 500),
        }),
      });
      setCrmDetail(created);
      setCrmMsg('已加入 CRM 客户库，可直接管理联系人、开发信与跟进任务。');
      return created;
    } catch (err) {
      setCrmMsg((err as Error).message || '加入 CRM 失败');
      return null;
    } finally {
      setCrmBusy(false);
    }
  }

  async function loadProfile() {
    setBusy(true);
    setError('');
    try {
      const me = await api<Profile>('/auth/me');
      setProfile(me);
      setAuthError('');

      if (isTenantUuid) {
        const [crmRes, catRes] = await Promise.allSettled([
          api<CrmCompany>(`/companies/${companyId}`),
          api<Company>(`/catalog/companies/${companyId}`),
        ]);
        const crmVal = crmRes.status === 'fulfilled' ? crmRes.value : null;
        const catVal = catRes.status === 'fulfilled' ? catRes.value : null;
        if (!crmVal && !catVal) {
          throw (crmRes.status === 'rejected' ? crmRes.reason : new Error('企业深度画像加载失败'));
        }
        setCrmDetail(crmVal);
        setTenantDetail(catVal);
        const dom = crmVal?.domain || catVal?.domain;
        if (dom) {
          try {
            const enriched = await api<LocalCompanyDetail>(`/catalog/local/by-domain?domain=${encodeURIComponent(dom)}`);
            setLocalDetail(enriched);
          } catch {
            setLocalDetail(null);
          }
        } else {
          setLocalDetail(null);
        }
      } else {
        const d = await api<LocalCompanyDetail>(`/catalog/local/companies/${encodeURIComponent(companyId)}`);
        setLocalDetail(d);
        setTenantDetail(null);
        setCrmDetail(null);
      }
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        setAuthError('请先登录企业账户以查看企业深度画像。');
      } else {
        setError((err as Error).message || '企业深度画像加载失败');
      }
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    void loadProfile();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId]);

  const off = localDetail?.offline_website_knowledge ?? null;
  const formalWk = localDetail?.website_knowledge ?? null;

  const displayName =
    localDetail?.name ||
    off?.display_name ||
    tenantDetail?.name ||
    crmDetail?.name ||
    companyId;
  const domain = localDetail?.domain || off?.domain || tenantDetail?.domain || crmDetail?.domain || null;
  const country = localDetail?.country || off?.country || tenantDetail?.country || crmDetail?.country || null;
  const industry = localDetail?.industry || tenantDetail?.industry || crmDetail?.industry || null;
  const idStatus = localDetail?.identity_status || tenantDetail?.identity_status || (crmDetail ? 'confirmed' : 'unknown');

  const productDetails = off?.product_details ?? [];
  const productStrings = off?.products ?? [];
  const filteredDetails = useMemo(() => {
    const q = productFilter.trim().toLowerCase();
    if (!q) return productDetails;
    return productDetails.filter(
      p =>
        (p.name || '').toLowerCase().includes(q) ||
        (p.snippet || '').toLowerCase().includes(q) ||
        (p.page_role || '').toLowerCase().includes(q),
    );
  }, [productDetails, productFilter]);

  const filteredStrings = useMemo(() => {
    const q = productFilter.trim().toLowerCase();
    if (!q) return productStrings;
    return productStrings.filter(p => p.toLowerCase().includes(q));
  }, [productStrings, productFilter]);

  const websiteHref = domain
    ? domain.startsWith('http://') || domain.startsWith('https://')
      ? domain
      : `https://${domain}`
    : null;

  return (
    <AppShell activePage="profile" profile={profile} authError={authError}>
      <div style={{ marginBottom: 14, display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 10 }}>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <Link href="/database" className="btn-ghost" style={{ display: 'inline-flex', alignItems: 'center', gap: 6, minHeight: 34, padding: '4px 10px' }}>
            <ArrowLeft size={15} aria-hidden="true" /> 返回企业数据库
          </Link>
          {crmDetail && (
            <Link href="/crm" className="btn-secondary" style={{ display: 'inline-flex', alignItems: 'center', gap: 6, minHeight: 34, padding: '4px 10px', fontSize: 13 }}>
              返回 CRM 工作台
            </Link>
          )}
        </div>
        <span className="kpi-sub mono" style={{ overflowWrap: 'anywhere' }}>ID: {companyId}</span>
      </div>

      {error && (
        <div className="alert-bar" role="alert">
          <span>{error}</span>
          <button type="button" className="btn-secondary" style={{ minHeight: 32 }} onClick={() => void loadProfile()}>
            重试
          </button>
        </div>
      )}

      {busy ? (
        <div className="empty-card"><p role="status">正在加载企业深度画像…</p></div>
      ) : !localDetail && !tenantDetail && !crmDetail ? (
        <div className="empty-card">
          <Building2 size={24} style={{ color: 'var(--secondary)' }} />
          <h3>暂未找到该企业画像</h3>
          <p>请确认企业 ID 是否有效或已登录当前租户账户。</p>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
          {/* Hero Company Card */}
          <section className="card" style={{ padding: 20, display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 12 }}>
              <div style={{ minWidth: 0, flex: '1 1 280px' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
                  <h1 style={{ margin: 0, fontSize: 22, overflowWrap: 'anywhere' }}>{displayName}</h1>
                  <span className={`badge ${idStatus === 'confirmed' ? 'ok' : 'warn'}`}>
                    {identityLabel(idStatus)}
                  </span>
                  {off && (
                    <span className="badge positive" data-testid="profile-offline-badge">
                      官网产品库
                    </span>
                  )}
                  {crmDetail && <span className="badge positive">已入 CRM</span>}
                </div>
                {off?.legal_name && off.legal_name !== displayName && (
                  <div className="kpi-sub" style={{ marginTop: 4 }}>法定名称：{off.legal_name}</div>
                )}
                <div style={{ display: 'flex', gap: 14, flexWrap: 'wrap', marginTop: 10, fontSize: 13, color: 'var(--secondary)' }}>
                  <span>国家 / 地区：<strong style={{ color: 'var(--text)' }}>{country || '—'}</strong></span>
                  <span>行业：<strong style={{ color: 'var(--text)' }}>{industry || off?.industries_served?.[0] || '—'}</strong></span>
                  {websiteHref && (
                    <a
                      href={websiteHref}
                      target="_blank"
                      rel="noopener noreferrer"
                      style={{ display: 'inline-flex', alignItems: 'center', gap: 4, color: 'var(--accent)', fontWeight: 500 }}
                    >
                      <Globe size={13} aria-hidden="true" /> {domain} <ExternalLink size={12} aria-hidden="true" />
                    </a>
                  )}
                </div>
              </div>

              <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', alignItems: 'center' }}>
                {!crmDetail && (
                  <button type="button" className="btn-primary" disabled={crmBusy} onClick={() => void handleQuickAddCrm()}>
                    {crmBusy ? '加入中…' : '一键加入 CRM'}
                  </button>
                )}
                {crmDetail && (
                  <Link href={`/crm?tab=contacts&company=${encodeURIComponent(crmDetail.id)}`} className="btn-secondary" style={{ minHeight: 34, fontSize: 13 }}>
                    在 CRM 中管理 →
                  </Link>
                )}
                {localDetail?.quality_score !== undefined && localDetail?.quality_score !== null && (
                  <div className="card" style={{ padding: '8px 14px', minWidth: 96, textAlign: 'center' }}>
                    <div className="kpi-sub">质量分</div>
                    <div className="mono" style={{ fontSize: 20, fontWeight: 700 }}>{localDetail.quality_score}</div>
                  </div>
                )}
                {off && (
                  <div className="card" style={{ padding: '8px 14px', minWidth: 96, textAlign: 'center' }}>
                    <div className="kpi-sub">官网产品</div>
                    <div className="mono" style={{ fontSize: 20, fontWeight: 700 }}>{off.products_count}</div>
                  </div>
                )}
              </div>
            </div>

            {crmMsg && (
              <div className="badge positive" role="status" style={{ padding: '6px 10px', alignSelf: 'flex-start' }}>
                {crmMsg}
              </div>
            )}
            {off && (
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 8,
                  padding: '10px 12px',
                  borderRadius: 10,
                  background: 'var(--surface-2)',
                  fontSize: 12,
                  color: 'var(--secondary)',
                  flexWrap: 'wrap',
                }}
              >
                <ShieldAlert size={14} aria-hidden="true" />
                <span>
                  数据来源：<code className="mono">{off.source_tag}</code> · 已收录 <strong style={{ color: 'var(--text)' }}>{off.products_count}</strong> 项产品明细，可点击右上角「一键加入 CRM」开展客户跟进。
                </span>
              </div>
            )}
          </section>

          {/* Bento Dossier Grid */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 340px), 1fr))', gap: 16 }}>
            {/* Panel 1: Main Business & Industry */}
            <section className="card" style={{ padding: 18, minWidth: 0, display: 'flex', flexDirection: 'column', gap: 12 }}>
              <h2 style={{ margin: 0, fontSize: 16 }}>主营业务与行业应用</h2>
              <p style={{ margin: 0, fontSize: 14, lineHeight: 1.6, overflowWrap: 'anywhere' }}>
                {off?.main_business || formalWk?.main_business?.join('；') || tenantDetail?.notes || '暂无主营业务描述'}
              </p>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8, fontSize: 13 }}>
                <div>
                  <span className="kpi-sub">产品分类：</span>
                  {(off?.product_categories?.length ? off.product_categories : formalWk?.product_categories || []).length > 0 ? (
                    <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginTop: 6 }}>
                      {(off?.product_categories?.length ? off.product_categories : formalWk?.product_categories || []).map(cat => (
                        <span key={cat} className="badge">{cat}</span>
                      ))}
                    </div>
                  ) : <span>—</span>}
                </div>
                <div>
                  <span className="kpi-sub">服务行业：</span>
                  <span>{(off?.industries_served?.length ? off.industries_served : formalWk?.application_industries || []).join(' · ') || '—'}</span>
                </div>
                <div>
                  <span className="kpi-sub">下游应用：</span>
                  <span>{off?.applications?.join(' · ') || '—'}</span>
                </div>
              </div>
            </section>

            {/* Panel 2: Identity & Related Counts */}
            <section className="card" style={{ padding: 18, minWidth: 0, display: 'flex', flexDirection: 'column', gap: 12 }}>
              <h2 style={{ margin: 0, fontSize: 16 }}>企业身份与关联档案</h2>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 10 }}>
                <div className="card" style={{ padding: 10, textAlign: 'center' }}>
                  <div className="kpi-sub">关联产品</div>
                  <div className="mono" style={{ fontSize: 18, fontWeight: 700 }}>
                    {localDetail?.related_counts?.products ?? off?.products_count ?? 0}
                  </div>
                </div>
                <div className="card" style={{ padding: 10, textAlign: 'center' }}>
                  <div className="kpi-sub">贸易记录</div>
                  <div className="mono" style={{ fontSize: 18, fontWeight: 700 }}>
                    {localDetail?.related_counts?.trade_records ?? localDetail?.trade_observations?.length ?? 0}
                  </div>
                </div>
                <div className="card" style={{ padding: 10, textAlign: 'center' }}>
                  <div className="kpi-sub">联系人信号</div>
                  <div className="mono" style={{ fontSize: 18, fontWeight: 700 }}>
                    {localDetail?.related_counts?.contacts ?? 0}
                  </div>
                </div>
              </div>
              <dl style={{ margin: 0, display: 'grid', gridTemplateColumns: '96px 1fr', gap: '8px 10px', fontSize: 13 }}>
                <dt className="kpi-sub">注册编号</dt>
                <dd style={{ margin: 0 }} className="mono">{localDetail?.registration_id || '—'}</dd>
                <dt className="kpi-sub">注册地址</dt>
                <dd style={{ margin: 0, overflowWrap: 'anywhere' }}>{localDetail?.address || '—'}</dd>
                <dt className="kpi-sub">分支机构</dt>
                <dd style={{ margin: 0 }}>{localDetail?.is_branch === true ? '是' : localDetail?.is_branch === false ? '否' : '未知'}</dd>
                <dt className="kpi-sub">最近采集</dt>
                <dd style={{ margin: 0 }}>{formatDate(off?.last_crawled || formalWk?.updated_at)}</dd>
              </dl>
            </section>
          </div>

          {/* Panel 2.5: Discovered Company Contacts & Emails */}
          {localDetail?.contacts && localDetail.contacts.length > 0 && (
            <CompanyProfileContactsCard
              contacts={localDetail.contacts}
              crmCompany={crmDetail}
              onEnsureCrmCompany={handleQuickAddCrm}
            />
          )}

          {/* Panel 3: Offline Website Products Catalog */}
          <section className="card" style={{ padding: 18, display: 'flex', flexDirection: 'column', gap: 12 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
              <h2 style={{ margin: 0, fontSize: 16, display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                <Package size={16} aria-hidden="true" /> 官网产品明细
                <span className="badge positive">官网产品库</span>
              </h2>
              {(productDetails.length > 0 || productStrings.length > 0) && (
                <input
                  className="filter-in"
                  type="search"
                  style={{ maxWidth: 260 }}
                  value={productFilter}
                  onChange={e => setProductFilter(e.target.value)}
                  placeholder="筛选当前企业产品…"
                  aria-label="筛选当前企业产品"
                />
              )}
            </div>

            {filteredDetails.length > 0 ? (
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(min(100%, 280px), 1fr))', gap: 10 }}>
                {filteredDetails.slice(0, 24).map((p, idx) => (
                  <article key={`${p.product_id || p.name}-${idx}`} className="card" style={{ padding: 12, display: 'flex', flexDirection: 'column', gap: 6 }}>
                    <div style={{ fontWeight: 600, fontSize: 14, overflowWrap: 'anywhere' }}>{p.name}</div>
                    {p.snippet && (
                      <p className="kpi-sub" style={{ margin: 0, lineHeight: 1.5, overflowWrap: 'anywhere' }}>
                        {p.snippet.slice(0, 140)}
                      </p>
                    )}
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6, marginTop: 'auto', fontSize: 12 }}>
                      <span className="kpi-sub">{p.page_role || 'product'}</span>
                      {p.source_url && (
                        <a href={p.source_url} target="_blank" rel="noopener noreferrer" style={{ color: 'var(--accent)', display: 'inline-flex', alignItems: 'center', gap: 3 }}>
                          来源页 <ExternalLink size={11} aria-hidden="true" />
                        </a>
                      )}
                    </div>
                  </article>
                ))}
              </div>
            ) : filteredStrings.length > 0 ? (
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                {filteredStrings.slice(0, 40).map(name => (
                  <span key={name} className="badge">{name}</span>
                ))}
              </div>
            ) : (
              <p className="kpi-sub" style={{ margin: 0 }}>暂无官网采集产品明细。</p>
            )}
          </section>

          {/* Panel 4: Formal Evidence & AI Analysis Boundary */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 340px), 1fr))', gap: 16 }}>
            <section className="card" style={{ padding: 18, minWidth: 0, display: 'flex', flexDirection: 'column', gap: 10 }}>
              <h2 style={{ margin: 0, fontSize: 16, display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                <ShieldCheck size={16} aria-hidden="true" /> 正式授权证据（CompanyEvidence）
              </h2>
              {formalWk && formalWk.evidence && formalWk.evidence.length > 0 ? (
                <ul style={{ margin: 0, paddingLeft: 18, display: 'flex', flexDirection: 'column', gap: 8, fontSize: 13 }}>
                  {formalWk.evidence.slice(0, 6).map(ev => (
                    <li key={ev.fingerprint}>
                      <div><strong>{ev.value}</strong></div>
                      <div className="kpi-sub">{ev.source_excerpt}</div>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="kpi-sub" style={{ margin: 0 }}>
                  当前企业暂无额外核验记录，可参考上方官网产品明细或一键加入 CRM 后补充客户信息。
                </p>
              )}
            </section>

            <section className="card" style={{ padding: 18, minWidth: 0, display: 'flex', flexDirection: 'column', gap: 10 }}>
              <h2 style={{ margin: 0, fontSize: 16, display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                <Sparkles size={16} aria-hidden="true" /> 贸易观测与 AI 分析状态
              </h2>
              <div style={{ fontSize: 13 }}>
                <span className="kpi-sub">企业级贸易观测：</span>
                <strong>{localDetail?.trade_observations?.length ?? 0} 条</strong>
              </div>
              <div style={{ fontSize: 13 }}>
                <span className="kpi-sub">AI 深度分析：</span>
                {localDetail?.ai_analysis ? (
                  <span className="badge ok">已有缓存分析记录（¥0 读取）</span>
                ) : (
                  <span className="badge">未发起 AI 分析</span>
                )}
              </div>
              <p className="kpi-sub" style={{ margin: 0 }}>
                企业画像浏览与筛选完全免费；DeepSeek 分析仅在用户主动确认后按需触发。
              </p>
            </section>
          </div>

          {crmDetail && <CompanyProfileCrmSection companyId={crmDetail.id} />}
        </div>
      )}
    </AppShell>
  );
}
