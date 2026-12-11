'use client';

import React, { useEffect, useState, type FormEvent } from 'react';
import { Globe, Search, ShieldAlert } from 'lucide-react';
import {
  api,
  type LocalCompanyDetail,
  type OfflineKnowledgeStats,
  type OfflineSearchItem,
  type OfflineSearchResponse,
} from '../lib/api';

type Props = {
  enabled: boolean;
  initialQuery?: string;
};

const QUICK_TERMS = ['valve', 'pump', 'cnc', 'bearing'];

export default function WebsiteKnowledgeSection({ enabled, initialQuery = '' }: Props) {
  const [stats, setStats] = useState<OfflineKnowledgeStats | null>(null);
  const [query, setQuery] = useState(initialQuery || 'valve');
  const [country, setCountry] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [searchRes, setSearchRes] = useState<OfflineSearchResponse | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<LocalCompanyDetail | null>(null);
  const [detailBusy, setDetailBusy] = useState(false);
  const [detailError, setDetailError] = useState('');

  useEffect(() => {
    if (!enabled) return;
    let active = true;
    api<OfflineKnowledgeStats>('/catalog/local/knowledge/offline/stats')
      .then(data => {
        if (active && data?.available) {
          setStats(data);
        }
      })
      .catch(() => {
        if (active) setStats(null);
      });
    return () => { active = false; };
  }, [enabled]);

  async function runOfflineSearch(q: string, c = country) {
    const trimmed = q.trim();
    if (!trimmed) return;
    setBusy(true);
    setError('');
    setSelectedId(null);
    setDetail(null);
    setDetailError('');
    try {
      const data = await api<OfflineSearchResponse>('/catalog/local/knowledge/offline/search', {
        method: 'POST',
        body: JSON.stringify({ query: trimmed, country: c.trim(), limit: 20 }),
      });
      setSearchRes(data);
    } catch (e) {
      setError((e as Error).message || '官网产品检索失败');
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    if (!stats?.available) return;
    if (initialQuery.trim()) {
      setQuery(initialQuery.trim());
      void runOfflineSearch(initialQuery.trim(), '');
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stats?.available, initialQuery]);

  async function inspectCompany(item: OfflineSearchItem) {
    setSelectedId(item.canonical_id);
    setDetail(null);
    setDetailError('');
    setDetailBusy(true);
    try {
      const data = await api<LocalCompanyDetail>(
        `/catalog/local/companies/${encodeURIComponent(item.canonical_id)}`,
      );
      setDetail(data);
    } catch (e) {
      setDetailError((e as Error).message || '企业详情加载失败');
    } finally {
      setDetailBusy(false);
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    void runOfflineSearch(query, country);
  }

  if (!enabled || !stats?.available) return null;

  const off = detail?.offline_website_knowledge ?? null;
  const reviewLabel =
    off?.review_status === 'confirmed' ? '已核验' : '官网产品库';

  return (
    <section
      id="website-knowledge-section"
      className="card"
      style={{ marginTop: 20, minWidth: 0, maxWidth: '100%', overflowWrap: 'anywhere' }}
      aria-label="官网离线知识层检索与企业画像"
    >
      <div className="sec-head" style={{ flexWrap: 'wrap', gap: 8 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
          <h2 style={{ margin: 0, display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <Globe size={16} /> 官网产品知识层
          </h2>
          <span className="badge warn" data-testid="wk-unreviewed-badge">
            官网产品库
          </span>
        </div>
        <span className="kpi-sub mono">
          已采集 {stats.companies_total.toLocaleString()} 家企业 · 有产品{' '}
          {stats.companies_with_products.toLocaleString()} 家 · 产品{' '}
          {stats.products_total.toLocaleString()} 条产品数据
        </span>
      </div>

      <p className="kpi-sub" style={{ margin: '6px 0 12px', fontSize: 12.5 }}>
        数据来源：<code>{stats.source_tag}</code>（官网产品库，点击企业可查看画像并一键加入 CRM）
      </p>

      <form
        id="wk-search-form"
        onSubmit={onSubmit}
        style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center', marginBottom: 10 }}
      >
        <input
          id="wk-query-input"
          className="filter-in"
          style={{ flex: '1 1 200px', minWidth: 0 }}
          value={query}
          onChange={e => setQuery(e.target.value)}
          placeholder="搜索官网主营产品 / 业务关键词（如 valve、pump、cnc、bearing）"
          aria-label="官网产品搜索关键词"
        />
        <input
          id="wk-country-input"
          className="filter-in"
          style={{ flex: '0 1 120px', minWidth: 0 }}
          value={country}
          onChange={e => setCountry(e.target.value)}
          placeholder="国家（可选）"
          aria-label="国家筛选"
        />
        <button id="wk-search-btn" className="btn-primary" type="submit" disabled={busy}>
          <Search size={14} /> {busy ? '检索中…' : '官网产品搜索'}
        </button>
      </form>

      <div className="chip-list" style={{ marginBottom: 12 }}>
        {QUICK_TERMS.map(term => (
          <button
            key={term}
            type="button"
            className="chip"
            data-testid={`wk-chip-${term}`}
            onClick={() => {
              setQuery(term);
              void runOfflineSearch(term, country);
            }}
          >
            {term}
          </button>
        ))}
      </div>

      {error && (
        <div className="alert-bar" role="alert" style={{ marginBottom: 12 }}>
          <span>{error}</span>
        </div>
      )}

      {searchRes && (
        <div id="wk-search-results" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          <div className="kpi-sub" role="status">
            关键词 <strong>{searchRes.query}</strong> 命中 {searchRes.count} 家企业（展示前 20 条 ·{' '}
            <code>{searchRes.source_tag}</code> · <code>model_calls={searchRes.model_calls}</code>）
          </div>

          {searchRes.items.length === 0 ? (
            <p className="kpi-sub" style={{ margin: 0 }}>未找到匹配的官网采集企业。</p>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {searchRes.items.map(item => {
                const isSelected = selectedId === item.canonical_id;
                return (
                  <article
                    key={item.canonical_id}
                    data-testid="wk-result-row"
                    style={{
                      border: '1px solid var(--border)',
                      borderRadius: 12,
                      padding: 12,
                      background: isSelected ? 'var(--surface-2, rgba(0,113,227,0.05))' : 'transparent',
                    }}
                  >
                    <div
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'flex-start',
                        gap: 8,
                        flexWrap: 'wrap',
                      }}
                    >
                      <div style={{ minWidth: 0, flex: '1 1 220px' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                          <strong>{item.name}</strong>
                          <span className="badge positive">官网产品库</span>
                        </div>
                        <div className="kpi-sub" style={{ marginTop: 2 }}>
                          {item.country || '国家未知'} · {item.domain || '无域名'} · 产品 {item.products_count} 条
                        </div>
                      </div>
                      <button
                        type="button"
                        className="btn-secondary"
                        data-testid="wk-inspect-btn"
                        style={{ minHeight: 32 }}
                        onClick={() => void inspectCompany(item)}
                      >
                        {isSelected ? '已展开画像' : '查看官网画像'}
                      </button>
                    </div>

                    {item.product_categories.length > 0 && (
                      <div style={{ marginTop: 6, fontSize: 12.5 }}>
                        <span className="kpi-sub">产品类目：</span>
                        {item.product_categories.join(' · ')}
                      </div>
                    )}
                    {item.main_business && (
                      <p style={{ margin: '6px 0 0', fontSize: 13, lineHeight: 1.5 }}>
                        {item.main_business}
                      </p>
                    )}

                    {isSelected && (
                      <div
                        id="wk-company-detail"
                        data-testid="wk-company-detail"
                        style={{
                          marginTop: 12,
                          paddingTop: 12,
                          borderTop: '1px solid var(--border)',
                          display: 'flex',
                          flexDirection: 'column',
                          gap: 8,
                          fontSize: 13,
                        }}
                      >
                        {detailBusy && <p className="kpi-sub" role="status">正在加载企业官网画像…</p>}
                        {detailError && <div className="badge danger" role="alert">{detailError}</div>}
                        {detail && off && (
                          <>
                            <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                              <strong style={{ fontSize: 14 }}>{detail.name} · 官网知识画像</strong>
                              <span className="badge warn" data-testid="wk-detail-status">
                                <ShieldAlert size={12} style={{ marginRight: 4, verticalAlign: '-1px' }} />
                                {reviewLabel}
                              </span>
                            </div>
                            <div className="kpi-sub">
                              主档 ID：<code>{detail.canonical_id || off.canonical_id}</code> · 域名：{off.domain || detail.domain || '无'} · 主档状态：{detail.identity_status}
                            </div>
                            <div>
                              <strong>官网主营业务：</strong>
                              <span>{off.main_business || '待补充'}</span>
                            </div>
                            <div>
                              <strong>主营产品（{off.products_count}）：</strong>
                              <span>{off.products.slice(0, 20).join(' · ') || '待补充'}</span>
                            </div>
                            <div>
                              <strong>产品类目：</strong>
                              <span>{off.product_categories.join(' · ') || '待补充'}</span>
                            </div>
                            <div>
                              <strong>应用行业：</strong>
                              <span>
                                {[...off.industries_served, ...off.applications].filter(Boolean).join(' · ') || '待补充'}
                              </span>
                            </div>
                            <div>
                              <strong>采集来源：</strong>
                              <span>
                                {off.website || (off.domain ? `https://${off.domain}` : '未知')} · 标记：<code>{off.source_tag}</code> · 采集时间：{off.last_crawled || '未知'}
                              </span>
                            </div>
                            <div>
                              <strong>资料审核状态：</strong>
                              <span>{reviewLabel} · 官网产品明细</span>
                            </div>
                            {off.product_details.length > 0 && (
                              <details>
                                <summary style={{ cursor: 'pointer', fontWeight: 500 }}>
                                  查看产品采集来源明细（前 {Math.min(10, off.product_details.length)} 条）
                                </summary>
                                <ul style={{ margin: '6px 0 0', paddingLeft: 18, fontSize: 12.5 }}>
                                  {off.product_details.slice(0, 10).map(p => (
                                    <li key={p.product_id} style={{ marginBottom: 4 }}>
                                      <strong>{p.name}</strong>
                                      {p.category_name ? ` [${p.category_name}]` : ''} · 来源：{p.source_url || '无URL'}
                                    </li>
                                  ))}
                                </ul>
                              </details>
                            )}
                          </>
                        )}
                      </div>
                    )}
                  </article>
                );
              })}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
