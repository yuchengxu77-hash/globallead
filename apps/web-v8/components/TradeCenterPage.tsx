'use client';

import React, { useEffect, useMemo, useState, type FormEvent } from 'react';
import Link from 'next/link';
import {
  ArrowRight,
  Bell,
  ChevronDown,
  ChevronUp,
  FileSearch,
  GitFork,
  Search,
  Ship,
  Sparkles,
  Trash2,
  TrendingUp,
} from 'lucide-react';
import AppShell from './AppShell';
import {
  api,
  ApiError,
  formatDate,
  type Profile,
  type TradeAlertItem,
  type TradeEvidenceItem,
  type TradeRecordItem,
  type TradeRecordsResponse,
  type TradeRelationshipsResponse,
  type TradeRuleScoreResponse,
  type TradeScope,
  type TradeSubscriptionItem,
  type TradeTrendPoint,
} from '../lib/api';

type TradeTab = 'records' | 'trends' | 'monitor';

function buildParams(opts: {
  scope: TradeScope;
  hs_code: string;
  keyword: string;
  country: string;
  direction: string;
  start: string;
  end: string;
  party: string;
  page?: number;
}) {
  const sp = new URLSearchParams();
  sp.set('scope', opts.scope);
  if (opts.hs_code.trim()) sp.set('hs_code', opts.hs_code.trim());
  if (opts.keyword.trim()) sp.set('keyword', opts.keyword.trim());
  if (opts.country.trim()) sp.set('country', opts.country.trim().toUpperCase());
  if (opts.direction) sp.set('direction', opts.direction);
  if (opts.start) sp.set('start', opts.start);
  if (opts.end) sp.set('end', opts.end);
  if (opts.party.trim()) sp.set('party', opts.party.trim());
  if (opts.page !== undefined) sp.set('page', String(opts.page));
  return sp.toString();
}

