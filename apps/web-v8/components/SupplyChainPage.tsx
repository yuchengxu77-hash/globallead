'use client';

import React, { useEffect, useMemo, useState, type FormEvent } from 'react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import {
  ArrowUpRight,
  Building2,
  GitFork,
  Package,
  RotateCcw,
  Search,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import AppShell from './AppShell';
import {
  api,
  ApiError,
  type Company,
  type CompanyPage,
  type Profile,
  type TradeRecordItem,
  type TradeRecordsResponse,
  type TradeRelationshipEdge,
  type TradeRelationshipNode,
  type TradeRelationshipsResponse,
  type TradeScope,
} from '../lib/api';

type PositionedNode = TradeRelationshipNode & { x: number; y: number; lane: 'exporter' | 'product' | 'importer' };

export default function SupplyChainPage() {
  const sp = useSearchParams();
  const initialScope: TradeScope = sp.get('scope') === 'synthetic' ? 'synthetic' : 'authorized_dataset';

  const [profile, setProfile] = useState<Profile>();
  const [authError, setAuthError] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const [scope, setScope] = useState<TradeScope>(initialScope);
  const [hsCode, setHsCode] = useState(sp.get('hs_code') ?? '');
  const [keyword, setKeyword] = useState(sp.get('keyword') ?? '');
  const [country, setCountry] = useState(sp.get('country') ?? '');
  const [direction, setDirection] = useState(sp.get('direction') ?? '');
  const [start, setStart] = useState(sp.get('start') ?? '');
  const [end, setEnd] = useState(sp.get('end') ?? '');
  const [nodeFilter, setNodeFilter] = useState('');
  const [zoom, setZoom] = useState(1);

  const [rel, setRel] = useState<TradeRelationshipsResponse | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [partyRecords, setPartyRecords] = useState<TradeRecordItem[]>([]);
  const [partyBusy, setPartyBusy] = useState(false);
  const [isWide, setIsWide] = useState(true);

  // Admin TradeIdentity mapping state (authorized_dataset only, single-step admin confirmation)
  const [catQuery, setCatQuery] = useState('');
  const [catCandidates, setCatCandidates] = useState<Company[]>([]);
  const [catBusy, setCatBusy] = useState(false);
  const [chosenCatalogId, setChosenCatalogId] = useState('');
  const [mapEvidence, setMapEvidence] = useState('');
  const [mapRole, setMapRole] = useState<'importer' | 'exporter'>('importer');
  const [mapMsg, setMapMsg] = useState('');
  const [mapErr, setMapErr] = useState('');
  const [mapSubmitting, setMapSubmitting] = useState(false);

  useEffect(() => {
    const mq = window.matchMedia('(min-width: 1120px)');
    const sync = () => setIsWide(mq.matches);
    sync();
    mq.addEventListener('change', sync);
    return () => mq.removeEventListener('change', sync);
  }, []);

  async function loadGraph(nextScope = scope) {
    setBusy(true);
    setError('');
    try {
      const me = profile ?? (await api<Profile>('/auth/me'));
      if (!profile) setProfile(me);
      setAuthError('');

      const q = new URLSearchParams({ scope: nextScope });
      if (hsCode.trim()) q.set('hs_code', hsCode.trim());
      if (keyword.trim()) q.set('keyword', keyword.trim());
      if (country.trim()) q.set('country', country.trim().toUpperCase());
      if (direction) q.set('direction', direction);
      if (start) q.set('start', start);
      if (end) q.set('end', end);

      const data = await api<TradeRelationshipsResponse>(`/trade/relationships?${q.toString()}`);
      setRel(data);
      const firstCompany = data.nodes.find(n => n.kind === 'company') ?? data.nodes[0] ?? null;
      setSelectedId(firstCompany ? firstCompany.id : null);
      setPartyRecords([]);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        setAuthError('请先登录企业账户以访问供应链关系分析。');
      } else {
        setError((err as Error).message || '供应链关系数据加载失败');
      }
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    void loadGraph(initialScope);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const nodes = rel?.nodes ?? [];
  const edges = rel?.edges ?? [];

  const nodeMap = useMemo(() => {
    const m = new Map<string, TradeRelationshipNode>();
    for (const n of nodes) m.set(n.id, n);
    return m;
  }, [nodes]);

  const selectedNode = selectedId ? nodeMap.get(selectedId) ?? null : null;

  // Fetch associated trade records when a company node is selected
  useEffect(() => {
    if (!selectedNode || selectedNode.kind !== 'company' || !profile) {
      setPartyRecords([]);
      return;
    }
    let active = true;
    setPartyBusy(true);
    const q = new URLSearchParams({ scope, party: selectedNode.id, page: '1' });
    api<TradeRecordsResponse>(`/trade/records?${q.toString()}`)
      .then(res => { if (active) setPartyRecords(res.items ?? []); })
      .catch(() => { if (active) setPartyRecords([]); })
      .finally(() => { if (active) setPartyBusy(false); });
    return () => { active = false; };
  }, [selectedNode, scope, profile]);

  // Deterministic 3-lane SVG graph layout (Exporter -> Product/HS -> Importer)
  const layout = useMemo(() => {
    const exporters = nodes.filter(n => n.kind === 'company' && n.roles?.includes('exporter'));
    const importers = nodes.filter(n => n.kind === 'company' && n.roles?.includes('importer') && !exporters.some(e => e.id === n.id));
    const products = nodes.filter(n => n.kind === 'product');

    const maxRows = Math.max(exporters.length, products.length, importers.length, 1);
    const rowGap = 86;
    const height = Math.max(260, maxRows * rowGap + 70);
    const width = 760;

    const place = (list: TradeRelationshipNode[], x: number, lane: PositionedNode['lane']): PositionedNode[] =>
      list.map((n, i) => ({
        ...n,
        lane,
        x,
        y: Math.round(((i + 1) * height) / (list.length + 1)),
      }));

    const positioned = [
      ...place(exporters, 120, 'exporter'),
      ...place(products, 380, 'product'),
      ...place(importers, 640, 'importer'),
    ];
    const posMap = new Map(positioned.map(p => [p.id, p]));
    return { width, height, positioned, posMap };
  }, [nodes]);

  const filteredCompanies = useMemo(() => {
    const q = nodeFilter.trim().toLowerCase();
    return nodes
      .filter(n => n.kind === 'company')
      .filter(n => !q || n.label.toLowerCase().includes(q) || (n.country || '').toLowerCase().includes(q));
  }, [nodes, nodeFilter]);

  const relatedEdges: TradeRelationshipEdge[] = useMemo(() => {
    if (!selectedNode) return [];
    return edges.filter(
      e => e.exporter === selectedNode.id || e.importer === selectedNode.id || e.product === selectedNode.id,
    );
  }, [edges, selectedNode]);

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    void loadGraph(scope);
  }

  function switchScope(next: TradeScope) {
    setScope(next);
    setMapMsg('');
    setMapErr('');
    void loadGraph(next);
  }

  async function searchCatalogForMapping() {
    setCatBusy(true);
    setMapErr('');
    try {
      const q = catQuery.trim() || selectedNode?.label || '';
      const res = await api<CompanyPage>(`/catalog/companies?q=${encodeURIComponent(q)}&page=1`);
      setCatCandidates(res.items ?? []);
      if (res.items?.length) setChosenCatalogId(res.items[0].id);
    } catch (err) {
      setMapErr((err as Error).message || '目录企业检索失败');
    } finally {
      setCatBusy(false);
    }
  }

  async function submitIdentityMapping(e: FormEvent) {
    e.preventDefault();
    if (!selectedNode || selectedNode.kind !== 'company' || !partyRecords[0]) return;
    if (!chosenCatalogId || mapEvidence.trim().length < 12) {
      setMapErr('请选择企业目录候选并填写不少于 12 个字符的身份核验依据。');
      return;
    }
    setMapSubmitting(true);
    setMapErr('');
    setMapMsg('');
    try {
      const targetRecord = partyRecords.find(r =>
        mapRole === 'importer' ? r.importer_key === selectedNode.id : r.exporter_key === selectedNode.id
      ) || partyRecords[0];
      await api(`/trade/records/${targetRecord.id}/identity/${mapRole}`, {
        method: 'POST',
        body: JSON.stringify({
          catalog_id: chosenCatalogId,
          evidence: mapEvidence.trim(),
        }),
      });
      setMapMsg('管理员身份映射已确认并持久化，正在刷新关系图谱…');
      setMapEvidence('');
      await loadGraph(scope);
    } catch (err) {
      setMapErr((err as Error).message || '身份映射失败');
    } finally {
      setMapSubmitting(false);
    }
  }

  return (
    <AppShell activePage="supply-chain" profile={profile} authError={authError}>
      <div className="page-head">
        <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
          <h1 style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
            <GitFork size={22} aria-hidden="true" /> Supply Chain Intelligence · 供应链关系分析
          </h1>
          <div className="kpi-sub" style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
            <span>数据源：</span>
            {scope === 'authorized_dataset' ? (
              <span className="badge ok">正式授权贸易关系</span>
            ) : (
              <span className="badge warn" data-testid="sc-synthetic-badge">合成测试关系（synthetic）</span>
            )}
            {rel && (
              <span className="mono">
                · {rel.nodes.length} 节点 · {rel.edges.length} 关系边 · {rel.records} 条贸易记录
              </span>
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
        </div>
      </div>

      {error && (
        <div className="alert-bar" role="alert">
          <span>{error}</span>
          <button type="button" className="btn-secondary" style={{ minHeight: 32 }} onClick={() => void loadGraph(scope)}>
            重试
          </button>
        </div>
      )}

      {/* 3-Panel Responsive Workbench */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: isWide ? 'minmax(250px, 285px) minmax(480px, 1.9fr) minmax(270px, 320px)' : '1fr',
          gap: 16,
          alignItems: 'start',
        }}
      >
        {/* Left Panel: Filters & Entity List */}
        <section className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 12, minWidth: 0 }} aria-label="供应链筛选与企业节点">
          <h2 style={{ margin: 0, fontSize: 15 }}>筛选与贸易实体</h2>
          <form onSubmit={onSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            <input className="filter-in" value={keyword} onChange={e => setKeyword(e.target.value)} placeholder="商品关键词…" aria-label="商品关键词" />
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 90px', gap: 8 }}>
              <input className="filter-in" value={hsCode} onChange={e => setHsCode(e.target.value)} placeholder="HS Code" aria-label="HS编码" />
              <input className="filter-in" maxLength={2} value={country} onChange={e => setCountry(e.target.value.toUpperCase())} placeholder="国家" aria-label="国家代码" />
            </div>
            <select className="filter-sel" value={direction} onChange={e => setDirection(e.target.value)} aria-label="贸易方向">
              <option value="">全部方向</option>
              <option value="import">进口（Import）</option>
              <option value="export">出口（Export）</option>
            </select>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
              <input className="filter-in" type="date" value={start} onChange={e => setStart(e.target.value)} aria-label="开始日期" />
              <input className="filter-in" type="date" value={end} onChange={e => setEnd(e.target.value)} aria-label="结束日期" />
            </div>
            <button type="submit" className="btn-primary" disabled={busy || !profile} style={{ minHeight: 34 }}>
              <Search size={14} aria-hidden="true" /> {busy ? '构建图谱…' : '更新关系网络'}
            </button>
          </form>

          <input
            className="filter-in"
            type="search"
            value={nodeFilter}
            onChange={e => setNodeFilter(e.target.value)}
            placeholder="定位当前图谱企业…"
            aria-label="过滤企业节点"
          />

          <div style={{ display: 'flex', flexDirection: 'column', gap: 6, maxHeight: 340, overflowY: 'auto' }}>
            {filteredCompanies.length === 0 ? (
              <p className="kpi-sub" style={{ margin: 0 }}>当前筛选条件下无企业节点。</p>
            ) : (
              filteredCompanies.map(n => {
                const active = selectedId === n.id;
                return (
                  <button
                    key={n.id}
                    type="button"
                    onClick={() => setSelectedId(n.id)}
                    style={{
                      textAlign: 'left',
                      padding: '8px 10px',
                      borderRadius: 10,
                      border: `1px solid ${active ? 'var(--accent)' : 'var(--border)'}`,
                      background: active ? 'var(--accent-soft)' : 'var(--surface-2)',
                      color: 'var(--text)',
                      cursor: 'pointer',
                      display: 'flex',
                      flexDirection: 'column',
                      gap: 3,
                    }}
                  >
                    <div style={{ fontWeight: 600, fontSize: 13, overflowWrap: 'anywhere' }}>{n.label}</div>
                    <div className="kpi-sub" style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                      <span>{n.country || '—'}</span>
                      <span>·</span>
                      <span>{(n.roles || []).map(r => (r === 'importer' ? '进口商' : '出口商')).join(' / ')}</span>
                    </div>
                  </button>
                );
              })
            )}
          </div>
        </section>

        {/* Center Panel: Real Interactive SVG Supply Chain Graph */}
        <section className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 12, minWidth: 0, gridColumn: 'span 1' }} aria-label="供应链关系图谱">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
            <h2 style={{ margin: 0, fontSize: 15 }}>贸易关系网络图谱</h2>
            <div style={{ display: 'flex', gap: 4 }}>
              <button type="button" className="icon-pill" aria-label="放大图谱" onClick={() => setZoom(z => Math.min(1.6, +(z + 0.15).toFixed(2)))}>
                <ZoomIn size={14} />
              </button>
              <button type="button" className="icon-pill" aria-label="缩小图谱" onClick={() => setZoom(z => Math.max(0.65, +(z - 0.15).toFixed(2)))}>
                <ZoomOut size={14} />
              </button>
              <button type="button" className="icon-pill" aria-label="重置缩放" onClick={() => setZoom(1)}>
                <RotateCcw size={14} />
              </button>
            </div>
          </div>

          {busy && !rel ? (
            <div className="empty-card"><p role="status">正在构建真实供应链图谱…</p></div>
          ) : nodes.length === 0 ? (
            <div className="empty-card">
              <GitFork size={24} style={{ color: 'var(--secondary)' }} />
              <h3>暂无供应链关系数据</h3>
              <p>
                {scope === 'authorized_dataset'
                  ? '当前租户尚未导入正式授权贸易数据；可切换「合成测试数据」查看 QA 关系网络。'
                  : '请放宽筛选条件以查看贸易关系图谱。'}
              </p>
            </div>
          ) : (
            <div style={{ width: '100%', overflowX: 'auto', borderRadius: 12, background: 'var(--surface-2)', border: '1px solid var(--border)', padding: 8 }}>
              <svg
                viewBox={`0 0 ${layout.width} ${layout.height}`}
                style={{ width: `${Math.round(100 * zoom)}%`, minWidth: zoom > 1 ? 520 : 0, height: 'auto', display: 'block' }}
                role="img"
                aria-label="出口商、商品编码与进口商贸易关系图"
              >
                {/* Lane headers */}
                <text x="120" y="22" textAnchor="middle" fill="var(--secondary)" fontSize="11" fontWeight="600">出口商 / 供应商</text>
                <text x="380" y="22" textAnchor="middle" fill="var(--secondary)" fontSize="11" fontWeight="600">商品 / HS Code</text>
                <text x="640" y="22" textAnchor="middle" fill="var(--secondary)" fontSize="11" fontWeight="600">进口商 / 采购商</text>

                {/* Edges: Exporter -> Product -> Importer */}
                {edges.map((e, idx) => {
                  const exp = layout.posMap.get(e.exporter);
                  const prod = layout.posMap.get(e.product);
                  const imp = layout.posMap.get(e.importer);
                  if (!exp || !prod || !imp) return null;
                  const hi = selectedId === e.exporter || selectedId === e.importer || selectedId === e.product;
                  const stroke = hi ? 'var(--accent)' : 'var(--border-strong, #94a3b8)';
                  const opacity = hi ? 0.95 : 0.45;
                  return (
                    <g key={`${e.exporter}-${e.importer}-${e.product}-${idx}`}>
                      <path
                        d={`M ${exp.x + 86} ${exp.y} C ${exp.x + 150} ${exp.y}, ${prod.x - 110} ${prod.y}, ${prod.x - 58} ${prod.y}`}
                        fill="none"
                        stroke={stroke}
                        strokeWidth={hi ? 2.4 : 1.5}
                        opacity={opacity}
                      />
                      <path
                        d={`M ${prod.x + 58} ${prod.y} C ${prod.x + 110} ${prod.y}, ${imp.x - 150} ${imp.y}, ${imp.x - 86} ${imp.y}`}
                        fill="none"
                        stroke={stroke}
                        strokeWidth={hi ? 2.4 : 1.5}
                        opacity={opacity}
                      />
                    </g>
                  );
                })}

                {/* Nodes */}
                {layout.positioned.map(n => {
                  const active = selectedId === n.id;
                  const isProd = n.kind === 'product';
                  const boxW = isProd ? 116 : 172;
                  const boxH = 44;
                  const shortLabel = n.label.length > 20 ? n.label.slice(0, 19) + '…' : n.label;
                  return (
                    <g
                      key={n.id}
                      transform={`translate(${n.x - boxW / 2}, ${n.y - boxH / 2})`}
                      style={{ cursor: 'pointer' }}
                      onClick={() => setSelectedId(n.id)}
                    >
                      <rect
                        width={boxW}
                        height={boxH}
                        rx={10}
                        fill={active ? 'var(--accent)' : 'var(--surface)'}
                        stroke={active ? 'var(--accent)' : 'var(--border)'}
                        strokeWidth={active ? 2 : 1.2}
                      />
                      <text
                        x={boxW / 2}
                        y={19}
                        textAnchor="middle"
                        fill={active ? '#ffffff' : 'var(--text)'}
                        fontSize="12"
                        fontWeight="600"
                      >
                        {isProd ? `HS ${shortLabel}` : shortLabel}
                      </text>
                      <text
                        x={boxW / 2}
                        y={34}
                        textAnchor="middle"
                        fill={active ? 'rgba(255,255,255,0.85)' : 'var(--secondary)'}
                        fontSize="10"
                      >
                        {isProd ? (n.version || 'HS') : `${n.country || '—'} · ${n.lane === 'exporter' ? '出口商' : '进口商'}`}
                      </text>
                    </g>
                  );
                })}
              </svg>
            </div>
          )}
        </section>

        {/* Right Panel: Selected Node & Trade Partner Details */}
        <section className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 12, minWidth: 0 }} aria-label="节点关系详情">
          <h2 style={{ margin: 0, fontSize: 15 }}>企业与关系详情</h2>
          {!selectedNode ? (
            <p className="kpi-sub" style={{ margin: 0 }}>点击图谱或左侧列表中的节点查看贸易关系详情。</p>
          ) : (
            <>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                {selectedNode.kind === 'product' ? <Package size={16} /> : <Building2 size={16} />}
                <strong style={{ fontSize: 15, overflowWrap: 'anywhere' }}>
                  {selectedNode.kind === 'product' ? `HS ${selectedNode.label}` : selectedNode.label}
                </strong>
                {selectedNode.country && <span className="badge">{selectedNode.country}</span>}
              </div>

              {selectedNode.kind === 'company' && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 6, fontSize: 12 }}>
                  <div className="kpi-sub">
                    角色：{(selectedNode.roles || []).map(r => (r === 'importer' ? '进口商' : '出口商')).join(' / ') || '—'}
                  </div>
                  <div className="kpi-sub mono" style={{ overflowWrap: 'anywhere' }}>
                    贸易实体哈希：{selectedNode.id.slice(0, 16)}…
                  </div>
                  {selectedNode.catalog_id ? (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                      <span className="badge ok" style={{ alignSelf: 'flex-start' }}>Verified · 已关联正式目录</span>
                      <Link
                        href={`/companies/${encodeURIComponent(selectedNode.catalog_id)}`}
                        className="btn-primary"
                        style={{ minHeight: 34, fontSize: 12, display: 'inline-flex', alignItems: 'center', gap: 4, alignSelf: 'flex-start' }}
                      >
                        进入企业深度画像 <ArrowUpRight size={13} />
                      </Link>
                    </div>
                  ) : (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                      <span className="badge warn" style={{ alignSelf: 'flex-start' }} data-testid="identity-unmatched-badge">
                        {catCandidates.length > 0 ? 'Candidate Found · 待管理员确认' : 'Unmatched · 未关联正式目录'}
                      </span>
                      <div className="kpi-sub" style={{ padding: '8px 10px', borderRadius: 8, background: 'var(--surface-2)' }}>
                        未关联正式目录 UUID（不混用贸易哈希与目录 ID）。
                        <Link href="/database" style={{ color: 'var(--accent)', marginLeft: 4 }}>前往企业数据库检索 →</Link>
                      </div>
                      {scope === 'synthetic' ? (
                        <div className="kpi-sub" style={{ fontSize: 12 }}>
                          合成贸易实体禁止关联正式目录（后端契约拒绝 422）。
                        </div>
                      ) : profile?.role === 'admin' ? (
                        <form onSubmit={submitIdentityMapping} style={{ display: 'flex', flexDirection: 'column', gap: 8, padding: 10, borderRadius: 10, border: '1px solid var(--border)' }} aria-label="管理员身份映射">
                          <div style={{ fontWeight: 600, fontSize: 12 }}>管理员人工确认映射（直接写入 TradeIdentity）</div>
                          <div style={{ display: 'flex', gap: 6 }}>
                            <input
                              className="filter-in"
                              style={{ flex: 1, minHeight: 30, fontSize: 12 }}
                              value={catQuery}
                              onChange={e => setCatQuery(e.target.value)}
                              placeholder="检索企业目录候选…"
                              aria-label="检索目录企业"
                            />
                            <button type="button" className="btn-secondary" style={{ minHeight: 30, fontSize: 12 }} disabled={catBusy} onClick={() => void searchCatalogForMapping()}>
                              {catBusy ? '检索中…' : '查目录'}
                            </button>
                          </div>
                          {catCandidates.length > 0 && (
                            <select className="filter-sel" style={{ minHeight: 30, fontSize: 12 }} value={chosenCatalogId} onChange={e => setChosenCatalogId(e.target.value)} aria-label="选择目录企业">
                              {catCandidates.map(c => (
                                <option key={c.id} value={c.id}>{c.name}（{c.country || '—'}）</option>
                              ))}
                            </select>
                          )}
                          <select className="filter-sel" style={{ minHeight: 30, fontSize: 12 }} value={mapRole} onChange={e => setMapRole(e.target.value as 'importer' | 'exporter')} aria-label="交易角色">
                            <option value="importer">进口商（importer）</option>
                            <option value="exporter">出口商（exporter）</option>
                          </select>
                          <input
                            className="filter-in"
                            style={{ minHeight: 30, fontSize: 12 }}
                            value={mapEvidence}
                            onChange={e => setMapEvidence(e.target.value)}
                            placeholder="填写身份核验依据（至少 12 字）…"
                            aria-label="身份核验依据"
                          />
                          {mapErr && <div className="badge danger">{mapErr}</div>}
                          {mapMsg && <div className="badge ok">{mapMsg}</div>}
                          <button type="submit" className="btn-primary" style={{ minHeight: 32, fontSize: 12 }} disabled={mapSubmitting || !chosenCatalogId || partyRecords.length === 0}>
                            {mapSubmitting ? '提交中…' : '确认建立 TradeIdentity 映射'}
                          </button>
                        </form>
                      ) : null}
                    </div>
                  )}
                </div>
              )}

              <div>
                <div className="kpi-label" style={{ marginBottom: 6 }}>关联贸易边（{relatedEdges.length}）</div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                  {relatedEdges.map((e, i) => (
                    <div key={i} className="card" style={{ padding: 8, fontSize: 12 }}>
                      <div style={{ fontWeight: 600 }}>
                        {nodeMap.get(e.exporter)?.label || e.exporter.slice(0, 8)} → {nodeMap.get(e.importer)?.label || e.importer.slice(0, 8)}
                      </div>
                      <div className="kpi-sub mono">{e.product} · {e.records} 笔记录</div>
                    </div>
                  ))}
                </div>
              </div>

              {selectedNode.kind === 'company' && (
                <div>
                  <div className="kpi-label" style={{ marginBottom: 6 }}>关联贸易记录（{partyRecords.length}）</div>
                  {partyBusy ? (
                    <p className="kpi-sub" style={{ margin: 0 }}>正在查询关联贸易记录…</p>
                  ) : partyRecords.length === 0 ? (
                    <p className="kpi-sub" style={{ margin: 0 }}>暂无记录。</p>
                  ) : (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 6, maxHeight: 220, overflowY: 'auto' }}>
                      {partyRecords.slice(0, 10).map(r => (
                        <div key={r.id} className="card" style={{ padding: 8, fontSize: 12 }}>
                          <div style={{ fontWeight: 600 }}>{r.product}</div>
                          <div className="kpi-sub mono">HS {r.hs_code} · {r.origin} → {r.destination} · {r.trade_date}</div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </>
          )}
        </section>
      </div>
    </AppShell>
  );
}
