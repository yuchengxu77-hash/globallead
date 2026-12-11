'use client';

import React, { useEffect, useRef, useState, type FormEvent } from 'react';
import { useSearchParams } from 'next/navigation';
import { Bookmark, ChevronLeft, ChevronRight, Search, Sparkles, X } from 'lucide-react';
import AppShell from './AppShell';
import DiscoveryLocalMatchPanel from './discovery/DiscoveryLocalMatchPanel';
import DiscoveryWebSearchPanel from './discovery/DiscoveryWebSearchPanel';
import InlineEvidenceRibbon, { renderAiCostSummary } from './InlineEvidenceRibbon';
import WebsiteKnowledgeSection from './WebsiteKnowledgeSection';
import {
  api,
  ApiError,
  classifyAiBucket,
  identityLabel,
  identityLevel,
  initials,
  type AnalysisItem,
  type AnalysisResponse,
  type Company,
  type CompanyPage,
  type CrmReviewResponse,
  type MatchItem,
  type Profile,
} from '../lib/api';

type Filters = {
  q: string;
  country: string;
  industry: string;
  domain: string;
  identity_status: string;
  favorites: boolean;
};

const EMPTY_FILTERS: Filters = { q: '', country: '', industry: '', domain: '', identity_status: '', favorites: false };

