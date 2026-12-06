'use client';

import React, { useEffect, useState, type FormEvent } from 'react';
import Link from 'next/link';
import { ArrowUpRight, Database, Globe, Layers, Search, ShieldAlert } from 'lucide-react';
import AppShell from './AppShell';
import {
  api,
  ApiError,
  identityLabel,
  type LocalCatalogStatus,
  type LocalMatchItem,
  type LocalMatchResponse,
  type OfflineKnowledgeStats,
  type OfflineSearchItem,
  type OfflineSearchResponse,
  type Overview,
  type Profile,
} from '../lib/api';

const QUICK_TERMS = ['valve', 'pump', 'cnc', 'bearing', 'automotive'];

export default function DatabaseCenterPage() {
  const [profile, setProfile] = useState<Profile>();
  const [authError, setAuthError] = useState('');
  const [loadError, setLoadError] = useState('');
  const [isCompact, setIsCompact] = useState(false);

  const [overview, setOverview] = useState<Overview | null>(null);
  const [localStatus, setLocalStatus] = useState<LocalCatalogStatus | null>(null);
  const [offStats, setOffStats] = useState<OfflineKnowledgeStats | null>(null);

  const [mode, setMode] = useState<'offline' | 'master'>('offline');
  const [query, setQuery] = useState('valve');
  const [country, setCountry] = useState('');
  const [limit, setLimit] = useState(20);
  const [busy, setBusy] = useState(false);
  const [searchError, setSearchError] = useState('');

  const [offlineRes, setOfflineRes] = useState<OfflineSearchResponse | null>(null);
  const [masterRes, setMasterRes] = useState<LocalMatchResponse | null>(null);

  useEffect(() => {
    const mq = window.matchMedia('(max-width: 899px)');
    const sync = () => setIsCompact(mq.matches);
    sync();
    mq.addEventListener('change', sync);
    return () => mq.removeEventListener('change', sync);
  }, []);

  async function loadBase() {
    setLoadError('');
    try {
      const me = await api<Profile>('/auth/me');
      setProfile(me);
      setAuthError('');

      const [ov, st, off] = await Promise.allSettled([
        api<Overview>('/catalog/overview'),
        api<LocalCatalogStatus>('/catalog/local/status'),
        api<OfflineKnowledgeStats>('/catalog/local/knowledge/offline/stats'),
      ]);
      if (ov.status === 'fulfilled') setOverview(ov.value);
      if (st.status === 'fulfilled') setLocalStatus(st.value);
      if (off.status === 'fulfilled' && off.value?.available) {
        setOffStats(off.value);
        // Load initial real sample so page is immediately actionable (¥0)
        void runOfflineSearch('valve', '', 20);
      }
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        setAuthError('请先登录企业账户以访问企业数据库中心。');
      } else {
        setLoadError((err as Error).message || '加载数据库概览失败');
      }
    }
  }

  useEffect(() => {
    void loadBase();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function runOfflineSearch(q: string, c: string, lim: number) {
    const trimmed = q.trim();
    if (!trimmed) return;
    setBusy(true);
    setSearchError('');
    try {
      const data = await api<OfflineSearchResponse>('/catalog/local/knowledge/offline/search', {
        method: 'POST',
        body: JSON.stringify({ query: trimmed, country: c.trim(), limit: lim }),
      });
      setOfflineRes(data);
    } catch (err) {
      setSearchError((err as Error).message || '官网知识库检索失败');
    } finally {
      setBusy(false);
    }
  }

  async function runMasterMatch(q: string, c: string, lim: number) {
    const trimmed = q.trim();
    if (!trimmed) return;
    setBusy(true);
    setSearchError('');
    try {
      const data = await api<LocalMatchResponse>('/catalog/local/match', {
        method: 'POST',
        body: JSON.stringify({ product: trimmed, country: c.trim(), limit: lim }),
      });
      setMasterRes(data);
    } catch (err) {
      setSearchError((err as Error).message || '主档规则匹配失败，请稍后重试');
    } finally {
      setBusy(false);
    }
  }

  function handleSearch(e: FormEvent) {
    e.preventDefault();
    if (mode === 'offline') void runOfflineSearch(query, country, limit);
    else void runMasterMatch(query, country, limit);
  }

  function triggerQuickTerm(term: string) {
    setQuery(term);
    if (mode === 'offline') void runOfflineSearch(term, country, limit);
    else void runMasterMatch(term, country, limit);
  }

  const offlineItems: OfflineSearchItem[] = offlineRes?.items ?? [];
  const masterItems: LocalMatchItem[] = masterRes?.items ?? masterRes?.matches ?? [];

  return (
    <AppShell activePage="database" profile={profile} authError={authError}>
      <div className="page-head">
        <div>
          <h1 style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
            <Database size={22} aria-hidden="true" /> 企业数据库中心
          </h1>
        </div>
        <div className="action-row">
          <button
            type="button"
            className={mode === 'offline' ? 'btn-primary' : 'btn-secondary'}
            onClick={() => setMode('offline')}
          >
            <Globe size={15} aria-hidden="true" /> 官网产品知识库（¥0）
          </button>
          <button
            type="button"
            className={mode === 'master' ? 'btn-primary' : 'btn-secondary'}
            onClick={() => setMode('master')}
          >
            <Layers size={15} aria-hidden="true" /> 276万主档匹配（¥0）
          </button>
        </div>
      </div>

      {loadError && (
        <div className="alert-bar" role="alert">
          <span>{loadError}</span>
          <button type="button" className="btn-secondary" style={{ minHeight: 32 }} onClick={() => void loadBase()}>
            重试
          </button>
        </div>
      )}

      {/* Real KPI Strip */}
      <section className="kpi-row" aria-label="数据库覆盖统计">
        <article className="card">
          <div className="kpi-label">本地主档与贸易库</div>
          <div className="kpi-val">{localStatus?.enabled ? '276万+' : '—'}</div>
          <div className="kpi-sub">{localStatus?.enabled ? '只读规则引擎已就绪 · ¥0' : '等待授权登录'}</div>
        </article>
        <article className="card">
          <div className="kpi-label">官网采集企业</div>
          <div className="kpi-val mono">{offStats ? offStats.companies_total.toLocaleString() : '—'}</div>
          <div className="kpi-sub">
            {offStats ? `含产品 ${offStats.companies_with_products.toLocaleString()} 家 · 未审核离线层` : '离线知识层'}
          </div>
        </article>
        <article className="card">
          <div className="kpi-label">官网产品记录</div>
          <div className="kpi-val mono">{offStats ? offStats.products_total.toLocaleString() : '—'}</div>
          <div className="kpi-sub">支持产品词检索与画像关联</div>
        </article>
        <article className="card">
          <div className="kpi-label">当前租户授权目录</div>
          <div className="kpi-val mono">{overview ? overview.company_count.toLocaleString() : '—'}</div>
          <div className="kpi-sub">
            {overview ? `已确认身份 ${overview.valid_enterprises.toLocaleString()} 家` : '租户独立隔离'}
          </div>
        </article>
      </section>

      {/* Search & Filter Card */}
      <form className="filter-bar" onSubmit={handleSearch} role="search" aria-label="企业数据库检索">
        <div className="filter-main-row">
          <input
            className="filter-in-lg"
            type="search"
            value={query}
            onChange={e => setQuery(e.target.value)}
            placeholder={mode === 'offline' ? '输入产品词、品名或企业名检索 73.8 万条官网产品…' : '输入产品关键词在 276 万企业主档中执行规则匹配…'}
            aria-label="产品或企业关键词"
          />
          <button type="submit" className="btn-primary" disabled={busy || !profile}>
            <Search size={15} aria-hidden="true" /> {busy ? '检索中…' : mode === 'offline' ? '检索知识库' : '主档匹配'}
          </button>
        </div>
        <div className="filter-sub-row">
          <input
            className="filter-in"
            value={country}
            onChange={e => setCountry(e.target.value)}
            placeholder="国家代码（如 US / DE）"
            aria-label="国家筛选"
          />
          <select
            className="filter-sel"
            value={limit}
            onChange={e => setLimit(Number(e.target.value))}
            aria-label="返回条数"
          >
            <option value={20}>返回 20 条</option>
            <option value={50}>返回 50 条</option>
          </select>
          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', alignItems: 'center' }}>
            {QUICK_TERMS.map(term => (
              <button
                key={term}
                type="button"
                className="btn-ghost"
                style={{ minHeight: 32, padding: '4px 10px', fontSize: 12 }}
                onClick={() => triggerQuickTerm(term)}
              >
                {term}
              </button>
            ))}
          </div>
        </div>
      </form>

      {searchError && (
        <div className="alert-bar" role="alert">
          <span>{searchError}</span>
        </div>
      )}

      {/* Results Area */}
      {mode === 'offline' ? (
        !offlineRes && busy ? (
          <div className="empty-card"><p role="status">正在检索官网产品知识库…</p></div>
        ) : offlineItems.length === 0 ? (
          <div className="empty-card">
            <Globe size={24} style={{ color: 'var(--secondary)' }} />
            <h3>{offlineRes ? '未找到匹配的官网采集企业' : '输入产品词检索 17.1 万家官网企业'}</h3>
            <p>所有官网离线数据均为只读辅助资料，不触发付费 AI。</p>
          </div>
        ) : !isCompact ? (
          <section className="table-card" aria-label="官网知识库企业列表">
            <div className="table-bar">
              <span>命中 <strong className="mono">{offlineItems.length}</strong> 家企业 · 数据源 <span className="badge warn">官网采集资料 · 未审核</span></span>
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                <ShieldAlert size={13} aria-hidden="true" /> 仅作检索与画像辅助，不冒充正式 CompanyEvidence
              </span>
            </div>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>企业名称与官网</th>
                    <th>国家</th>
                    <th>产品分类</th>
                    <th>官网产品数</th>
                    <th>来源状态</th>
                    <th style={{ textAlign: 'right' }}>操作</th>
                  </tr>
                </thead>
                <tbody>
                  {offlineItems.map(item => (
                    <tr key={item.canonical_id} className="lead-row">
                      <td>
                        <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
                          <Link
                            href={`/companies/${encodeURIComponent(item.canonical_id)}`}
                            style={{ fontWeight: 600, color: 'var(--text)', textDecoration: 'none' }}
                          >
                            {item.name || item.domain || item.canonical_id}
                          </Link>
                          <span className="kpi-sub">{item.domain || '—'}</span>
                        </div>
                      </td>
                      <td>{item.country || '—'}</td>
                      <td>{item.product_categories?.slice(0, 2).join(' · ') || '—'}</td>
                      <td className="mono">{item.products_count}</td>
                      <td><span className="badge warn">未审核</span></td>
                      <td style={{ textAlign: 'right' }}>
                        <Link
                          href={`/companies/${encodeURIComponent(item.canonical_id)}`}
                          className="btn-secondary"
                          style={{ minHeight: 32, padding: '4px 10px', fontSize: 12, display: 'inline-flex', alignItems: 'center', gap: 4 }}
                        >
                          深度画像 <ArrowUpRight size={13} aria-hidden="true" />
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        ) : (
          <section style={{ display: 'flex', flexDirection: 'column', gap: 12 }} aria-label="官网知识库企业卡片">
            {offlineItems.map(item => (
              <article key={item.canonical_id} className="card" style={{ padding: 14, display: 'flex', flexDirection: 'column', gap: 8 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8 }}>
                  <div style={{ minWidth: 0 }}>
                    <div style={{ fontWeight: 600, overflowWrap: 'anywhere' }}>{item.name || item.domain}</div>
                    <div className="kpi-sub">{item.country || '—'} · {item.domain || '—'}</div>
                  </div>
                  <span className="badge warn" style={{ flexShrink: 0 }}>未审核</span>
                </div>
                <div className="kpi-sub">
                  分类：{item.product_categories?.slice(0, 2).join(' / ') || '—'} · 产品 <strong className="mono">{item.products_count}</strong> 条
                </div>
                <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
                  <Link
                    href={`/companies/${encodeURIComponent(item.canonical_id)}`}
                    className="btn-secondary"
                    style={{ minHeight: 34, padding: '6px 12px', fontSize: 13, display: 'inline-flex', alignItems: 'center', gap: 4 }}
                  >
                    查看深度画像 <ArrowUpRight size={14} aria-hidden="true" />
                  </Link>
                </div>
              </article>
            ))}
          </section>
        )
      ) : !masterRes && busy ? (
        <div className="empty-card"><p role="status">正在 276 万企业主档中执行规则匹配（¥0）…</p></div>
      ) : masterItems.length === 0 ? (
        <div className="empty-card">
          <Layers size={24} style={{ color: 'var(--secondary)' }} />
          <h3>{masterRes ? '未匹配到主档企业' : '点击「主档匹配」检索 276 万企业主档'}</h3>
          <p>基于企业主档、产品词与贸易观测执行免费规则匹配，不调用付费大模型。</p>
        </div>
      ) : (
        <section className="table-card" aria-label="276万主档匹配结果">
          <div className="table-bar">
            <span>匹配 <strong className="mono">{masterItems.length}</strong> 家企业 · 免费规则引擎（¥0）</span>
            <span>点击进入企业深度画像</span>
          </div>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>企业名称与域名</th>
                  <th>国家 / 行业</th>
                  <th>身份状态</th>
                  <th>匹配产品</th>
                  <th style={{ textAlign: 'right' }}>操作</th>
                </tr>
              </thead>
              <tbody>
                {masterItems.map((m, idx) => {
                  const cid = m.canonical_id || m.id || m.company_id || `row-${idx}`;
                  const title = m.name || m.company_name || cid;
                  return (
                    <tr key={cid} className="lead-row">
                      <td>
                        <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
                          <Link href={`/companies/${encodeURIComponent(cid)}`} style={{ fontWeight: 600, color: 'var(--text)', textDecoration: 'none' }}>
                            {title}
                          </Link>
                          <span className="kpi-sub">{m.domain || '—'}</span>
                        </div>
                      </td>
                      <td>{[m.country || '—', m.industry || '—'].join(' · ')}</td>
                      <td>
                        <span className={`badge ${m.identity_status === 'confirmed' ? 'ok' : 'warn'}`}>
                          {identityLabel(m.identity_status ?? undefined)}
                        </span>
                      </td>
                      <td>{(m.matched_products || m.products || []).slice(0, 2).join(' / ') || '—'}</td>
                      <td style={{ textAlign: 'right' }}>
                        <Link
                          href={`/companies/${encodeURIComponent(cid)}`}
                          className="btn-secondary"
                          style={{ minHeight: 32, padding: '4px 10px', fontSize: 12, display: 'inline-flex', alignItems: 'center', gap: 4 }}
                        >
                          深度画像 <ArrowUpRight size={13} aria-hidden="true" />
                        </Link>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </AppShell>
  );
}