export default function TradeCenterPage() {
  const [profile, setProfile] = useState<Profile>();
  const [authError, setAuthError] = useState('');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [isCompact, setIsCompact] = useState(false);

  const [scope, setScope] = useState<TradeScope>('authorized_dataset');
  const [tab, setTab] = useState<TradeTab>('records');
  const [keyword, setKeyword] = useState('');
  const [hsCode, setHsCode] = useState('');
  const [country, setCountry] = useState('');
  const [direction, setDirection] = useState('');
  const [start, setStart] = useState('');
  const [end, setEnd] = useState('');
  const [party, setParty] = useState('');
  const [partyLabel, setPartyLabel] = useState('');
  const [page, setPage] = useState(1);

  const [recordsRes, setRecordsRes] = useState<TradeRecordsResponse | null>(null);
  const [relRes, setRelRes] = useState<TradeRelationshipsResponse | null>(null);
  const [trends, setTrends] = useState<TradeTrendPoint[]>([]);
  const [subs, setSubs] = useState<TradeSubscriptionItem[]>([]);
  const [alerts, setAlerts] = useState<TradeAlertItem[]>([]);

  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [evidenceMap, setEvidenceMap] = useState<Record<string, TradeEvidenceItem[]>>({});
  const [scoreMap, setScoreMap] = useState<Record<string, TradeRuleScoreResponse>>({});
  const [scoreBusyId, setScoreBusyId] = useState<string | null>(null);

  useEffect(() => {
    const mq = window.matchMedia('(max-width: 899px)');
    const sync = () => setIsCompact(mq.matches);
    sync();
    mq.addEventListener('change', sync);
    return () => mq.removeEventListener('change', sync);
  }, []);

  async function fetchTradeData(nextScope = scope, nextPage = page, nextParty = party) {
    setBusy(true);
    setError('');
    try {
      const me = profile ?? (await api<Profile>('/auth/me'));
      if (!profile) setProfile(me);
      setAuthError('');

      const qRec = buildParams({
        scope: nextScope, hs_code: hsCode, keyword, country, direction, start, end, party: nextParty, page: nextPage,
      });
      const qAgg = buildParams({
        scope: nextScope, hs_code: hsCode, keyword, country, direction, start, end, party: nextParty,
      });

      const [r, rel, tr, sb, al] = await Promise.allSettled([
        api<TradeRecordsResponse>(`/trade/records?${qRec}`),
        api<TradeRelationshipsResponse>(`/trade/relationships?${qAgg}`),
        api<TradeTrendPoint[]>(`/trade/trends?${qAgg}`),
        api<TradeSubscriptionItem[]>('/trade/subscriptions'),
        api<TradeAlertItem[]>('/trade/alerts?page=1'),
      ]);

      if (r.status === 'fulfilled') setRecordsRes(r.value);
      else setError((r.reason as Error)?.message || '贸易记录查询失败');

      if (rel.status === 'fulfilled') setRelRes(rel.value);
      if (tr.status === 'fulfilled') setTrends(tr.value);
      if (sb.status === 'fulfilled') setSubs(sb.value);
      if (al.status === 'fulfilled') setAlerts(al.value);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        setAuthError('请先登录企业账户以访问海关数据中心。');
      } else {
        setError((err as Error).message || '加载贸易数据失败');
      }
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    void fetchTradeData('authorized_dataset', 1, '');
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    setPage(1);
    void fetchTradeData(scope, 1, party);
  }

  function switchScope(next: TradeScope) {
    setScope(next);
    setPage(1);
    setParty('');
    setPartyLabel('');
    setExpandedId(null);
    void fetchTradeData(next, 1, '');
  }

  function drillParty(key: string, label: string) {
    setParty(key);
    setPartyLabel(label);
    setPage(1);
    void fetchTradeData(scope, 1, key);
  }

  function clearParty() {
    setParty('');
    setPartyLabel('');
    setPage(1);
    void fetchTradeData(scope, 1, '');
  }

  async function toggleExpand(rec: TradeRecordItem) {
    if (expandedId === rec.id) {
      setExpandedId(null);
      return;
    }
    setExpandedId(rec.id);
    if (!evidenceMap[rec.id]) {
      try {
        const ev = await api<TradeEvidenceItem[]>(`/trade/records/${rec.id}/evidence`);
        setEvidenceMap(prev => ({ ...prev, [rec.id]: ev }));
      } catch {
        setEvidenceMap(prev => ({ ...prev, [rec.id]: [] }));
      }
    }
  }

  async function runRuleScore(rec: TradeRecordItem, role: 'importer' | 'exporter') {
    setScoreBusyId(rec.id);
    setError('');
    try {
      const res = await api<TradeRuleScoreResponse>(`/trade/records/${rec.id}/score`, {
        method: 'POST',
        body: JSON.stringify({
          product: keyword.trim() || rec.product || 'industrial parts',
          role,
          explain_with_deepseek: false, // Phase 1 strictly free rule scoring (¥0)
        }),
      });
      setScoreMap(prev => ({ ...prev, [rec.id]: res }));
      setNotice('规则评分已完成（¥0，未调用付费大模型）。');
    } catch (err) {
      setError((err as Error).message || '规则评分失败');
    } finally {
      setScoreBusyId(null);
    }
  }

  async function createSubscription() {
    setError('');
    try {
      const payload: Record<string, string> = { scope };
      if (hsCode.trim()) payload.hs_code = hsCode.trim();
      if (keyword.trim()) payload.keyword = keyword.trim();
      if (country.trim()) payload.country = country.trim().toUpperCase();
      if (direction) payload.direction = direction;
      if (start) payload.start = start;
      if (end) payload.end = end;
      if (party.trim()) payload.party = party.trim();
      const created = await api<TradeSubscriptionItem>('/trade/subscriptions', {
        method: 'POST',
        body: JSON.stringify(payload),
      });
      setSubs(prev => (prev.some(s => s.id === created.id) ? prev : [created, ...prev]));
      setNotice('已保存当前条件至商机监控订阅。');
    } catch (err) {
      setError((err as Error).message || '创建订阅失败');
    }
  }

  async function deleteSubscription(id: string) {
    try {
      await api(`/trade/subscriptions/${id}`, { method: 'DELETE' });
      setSubs(prev => prev.filter(s => s.id !== id));
    } catch (err) {
      setError((err as Error).message || '删除订阅失败');
    }
  }

  async function markAlertRead(id: string) {
    try {
      await api(`/trade/alerts/${id}/read`, { method: 'POST' });
      setAlerts(prev => prev.map(a => (a.id === id ? { ...a, read_at: new Date().toISOString() } : a)));
    } catch (err) {
      setError((err as Error).message || '标记已读失败');
    }
  }

  const items = recordsRes?.items ?? [];
  const companyNodes = useMemo(() => (relRes?.nodes ?? []).filter(n => n.kind === 'company'), [relRes]);
  const importerCount = useMemo(() => companyNodes.filter(n => n.roles?.includes('importer')).length, [companyNodes]);
  const exporterCount = useMemo(() => companyNodes.filter(n => n.roles?.includes('exporter')).length, [companyNodes]);
  const hsNodesCount = useMemo(() => (relRes?.nodes ?? []).filter(n => n.kind === 'product').length, [relRes]);
  const maxTrendRecs = useMemo(() => Math.max(1, ...trends.map(t => t.records)), [trends]);

  const supplyChainHref = `/supply-chain?scope=${encodeURIComponent(scope)}${hsCode.trim() ? `&hs_code=${encodeURIComponent(hsCode.trim())}` : ''}${keyword.trim() ? `&keyword=${encodeURIComponent(keyword.trim())}` : ''}`;

  return (
    <AppShell activePage="trade" profile={profile} authError={authError}>
      <div className="page-head">
        <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
          <h1 style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
            <Ship size={22} aria-hidden="true" /> Trade Intelligence · 海关数据中心
          </h1>
          <div className="kpi-sub" style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
            <span>当前数据源：</span>
            {scope === 'authorized_dataset' ? (
              <span className="badge ok">正式授权贸易数据（authorized_dataset）</span>
            ) : (
              <span className="badge warn" data-testid="trade-synthetic-badge">合成测试数据（synthetic · 仅作联调与演示）</span>
            )}
          </div>
        </div>

        <div className="action-row">
          <button
            type="button"
            className={scope === 'authorized_dataset' ? 'btn-primary' : 'btn-secondary'}
            onClick={() => switchScope('authorized_dataset')}
          >
            正式授权数据
          </button>
          <button
            type="button"
            className={scope === 'synthetic' ? 'btn-primary' : 'btn-secondary'}
            onClick={() => switchScope('synthetic')}
          >
            合成测试数据
          </button>
          <Link href={supplyChainHref} className="btn-secondary" style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <GitFork size={14} aria-hidden="true" /> 供应链图谱 <ArrowRight size={13} aria-hidden="true" />
          </Link>
        </div>
      </div>

      {error && (
        <div className="alert-bar" role="alert">
          <span>{error}</span>
          <button type="button" className="btn-secondary" style={{ minHeight: 32 }} onClick={() => void fetchTradeData(scope, page, party)}>
            重试
          </button>
        </div>
      )}
      {notice && (
        <div className="card" style={{ padding: '10px 14px', marginBottom: 14, display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }} role="status">
          <span style={{ fontSize: 13 }}>{notice}</span>
          <button type="button" className="btn-ghost" style={{ minHeight: 28, fontSize: 12 }} onClick={() => setNotice('')}>关闭</button>
        </div>
      )}

      {/* Real-Data KPI Row */}
      <section className="kpi-row" aria-label="贸易数据总览">
        <article className="card">
          <div className="kpi-label">匹配贸易记录</div>
          <div className="kpi-val mono">{relRes ? relRes.records.toLocaleString() : items.length}</div>
          <div className="kpi-sub">{recordsRes?.has_more ? '第 ' + page + ' 页 · 仍有更多' : '当前筛选范围真实统计'}</div>
        </article>
        <article className="card">
          <div className="kpi-label">进口商 / 出口商</div>
          <div className="kpi-val mono">{relRes ? `${importerCount} / ${exporterCount}` : '—'}</div>
          <div className="kpi-sub">基于贸易关系去重实体</div>
        </article>
        <article className="card">
          <div className="kpi-label">HS Code 覆盖</div>
          <div className="kpi-val mono">{relRes ? hsNodesCount : '—'}</div>
          <div className="kpi-sub">HS 仅作文本/编码候选检索</div>
        </article>
        <article className="card">
          <div className="kpi-label">商机订阅 / 提醒</div>
          <div className="kpi-val mono">{`${subs.length} / ${alerts.length}`}</div>
          <div className="kpi-sub">当前用户租户内增量监控</div>
        </article>
      </section>

      {/* Filter Bar */}
      <form className="filter-bar" onSubmit={onSubmit} role="search" aria-label="海关贸易检索">
        <div className="filter-main-row">
          <input
            className="filter-in-lg"
            type="search"
            value={keyword}
            onChange={e => setKeyword(e.target.value)}
            placeholder="输入商品名称关键词（如 seat frame、valve）…"
            aria-label="商品关键词"
          />
          <button type="submit" className="btn-primary" disabled={busy || !profile}>
            <Search size={15} aria-hidden="true" /> {busy ? '查询中…' : '检索贸易记录'}
          </button>
        </div>
        <div className="filter-sub-row">
          <input className="filter-in" value={hsCode} onChange={e => setHsCode(e.target.value)} placeholder="HS Code（如 870829）" aria-label="HS编码" />
          <input className="filter-in" maxLength={2} value={country} onChange={e => setCountry(e.target.value.toUpperCase())} placeholder="国家 ISO-2（如 DE / CN）" aria-label="国家代码" />
          <select className="filter-sel" value={direction} onChange={e => setDirection(e.target.value)} aria-label="贸易方向">
            <option value="">全部方向</option>
            <option value="import">进口（Import）</option>
            <option value="export">出口（Export）</option>
          </select>
          <input className="filter-in" type="date" value={start} onChange={e => setStart(e.target.value)} aria-label="开始日期" />
          <input className="filter-in" type="date" value={end} onChange={e => setEnd(e.target.value)} aria-label="结束日期" />
          <button
            type="button"
            className="btn-ghost"
            onClick={() => {
              setKeyword(''); setHsCode(''); setCountry(''); setDirection(''); setStart(''); setEnd(''); setParty(''); setPartyLabel(''); setPage(1);
              void fetchTradeData(scope, 1, '');
            }}
          >
            重置
          </button>
        </div>
        {party && (
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginTop: 8, flexWrap: 'wrap' }}>
            <span className="badge ok">已锁定贸易方：{partyLabel || party.slice(0, 12)}</span>
            <button type="button" className="btn-ghost" style={{ minHeight: 28, fontSize: 12 }} onClick={clearParty}>清除贸易方筛选</button>
          </div>
        )}
      </form>

      {/* Sub-view Switch */}
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 14 }} role="tablist" aria-label="贸易分析视图">
        <button type="button" role="tab" aria-selected={tab === 'records'} className={tab === 'records' ? 'btn-primary' : 'btn-secondary'} onClick={() => setTab('records')}>
          <FileSearch size={14} aria-hidden="true" /> 贸易记录与 HS 获客
        </button>
        <button type="button" role="tab" aria-selected={tab === 'trends'} className={tab === 'trends' ? 'btn-primary' : 'btn-secondary'} onClick={() => setTab('trends')}>
          <TrendingUp size={14} aria-hidden="true" /> 采购趋势分析（{trends.length} 个月）
        </button>
        <button type="button" role="tab" aria-selected={tab === 'monitor'} className={tab === 'monitor' ? 'btn-primary' : 'btn-secondary'} onClick={() => setTab('monitor')}>
          <Bell size={14} aria-hidden="true" /> 商机监控（{subs.length} 订阅 / {alerts.length} 提醒）
        </button>
      </div>

      {/* Tab 1: Trade Records */}
      {tab === 'records' && (
        busy && !recordsRes ? (
          <div className="empty-card"><p role="status">正在加载贸易记录…</p></div>
        ) : items.length === 0 ? (
          <div className="empty-card">
            <Ship size={24} style={{ color: 'var(--secondary)' }} />
            <h3>当前条件下暂无贸易记录</h3>
            <p>
              {scope === 'authorized_dataset'
                ? '当前租户尚未导入已授权的正式海关贸易记录。可切换至「合成测试数据」查看 QA 样例，或放宽筛选条件。'
                : '请调整 HS Code、商品关键词或时间范围后重新检索。'}
            </p>
          </div>
        ) : !isCompact ? (
          <section className="table-card" aria-label="企业级贸易记录表">
            <div className="table-bar">
              <span>第 <strong className="mono">{page}</strong> 页 · 本页 <strong className="mono">{items.length}</strong> 条企业级贸易记录</span>
              <span>点击进口商 / 出口商可按贸易伙伴下钻；点击行展开来源证据与规则评分（¥0）</span>
            </div>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>商品与 HS Code</th>
                    <th>进口商（目的国）</th>
                    <th>出口商（起运国）</th>
                    <th>方向</th>
                    <th>贸易日期</th>
                    <th>来源范围</th>
                    <th style={{ textAlign: 'right' }}>详情</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map(rec => {
                    const isExp = expandedId === rec.id;
                    const evList = evidenceMap[rec.id];
                    const sc = scoreMap[rec.id];
                    return (
                      <React.Fragment key={rec.id}>
                        <tr className={`lead-row ${isExp ? 'expanded' : ''}`}>
                          <td>
                            <div style={{ fontWeight: 600 }}>{rec.product}</div>
                            <div className="kpi-sub mono">{rec.hs_version} · HS {rec.hs_code}</div>
                          </td>
                          <td>
                            <button
                              type="button"
                              className="btn-ghost"
                              style={{ padding: '2px 6px', minHeight: 28, textAlign: 'left', fontWeight: 600 }}
                              onClick={() => drillParty(rec.importer_key, rec.importer)}
                            >
                              {rec.importer}
                            </button>
                            <div className="kpi-sub">{rec.destination}</div>
                          </td>
                          <td>
                            <button
                              type="button"
                              className="btn-ghost"
                              style={{ padding: '2px 6px', minHeight: 28, textAlign: 'left' }}
                              onClick={() => drillParty(rec.exporter_key, rec.exporter)}
                            >
                              {rec.exporter}
                            </button>
                            <div className="kpi-sub">{rec.origin}</div>
                          </td>
                          <td><span className="badge">{rec.direction === 'import' ? '进口' : '出口'}</span></td>
                          <td className="mono">{rec.trade_date}</td>
                          <td>
                            <span className={`badge ${rec.scope === 'authorized_dataset' ? 'ok' : 'warn'}`}>
                              {rec.scope === 'authorized_dataset' ? '正式授权' : '合成测试'}
                            </span>
                          </td>
                          <td style={{ textAlign: 'right' }}>
                            <button
                              type="button"
                              className="btn-secondary"
                              style={{ minHeight: 30, padding: '4px 10px', fontSize: 12, display: 'inline-flex', alignItems: 'center', gap: 4 }}
                              onClick={() => void toggleExpand(rec)}
                            >
                              {isExp ? <>收起 <ChevronUp size={13} /></> : <>证据与评分 <ChevronDown size={13} /></>}
                            </button>
                          </td>
                        </tr>
                        {isExp && (
                          <tr className="ribbon-row">
                            <td colSpan={7}>
                              <div className="ribbon" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: 14 }}>
                                <div>
                                  <div className="kpi-label" style={{ marginBottom: 6 }}>来源溯源证据</div>
                                  {!evList ? (
                                    <p className="kpi-sub">正在读取来源证据…</p>
                                  ) : evList.length === 0 ? (
                                    <p className="kpi-sub">暂无附加批次定位记录</p>
                                  ) : (
                                    <ul style={{ margin: 0, paddingLeft: 16, fontSize: 12, display: 'flex', flexDirection: 'column', gap: 4 }}>
                                      {evList.slice(0, 5).map((ev, i) => (
                                        <li key={`${ev.batch_id}-${i}`}>
                                          <strong>{ev.source?.label || ev.source?.type}</strong> · 行 {ev.line} · <code>{ev.locator}</code>（{formatDate(ev.ingested_at)}）
                                        </li>
                                      ))}
                                    </ul>
                                  )}
                                </div>
                                <div>
                                  <div className="kpi-label" style={{ marginBottom: 6 }}>规则评分（第一阶段 · ¥0，不调用 DeepSeek）</div>
                                  <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 8 }}>
                                    <button
                                      type="button"
                                      className="btn-secondary"
                                      style={{ minHeight: 30, fontSize: 12 }}
                                      disabled={scoreBusyId === rec.id}
                                      onClick={() => void runRuleScore(rec, 'importer')}
                                    >
                                      <Sparkles size={13} /> 评估进口商（¥0）
                                    </button>
                                    <button
                                      type="button"
                                      className="btn-secondary"
                                      style={{ minHeight: 30, fontSize: 12 }}
                                      disabled={scoreBusyId === rec.id}
                                      onClick={() => void runRuleScore(rec, 'exporter')}
                                    >
                                      评估出口商（¥0）
                                    </button>
                                  </div>
                                  {sc && (
                                    <div style={{ fontSize: 12 }}>
                                      <div>版本：<code className="mono">{sc.version}</code> · 范围：{sc.scope}</div>
                                      <div className="mono" style={{ marginTop: 4 }}>
                                        {Object.entries(sc.scores || {}).map(([k, v]) => `${k}: ${v}`).join(' · ')}
                                      </div>
                                    </div>
                                  )}
                                </div>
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
            <div className="pager">
              <button type="button" className="btn-secondary" disabled={page <= 1 || busy} onClick={() => { const p = page - 1; setPage(p); void fetchTradeData(scope, p, party); }}>
                上一页
              </button>
              <span className="kpi-sub mono">第 {page} 页</span>
              <button type="button" className="btn-secondary" disabled={!recordsRes?.has_more || busy} onClick={() => { const p = page + 1; setPage(p); void fetchTradeData(scope, p, party); }}>
                下一页
              </button>
            </div>
          </section>
        ) : (
          <section style={{ display: 'flex', flexDirection: 'column', gap: 12 }} aria-label="移动端贸易记录卡片">
            {items.map(rec => (
              <article key={rec.id} className="card" style={{ padding: 14, display: 'flex', flexDirection: 'column', gap: 8 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8 }}>
                  <div style={{ minWidth: 0 }}>
                    <div style={{ fontWeight: 600, overflowWrap: 'anywhere' }}>{rec.product}</div>
                    <div className="kpi-sub mono">{rec.hs_version} · HS {rec.hs_code} · {rec.trade_date}</div>
                  </div>
                  <span className={`badge ${rec.scope === 'authorized_dataset' ? 'ok' : 'warn'}`} style={{ flexShrink: 0 }}>
                    {rec.scope === 'authorized_dataset' ? '正式授权' : '合成测试'}
                  </span>
                </div>
                <div className="kpi-sub">进口商：{rec.importer}（{rec.destination}）</div>
                <div className="kpi-sub">出口商：{rec.exporter}（{rec.origin}）</div>
                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                  <button type="button" className="btn-secondary" style={{ minHeight: 32, fontSize: 12 }} onClick={() => drillParty(rec.importer_key, rec.importer)}>
                    查看进口商关系
                  </button>
                  <button type="button" className="btn-secondary" style={{ minHeight: 32, fontSize: 12 }} onClick={() => void runRuleScore(rec, 'importer')}>
                    规则评分（¥0）
                  </button>
                </div>
              </article>
            ))}
          </section>
        )
      )}

      {/* Tab 2: Purchase Trends */}
      {tab === 'trends' && (
        <section className="card" style={{ padding: 18, display: 'flex', flexDirection: 'column', gap: 14 }} aria-label="采购趋势分析">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
            <h2 style={{ margin: 0, fontSize: 16 }}>月度采购频率与规模变化</h2>
            <span className="kpi-sub">基于真实筛选结果按月聚合（上限 5,000 条）</span>
          </div>
          {trends.length === 0 ? (
            <p className="kpi-sub" style={{ margin: 0 }}>当前筛选条件下无月度贸易趋势数据。</p>
          ) : (
            <>
              {trends.length < 2 && (
                <div className="badge warn" style={{ alignSelf: 'flex-start' }}>
                  样本不足（仅 {trends.length} 个月），暂无法形成连续环比趋势
                </div>
              )}
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {trends.map(pt => {
                  const pct = Math.max(8, Math.round((pt.records / maxTrendRecs) * 100));
                  const qtyStr = Object.entries(pt.quantity || {}).map(([u, v]) => `${v} ${u}`).join(' / ');
                  const amtStr = Object.entries(pt.amount || {}).map(([c, v]) => `${v} ${c}`).join(' / ');
                  const delta = pt.change ? (pt.change.records >= 0 ? `+${pt.change.records}` : `${pt.change.records}`) : '—';
                  return (
                    <div key={pt.month} style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, fontSize: 13, flexWrap: 'wrap' }}>
                        <strong className="mono">{pt.month}</strong>
                        <span className="kpi-sub mono">
                          {pt.records} 笔（环比 {delta}）{qtyStr ? ` · 数量 ${qtyStr}` : ''}{amtStr ? ` · 金额 ${amtStr}` : ''}
                        </span>
                      </div>
                      <div style={{ height: 8, borderRadius: 99, background: 'var(--surface-2)', overflow: 'hidden' }}>
                        <div style={{ width: `${pct}%`, height: '100%', background: 'var(--accent)', borderRadius: 99 }} />
                      </div>
                    </div>
                  );
                })}
              </div>
            </>
          )}
        </section>
      )}

      {/* Tab 3: Opportunity Monitoring (Subscriptions & Alerts) */}
      {tab === 'monitor' && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 340px), 1fr))', gap: 16 }}>
          <section className="card" style={{ padding: 18, display: 'flex', flexDirection: 'column', gap: 12 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
              <h2 style={{ margin: 0, fontSize: 16 }}>商机监控订阅（{subs.length}/25）</h2>
              <button type="button" className="btn-primary" style={{ minHeight: 32, fontSize: 12 }} disabled={!profile} onClick={() => void createSubscription()}>
                订阅当前筛选条件
              </button>
            </div>
            {subs.length === 0 ? (
              <p className="kpi-sub" style={{ margin: 0 }}>暂无订阅。配置 HS Code 或关键词后点击「订阅当前筛选条件」即可监听新导入记录。</p>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                {subs.map(s => (
                  <div key={s.id} className="card" style={{ padding: 10, display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                    <div style={{ fontSize: 12, overflowWrap: 'anywhere' }}>
                      <span className={`badge ${s.scope === 'authorized_dataset' ? 'ok' : 'warn'}`} style={{ marginRight: 6 }}>
                        {s.scope === 'authorized_dataset' ? '正式授权' : '合成测试'}
                      </span>
                      <span className="mono">{Object.entries(s.filters || {}).map(([k, v]) => `${k}=${v}`).join(' · ') || '全部记录'}</span>
                    </div>
                    <button type="button" className="btn-ghost" aria-label="删除订阅" style={{ minHeight: 28, padding: 4 }} onClick={() => void deleteSubscription(s.id)}>
                      <Trash2 size={14} />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="card" style={{ padding: 18, display: 'flex', flexDirection: 'column', gap: 12 }}>
            <h2 style={{ margin: 0, fontSize: 16 }}>新增贸易提醒（{alerts.length}）</h2>
            {alerts.length === 0 ? (
              <p className="kpi-sub" style={{ margin: 0 }}>暂无新增贸易记录提醒。新批次导入命中订阅规则时将自动在此展示。</p>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                {alerts.map(a => (
                  <div key={a.id} className="card" style={{ padding: 10, display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                    <div style={{ fontSize: 12 }}>
                      <div><strong>{a.trade.product}</strong> · HS {a.trade.hs_code}</div>
                      <div className="kpi-sub">{a.trade.importer} ← {a.trade.exporter} · {a.trade.trade_date}</div>
                    </div>
                    {a.read_at ? (
                      <span className="badge">已读</span>
                    ) : (
                      <button type="button" className="btn-secondary" style={{ minHeight: 28, fontSize: 12 }} onClick={() => void markAlertRead(a.id)}>
                        标为已读
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>
      )}
    </AppShell>
  );
}