export default function DiscoveryPage() {
  const searchParams = useSearchParams();
  const [discMode, setDiscMode] = useState<'web' | 'master' | 'catalog'>('web');
  const [profile, setProfile] = useState<Profile>();
  const [authError, setAuthError] = useState('');
  const [filters, setFilters] = useState<Filters>(EMPTY_FILTERS);
  const [applied, setApplied] = useState<Filters>(EMPTY_FILTERS);
  const [pageNum, setPageNum] = useState(1);
  const [result, setResult] = useState<CompanyPage>();
  const [matches, setMatches] = useState<Record<string, MatchItem>>({});
  const [aiMap, setAiMap] = useState<Record<string, AnalysisItem>>({});
  const [crmMap, setCrmMap] = useState<Record<string, string>>({});
  const [selected, setSelected] = useState<string[]>([]);
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [isCompact, setIsCompact] = useState(false);
  const [dockExpanded, setDockExpanded] = useState(true);
  const [busy, setBusy] = useState(false);
  const [matchBusy, setMatchBusy] = useState(false);
  const [aiBusy, setAiBusy] = useState(false);
  const [uncertain, setUncertain] = useState(false);
  const [crmTarget, setCrmTarget] = useState<Company | null>(null);
  const [crmLinkId, setCrmLinkId] = useState('');
  const [crmBusy, setCrmBusy] = useState(false);
  const [crmError, setCrmError] = useState('');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const imeComposing = useRef(false);
  const reqVer = useRef(0);
  const aiDialogRef = useRef<HTMLDialogElement>(null);
  const crmDialogRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    document.title = 'AI 智能获客 · GlobalLead AI';
    const mq = window.matchMedia('(max-width: 899px)');
    const sync = () => {
      setIsCompact(mq.matches);
      setDockExpanded(!mq.matches);
    };
    sync();
    mq.addEventListener('change', sync);
    let active = true;
    api<Profile>('/auth/me')
      .then(p => { if (active) setProfile(p); })
      .catch(e => { if (active) setAuthError((e as Error).message); });
    return () => { active = false; mq.removeEventListener('change', sync); };
  }, []);

  async function runSearch(f: Filters, p = 1) {
    const ver = ++reqVer.current;
    setBusy(true);
    setError('');
    setMatches({});
    setSelected([]);
    setExpandedId(null);
    const params = new URLSearchParams({ page: String(p) });
    if (f.q.trim()) params.set('q', f.q.trim());
    if (f.country.trim()) params.set('country', f.country.trim());
    if (f.industry.trim()) params.set('industry', f.industry.trim());
    if (f.domain.trim()) params.set('domain', f.domain.trim());
    if (f.identity_status) params.set('identity_status', f.identity_status);
    if (f.favorites) params.set('favorites', 'true');

    try {
      const data = await api<CompanyPage>(`/catalog/companies?${params}`);
      if (ver !== reqVer.current) return;
      setResult(data);
      setApplied(f);
      setPageNum(p);
      if (profile) {
        try {
          sessionStorage.setItem(`v8-search:${profile.id}:${profile.organization}`, JSON.stringify({ filters: f, page: p }));
        } catch { /* ignore */ }
      }
    } catch (e) {
      if (ver === reqVer.current) setError((e as Error).message);
    } finally {
      if (ver === reqVer.current) setBusy(false);
    }
  }

  useEffect(() => {
    if (!profile) return;
    const urlQ = searchParams.get('q');
    if (urlQ) {
      const next = { ...EMPTY_FILTERS, q: urlQ };
      setFilters(next);
      void runSearch(next, 1);
      return;
    }
    try {
      const saved = sessionStorage.getItem(`v8-search:${profile.id}:${profile.organization}`);
      if (saved) {
        const parsed = JSON.parse(saved) as { filters: Filters; page: number };
        setFilters(parsed.filters);
        void runSearch(parsed.filters, parsed.page);
        return;
      }
    } catch { /* ignore */ }
    void runSearch(EMPTY_FILTERS, 1);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [profile, searchParams]);

  function onSubmitSearch(e: FormEvent) {
    e.preventDefault();
    if (!imeComposing.current) void runSearch(filters, 1);
  }

  async function handleMatchPage() {
    if (!result?.items.length || !applied.q || matchBusy) return;
    setMatchBusy(true);
    setError('');
    try {
      const rows = await api<MatchItem[]>('/catalog/match', {
        method: 'POST',
        body: JSON.stringify({
          product: applied.q,
          ids: result.items.map(c => c.id),
          country: applied.country,
          language: 'zh',
          include_applications: false,
        }),
      });
      setMatches(Object.fromEntries(rows.map(r => [r.id, r])));
      setNotice('已完成本页规则匹配');
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setMatchBusy(false);
    }
  }

  async function handleFavorite(c: Company) {
    try {
      const r = await api<{ favorite: boolean }>(`/catalog/companies/${c.id}/favorite?saved=${!c.favorite}`, { method: 'PUT' });
      setResult(prev => prev ? { ...prev, items: prev.items.map(x => x.id === c.id ? { ...x, favorite: r.favorite } : x) } : prev);
      setNotice(r.favorite ? '已收藏' : '已取消收藏');
    } catch (e) {
      setError((e as Error).message);
    }
  }

  // B1: Strictly associate results by returned item.id (or item.company_id), NEVER by array index!
  async function handleAnalyze() {
    if (aiBusy || uncertain || !selected.length || selected.length > 20) return;
    const requestedIds = Array.from(new Set(selected));
    setAiBusy(true);
    setError('');
    try {
      const res = await api<AnalysisResponse | AnalysisItem[]>('/catalog/analyze-list', {
        method: 'POST',
        body: JSON.stringify({ ids: requestedIds, model: 'auto' }),
        signal: AbortSignal.timeout(105_000),
      });
      const list = Array.isArray(res) ? res : (res.items ?? []);
      const seen = new Set<string>();
      const updates: Record<string, AnalysisItem> = {};
      let dupCount = 0;

      for (const item of list) {
        const cid = item.id ?? item.company_id;
        if (!cid || !requestedIds.includes(cid)) continue;
        if (seen.has(cid)) { dupCount += 1; continue; }
        seen.add(cid);
        updates[cid] = item;
      }
      let missingCount = 0;
      for (const reqId of requestedIds) {
        if (!seen.has(reqId)) {
          missingCount += 1;
          updates[reqId] = { id: reqId, status: 'missing', reason: '返回结果中缺少该企业 ID' };
        }
      }
      setAiMap(prev => ({ ...prev, ...updates }));
      aiDialogRef.current?.close();
      const parts = [`已更新 ${seen.size}/${requestedIds.length} 家分析结果`];
      if (missingCount > 0) parts.push(`${missingCount} 家缺失 ID`);
      if (dupCount > 0) parts.push(`忽略 ${dupCount} 条重复`);
      setNotice(parts.join(' · '));
    } catch (e) {
      setError((e as Error).message);
      setUncertain(true);
    } finally {
      setAiBusy(false);
    }
  }

  async function handleRecover() {
    setAiBusy(true);
    setError('');
    try {
      const entries = await Promise.all(selected.map(id => api<Company>(`/catalog/companies/${id}`)));
      const links = entries.flatMap(c => (c.reviewed_research ?? []).map(l => ({ cid: c.id, ...l })));
      if (!links.length) { setNotice('暂无已有分析记录'); return; }
      const recovered = await Promise.all(
        links.map(async l => ({ cid: l.cid, data: await api<AnalysisItem>(`/search-jobs/${l.job_id}/candidates/${l.candidate_id}/analysis`) })),
      );
      setAiMap(prev => {
        const next = { ...prev };
        recovered.forEach(r => { next[r.cid] = { ...r.data, id: r.cid }; });
        return next;
      });
      setUncertain(false);
      aiDialogRef.current?.close();
      setNotice('已拉取既有分析结果');
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setAiBusy(false);
    }
  }

  // B2: Real CRM promotion via POST /catalog/companies/{identity}/crm
  function openCrmDialog(c: Company) {
    setCrmTarget(c);
    setCrmLinkId('');
    setCrmError('');
    crmDialogRef.current?.showModal();
  }

  async function handleConfirmCrm() {
    if (!crmTarget || crmBusy) return;
    setCrmBusy(true);
    setCrmError('');
    try {
      const requestId = typeof crypto !== 'undefined' && crypto.randomUUID
        ? crypto.randomUUID()
        : '00000000-0000-4000-8000-000000000001';
      const payload: { request_id: string; confirmation: true; link_company_id?: string | null } = {
        request_id: requestId,
        confirmation: true,
        link_company_id: crmLinkId.trim() || null,
      };
      const res = await api<CrmReviewResponse>(`/catalog/companies/${crmTarget.id}/crm`, {
        method: 'POST',
        body: JSON.stringify(payload),
      });
      setCrmMap(prev => ({ ...prev, [crmTarget.id]: res.company_id }));
      crmDialogRef.current?.close();
      setNotice(`已加入 CRM（ID: ${res.company_id.slice(0, 8)}…）`);
    } catch (e) {
      const err = e as ApiError;
      if (err.status === 409 && /already reviewed/i.test(err.detail ?? err.message)) {
        setCrmMap(prev => ({ ...prev, [crmTarget.id]: 'existing' }));
        crmDialogRef.current?.close();
        setNotice('该企业此前已加入 CRM');
      } else {
        setCrmError(err.message);
      }
    } finally {
      setCrmBusy(false);
    }
  }

  const items = result?.items ?? [];
  const totalPages = result ? Math.max(1, Math.ceil(result.total / 25)) : 1;

  // B5: Strictly mutually exclusive status counts (sum === selected.length)
  const counts = { cached: 0, completed: 0, blocked: 0, missing: 0, pending: 0 };
  for (const id of selected) counts[classifyAiBucket(aiMap[id])] += 1;

  function toggleOne(id: string, checked: boolean) {
    setSelected(prev => checked ? (prev.includes(id) ? prev : [...prev, id]) : prev.filter(x => x !== id));
  }

  const batchDock = selected.length > 0 ? (
    <div className="selection-dock" id="selection-dock" role="region" aria-label="批量操作栏">
      <div className="dock-summary-row">
        <span className="dock-summary-text">
          <span>已选 <strong className="mono">{selected.length}</strong> 家</span>
          <span className="dock-detail-inline">
            · 缓存复用 ¥0：{counts.cached} · 已完成：{counts.completed} · 待新调用：{counts.pending} · 阻断：{counts.blocked}{counts.missing > 0 ? ` · 缺失：${counts.missing}` : ''}
          </span>
        </span>
        <button className="btn-ghost" id="toggle-dock" type="button" aria-expanded={dockExpanded} onClick={() => setDockExpanded(v => !v)}>
          {dockExpanded ? '收起 ▾' : '展开操作 ▴'}
        </button>
      </div>
      {dockExpanded && (
        <div className="dock-actions-row">
          <span className="kpi-sub">
            缓存复用 ¥0：{counts.cached} · 已完成：{counts.completed} · 待新调用：{counts.pending}（以实际返回为准）· 阻断 ¥0：{counts.blocked}
          </span>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <button className="btn-secondary" id="dock-match" type="button" style={{ minHeight: 34, fontSize: 12 }} disabled={!applied.q || matchBusy} onClick={handleMatchPage}>
              {matchBusy ? '匹配中…' : '规则匹配（¥0）'}
            </button>
            <button className="btn-primary" id="dock-ai" type="button" style={{ minHeight: 34, fontSize: 12 }} disabled={selected.length > 20} onClick={() => aiDialogRef.current?.showModal()}>
              DeepSeek 分析
            </button>
          </div>
        </div>
      )}
    </div>
  ) : null;

  return (
    <AppShell activePage="discovery" profile={profile} authError={authError} dockSlot={batchDock}>
      <div className="disc-head">
        <h1>AI 智能获客</h1>
        <div className="disc-actions">
          <button className={discMode === 'web' ? 'btn-primary' : 'btn-secondary'} type="button" onClick={() => setDiscMode('web')}>
            <Sparkles size={14} /> AI 联网搜索
          </button>
          <button className={discMode === 'master' ? 'btn-primary' : 'btn-secondary'} type="button" onClick={() => setDiscMode('master')}>
            276 万主档匹配
          </button>
          <button className={discMode === 'catalog' ? 'btn-primary' : 'btn-secondary'} type="button" onClick={() => setDiscMode('catalog')}>
            已导入目录 & AI 分析
          </button>
        </div>
      </div>

      {discMode === 'web' && <DiscoveryWebSearchPanel initialQuery={searchParams.get('q') || ''} />}
      {discMode === 'master' && <DiscoveryLocalMatchPanel initialQuery={searchParams.get('q') || ''} />}

      {discMode === 'catalog' && (
        <>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 12, justifyContent: 'flex-end' }}>
            <button className="btn-secondary" type="button" disabled={!items.length || !applied.q || busy || matchBusy} onClick={handleMatchPage}>
              {matchBusy ? '匹配中…' : '本页规则匹配'}
            </button>
            <button className="btn-primary" id="open-ai-confirm" type="button" disabled={!selected.length || selected.length > 20 || busy} onClick={() => aiDialogRef.current?.showModal()}>
              <Sparkles size={15} /> DeepSeek 分析（{selected.length}/20）
            </button>
          </div>

      <form className="filter-bar" onSubmit={onSubmitSearch} aria-label="检索与筛选">
        <div className="filter-main-row">
          <input
            id="disc-q"
            className="filter-in-lg"
            type="search"
            maxLength={160}
            value={filters.q}
            onCompositionStart={() => { imeComposing.current = true; }}
            onCompositionEnd={() => { imeComposing.current = false; }}
            onKeyDown={e => { if (e.key === 'Enter' && (imeComposing.current || e.nativeEvent.isComposing)) e.preventDefault(); }}
            onChange={e => setFilters({ ...filters, q: e.target.value })}
            placeholder="输入产品词、英文品名或 HS Code 候选…"
            aria-label="产品或 HS 候选检索"
          />
          <button className="btn-primary" type="submit" disabled={busy}>
            {busy ? '检索中…' : '检索企业'}
          </button>
        </div>
        <div className="filter-sub-row">
          <input className="filter-in" maxLength={80} value={filters.country} onChange={e => setFilters({ ...filters, country: e.target.value })} placeholder="国家 / 地区" aria-label="国家筛选" />
          <input className="filter-in" maxLength={100} value={filters.industry} onChange={e => setFilters({ ...filters, industry: e.target.value })} placeholder="行业" aria-label="行业筛选" />
          <input className="filter-in" maxLength={253} value={filters.domain} onChange={e => setFilters({ ...filters, domain: e.target.value })} placeholder="官网域名" aria-label="域名筛选" />
          <select className="filter-sel" value={filters.identity_status} onChange={e => setFilters({ ...filters, identity_status: e.target.value })} aria-label="身份状态筛选">
            <option value="">全部身份</option>
            <option value="confirmed">身份已确认</option>
            <option value="candidate">待核验</option>
            <option value="lead">线索</option>
          </select>
          <label className="check-inline">
            <input type="checkbox" checked={filters.favorites} onChange={e => setFilters({ ...filters, favorites: e.target.checked })} />
            仅收藏
          </label>
          <button className="btn-ghost" type="button" onClick={() => { setFilters(EMPTY_FILTERS); void runSearch(EMPTY_FILTERS, 1); }}>
            重置
          </button>
        </div>
      </form>

      {error && <div className="alert-bar" role="alert"><span>{error}</span></div>}

      {!result && busy ? (
        <div className="empty-card"><p role="status">正在检索企业…</p></div>
      ) : !result ? (
        <div className="empty-card">
          <Search size={24} style={{ color: 'var(--secondary)' }} />
          <h3>输入产品开始获客</h3>
          <p>按产品词或 HS 候选检索全球企业，展开核对商业证据。</p>
        </div>
      ) : items.length === 0 ? (
        <div className="empty-card">
          <Search size={24} style={{ color: 'var(--secondary)' }} />
          <h3>未找到匹配企业</h3>
          <p>请放宽筛选条件或尝试英文产品关键词。</p>
        </div>
      ) : !isCompact ? (
        /* Desktop (>=900px): Full-Width 7-Column Power Table + Inline Evidence Ribbon */
        <section className="table-card" aria-label="企业候选对比表" aria-busy={busy}>
          <div className="table-bar">
            <span>共 <strong className="mono">{result.total.toLocaleString()}</strong> 家 · 第 {pageNum}/{totalPages} 页</span>
            <span>{notice || '点击行展开三栏证据带'}</span>
          </div>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th style={{ width: 36 }}>
                    <input
                      type="checkbox"
                      aria-label="全选当前页"
                      checked={items.length > 0 && items.every(c => selected.includes(c.id))}
                      onChange={e => setSelected(e.target.checked ? items.map(c => c.id) : [])}
                    />
                  </th>
                  <th>企业名称与地域</th>
                  <th>主营产品</th>
                  <th>HS 候选</th>
                  <th>贸易记录</th>
                  <th>身份状态</th>
                  <th>AI 费用与状态</th>
                  <th style={{ textAlign: 'right' }}>操作</th>
                </tr>
              </thead>
              <tbody>
                {items.map(c => {
                  const isExp = expandedId === c.id;
                  const isChk = selected.includes(c.id);
                  const m = matches[c.id];
                  const products = m?.evidence_layers?.company_products?.slice(0, 2).join(' / ') || '—';
                  const hsList = m?.hs_candidates ?? [];
                  const tradeCnt = m ? `${m.trade_history.length} 笔企业级` : '—';
                  return (
                    <React.Fragment key={c.id}>
                      <tr className={`lead-row ${isExp ? 'expanded' : ''}`} onClick={e => {
                        if ((e.target as HTMLElement).closest('input,button,a')) return;
                        setExpandedId(isExp ? null : c.id);
                      }}>
                        <td>
                          <input type="checkbox" checked={isChk} aria-label={`选择 ${c.name}`} onChange={e => toggleOne(c.id, e.target.checked)} />
                        </td>
                        <td>
                          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                            <div className="monogram" style={{ width: 30, height: 30, fontSize: 11 }} aria-hidden="true">{initials(c.name)}</div>
                            <div>
                              <strong>{c.name}</strong>
                              <div className="kpi-sub">{c.country || '未知'} · {c.industry || '未知'}{c.domain ? ` · ${c.domain}` : ''}</div>
                            </div>
                          </div>
                        </td>
                        <td>{products}</td>
                        <td>{hsList.length ? hsList.map(h => <span key={h} className="hs-chip">{h}</span>) : '—'}</td>
                        <td>{tradeCnt}</td>
                        <td>
                          <span className={`badge ${identityLevel(c.identity_status)}`}>{identityLabel(c.identity_status)}</span>
                          {crmMap[c.id] && <span className="badge positive" style={{ marginLeft: 4 }}>已入 CRM</span>}
                        </td>
                        <td style={{ fontSize: 12 }}>{renderAiCostSummary(aiMap[c.id])}</td>
                        <td style={{ textAlign: 'right', whiteSpace: 'nowrap' }}>
                          <button className="btn-ghost" type="button" aria-label={`${c.favorite ? '取消收藏' : '收藏'} ${c.name}`} aria-pressed={!!c.favorite} onClick={() => handleFavorite(c)}>
                            <Bookmark size={14} fill={c.favorite ? 'currentColor' : 'none'} />
                          </button>
                          <button className="btn-ghost" type="button" aria-expanded={isExp} onClick={() => setExpandedId(isExp ? null : c.id)}>
                            {isExp ? '收起 ▴' : '证据 ▾'}
                          </button>
                        </td>
                      </tr>
                      {isExp && (
                        <tr className="ribbon-row">
                          <td colSpan={8}>
                            <div className="ribbon" role="region" aria-label={`${c.name} 商业证据带`}>
                              <InlineEvidenceRibbon
                                company={c}
                                profile={profile}
                                match={m}
                                aiResult={aiMap[c.id]}
                                crmCompanyId={crmMap[c.id]}
                                onRequestAi={() => { setSelected([c.id]); aiDialogRef.current?.showModal(); }}
                                onRequestCrm={() => openCrmDialog(c)}
                              />
                            </div>
                          </td>
                        </tr>
                      )}
                    </React.Fragment>
                  );
                })}
              </tbody>
            </table>
          </div>
          <div className="pagination-bar">
            <button className="btn-secondary" type="button" style={{ minHeight: 34 }} disabled={busy || pageNum <= 1} onClick={() => runSearch(applied, pageNum - 1)}>
              <ChevronLeft size={15} /> 上一页
            </button>
            <span className="mono">第 {pageNum} / {totalPages} 页</span>
            <button className="btn-secondary" type="button" style={{ minHeight: 34 }} disabled={busy || pageNum >= totalPages} onClick={() => runSearch(applied, pageNum + 1)}>
              下一页 <ChevronRight size={15} />
            </button>
          </div>
        </section>
      ) : (
        /* Mobile / Tablet (<900px): Dedicated Card List + Vertical Evidence Ribbon (single-mounted!) */
        <section className="mobile-cards" style={{ display: 'flex' }} aria-label="企业候选卡片列表">
          {items.map(c => {
            const isExp = expandedId === c.id;
            const isChk = selected.includes(c.id);
            const m = matches[c.id];
            return (
              <article key={c.id} className={`m-card ${isExp ? 'expanded' : ''}`}>
                <div className="m-card-top">
                  <input type="checkbox" checked={isChk} aria-label={`选择 ${c.name}`} onChange={e => toggleOne(c.id, e.target.checked)} style={{ marginTop: 4 }} />
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, alignItems: 'flex-start', flexWrap: 'wrap' }}>
                      <strong style={{ fontSize: 14, wordBreak: 'break-word' }}>{c.name}</strong>
                      <span className={`badge ${identityLevel(c.identity_status)}`}>{identityLabel(c.identity_status)}</span>
                    </div>
                    <div className="kpi-sub" style={{ marginTop: 2 }}>{c.country || '未知'} · {c.industry || '未知'}</div>
                  </div>
                </div>
                <div className="m-card-foot">
                  <div style={{ fontSize: 12 }}>{renderAiCostSummary(aiMap[c.id])}</div>
                  <div style={{ display: 'flex', gap: 4 }}>
                    <button className="btn-ghost" type="button" aria-label={`收藏 ${c.name}`} aria-pressed={!!c.favorite} onClick={() => handleFavorite(c)}>
                      <Bookmark size={14} fill={c.favorite ? 'currentColor' : 'none'} />
                    </button>
                    <button className="btn-ghost" type="button" aria-expanded={isExp} onClick={() => setExpandedId(isExp ? null : c.id)}>
                      {isExp ? '收起 ▴' : '查看证据 ▾'}
                    </button>
                  </div>
                </div>
                {isExp && (
                  <div className="m-evidence" role="region" aria-label={`${c.name} 商业证据`}>
                    <InlineEvidenceRibbon
                      company={c}
                      profile={profile}
                      match={m}
                      aiResult={aiMap[c.id]}
                      crmCompanyId={crmMap[c.id]}
                      onRequestAi={() => { setSelected([c.id]); aiDialogRef.current?.showModal(); }}
                      onRequestCrm={() => openCrmDialog(c)}
                    />
                  </div>
                )}
              </article>
            );
          })}
          <div className="pagination-bar card" style={{ padding: '10px 14px' }}>
            <button className="btn-secondary" type="button" style={{ minHeight: 34 }} disabled={busy || pageNum <= 1} onClick={() => runSearch(applied, pageNum - 1)}>上一页</button>
            <span className="mono">{pageNum} / {totalPages}</span>
            <button className="btn-secondary" type="button" style={{ minHeight: 34 }} disabled={busy || pageNum >= totalPages} onClick={() => runSearch(applied, pageNum + 1)}>下一页</button>
          </div>
        </section>
      )}

      {/* Explicit DeepSeek Analysis Confirmation Dialog */}
      <dialog ref={aiDialogRef} id="ai-dialog" className="v3-dialog" aria-label="确认 DeepSeek 分析">
        <div className="dlg-head">
          <strong style={{ fontSize: 15 }}>DeepSeek 按需深度分析</strong>
          <button className="kbd-close" type="button" onClick={() => aiDialogRef.current?.close()} aria-label="关闭"><X size={14} /></button>
        </div>
        <div className="dlg-body">
          <p style={{ margin: '0 0 10px', fontSize: 13 }}>本次勾选 <strong>{selected.length}</strong> 家企业（上限 20 家）：</p>
          <ul style={{ margin: '0 0 14px', paddingLeft: 18, fontSize: 13, lineHeight: 1.7 }}>
            <li><strong>{counts.cached} 家（应用缓存复用）</strong>：本次增量费用 <strong>¥0</strong>。</li>
            <li><strong>{counts.completed} 家（本会话已完成）</strong>：再次提交将按后端缓存策略处理。</li>
            <li><strong>{counts.pending} 家（待新调用）</strong>：以接口实际返回的人民币估算与缓存统计为准。</li>
            <li><strong>{counts.blocked} 家（已阻断 · ¥0）</strong>：缺授权或审核证据，不计费。</li>
          </ul>
          {uncertain ? (
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
              <span className="badge caution">上次请求状态未知，已禁止重复提交</span>
              <button className="btn-primary" type="button" disabled={aiBusy} onClick={handleRecover}>
                {aiBusy ? '查询中…' : '查询已有分析'}
              </button>
            </div>
          ) : (
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
              <button className="btn-secondary" type="button" onClick={() => aiDialogRef.current?.close()}>取消</button>
              <button className="btn-primary" type="button" disabled={aiBusy || !selected.length || selected.length > 20} onClick={handleAnalyze}>
                {aiBusy ? '分析中…' : '确认开始分析'}
              </button>
            </div>
          )}
        </div>
      </dialog>

      <WebsiteKnowledgeSection
        enabled={Boolean(profile)}
        initialQuery={searchParams.get('wk_q') || ''}
      />

      {/* B2: Real CRM Promotion Confirmation Dialog (POST /catalog/companies/{id}/crm) */}
      <dialog ref={crmDialogRef} id="crm-dialog" className="v3-dialog" aria-label="确认加入 CRM">
        <div className="dlg-head">
          <strong style={{ fontSize: 15 }}>加入 CRM 客户管理</strong>
          <button className="kbd-close" type="button" onClick={() => crmDialogRef.current?.close()} aria-label="关闭"><X size={14} /></button>
        </div>
        <div className="dlg-body">
          {crmTarget && (
            <>
              <p style={{ margin: '0 0 10px', fontSize: 13 }}>
                确认将 <strong>{crmTarget.name}</strong>（{identityLabel(crmTarget.identity_status)}）转入正式 CRM？
              </p>
              {crmError && (
                <div style={{ marginBottom: 12 }}>
                  <div className="badge danger" role="alert" style={{ whiteSpace: 'normal', marginBottom: 8 }}>{crmError}</div>
                  <label style={{ display: 'flex', flexDirection: 'column', gap: 5, fontSize: 12.5 }}>
                    如后端提示已存在同名 CRM 企业，可填入已有 CRM 企业 UUID 进行关联（可选）：
                    <input className="filter-in" value={crmLinkId} onChange={e => setCrmLinkId(e.target.value)} placeholder="已有 CRM 企业 UUID" />
                  </label>
                </div>
              )}
              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
                <button className="btn-secondary" type="button" onClick={() => crmDialogRef.current?.close()}>取消</button>
                <button className="btn-primary" type="button" disabled={crmBusy} onClick={handleConfirmCrm}>
                  {crmBusy ? '提交中…' : '确认加入 CRM'}
                </button>
              </div>
            </>
          )}
        </div>
      </dialog>
        </>
      )}
    </AppShell>
  );
}
