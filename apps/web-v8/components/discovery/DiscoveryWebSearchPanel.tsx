'use client';

import React, { useState, type FormEvent } from 'react';
import Link from 'next/link';
import { ExternalLink, Globe, Plus, Search, Sparkles } from 'lucide-react';
import { api, safeUrl, type CrmCompany } from '../../lib/api';
import { isLikelyCompanyDomain, type BuyerRole } from '../../lib/web-search-filter';

type ScreenedCompany = {
  domain: string;
  url: string;
  company_name: string;
  company_type: string;
  country: string;
  summary: string;
  ai_verified_official: boolean;
};

type CompanyWebSearchResponse = {
  query_sent: string;
  companies: ScreenedCompany[];
  filtered_out: number;
  total_raw: number;
  search_cost_cny: string | null;
};

const EXAMPLES = [
  { product: 'industrial valve', country: 'Germany', role: 'manufacturer' as BuyerRole },
  { product: 'automotive seat frame', country: 'USA', role: 'manufacturer' as BuyerRole },
  { product: 'hydraulic pump', country: 'Italy', role: 'importer' as BuyerRole },
  { product: 'precision bearing', country: 'Japan', role: 'manufacturer' as BuyerRole },
];

const TYPE_LABELS: Record<string, string> = {
  manufacturer: '制造商/工厂',
  oem: 'OEM 厂商',
  importer: '进口商/买家',
  distributor: '授权经销',
};

export default function DiscoveryWebSearchPanel({ initialQuery = '' }: { initialQuery?: string }) {
  const [product, setProduct] = useState(initialQuery);
  const [country, setCountry] = useState('');
  const [role, setRole] = useState<BuyerRole>('manufacturer');
  const [count, setCount] = useState(20);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [res, setRes] = useState<CompanyWebSearchResponse | null>(null);
  const [adding, setAdding] = useState('');
  const [addedMap, setAddedMap] = useState<Record<string, string>>({});

  async function runWebSearch(p: string, c: string, r: BuyerRole) {
    if (!p.trim() || busy) return;
    setBusy(true);
    setError('');
    try {
      const data = await api<CompanyWebSearchResponse>('/deepseek/search-companies', {
        method: 'POST',
        body: JSON.stringify({ product: p.trim(), country: c.trim(), role: r, count }),
      });
      setRes(data);
    } catch (err) {
      setError((err as Error).message || 'AI 联网搜企业失败');
    } finally {
      setBusy(false);
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    void runWebSearch(product, country, role);
  }

  async function handleAddCrm(item: ScreenedCompany) {
    setAdding(item.domain);
    setError('');
    try {
      const co = await api<CrmCompany>('/companies', {
        method: 'POST',
        body: JSON.stringify({
          name: item.company_name || item.domain,
          domain: item.domain,
          country: item.country || country.trim(),
          industry: product.trim(),
          notes: (item.summary || item.url || '').slice(0, 500),
        }),
      });
      setAddedMap(prev => ({ ...prev, [item.domain]: co.id }));
    } catch (err) {
      setError((err as Error).message || '加入 CRM 失败');
    } finally {
      setAdding('');
    }
  }

  const visible = (res?.companies ?? []).filter(c => isLikelyCompanyDomain(c.domain, c.company_name));
  const totalFiltered = (res?.total_raw ?? 0) - visible.length;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <section className="card" style={{ padding: 18, display: 'flex', flexDirection: 'column', gap: 12 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
          <h2 style={{ margin: 0, fontSize: 16, display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <Sparkles size={16} aria-hidden="true" /> DeepSeek AI 实时联网搜企业官网
          </h2>
          <span className="kpi-sub">AI 联网检索 + DeepSeek-Flash 自动甄别剔除代理平台、黄页目录与榜单文章</span>
        </div>

        <form onSubmit={handleSubmit} style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <input className="filter-in" style={{ flex: '1 1 220px' }} value={product} onChange={e => setProduct(e.target.value)} placeholder="产品词（如 industrial valve / 阀门）…" aria-label="产品关键词" />
          <input className="filter-in" style={{ width: 140 }} value={country} onChange={e => setCountry(e.target.value)} placeholder="国家（如 Germany）" aria-label="目标国家" />
          <select className="filter-sel" value={role} onChange={e => setRole(e.target.value as BuyerRole)} aria-label="目标企业角色">
            <option value="manufacturer">制造商 / OEM 工厂</option>
            <option value="importer">采购商 / 进口商</option>
            <option value="distributor">授权经销商</option>
            <option value="any">不限企业官网</option>
          </select>
          <select className="filter-sel" value={count} onChange={e => setCount(Number(e.target.value))} aria-label="检索规模">
            <option value={15}>15 条</option>
            <option value={20}>20 条</option>
            <option value={30}>30 条</option>
          </select>
          <button type="submit" className="btn-primary" disabled={busy || !product.trim()}>
            <Search size={14} /> {busy ? 'AI 联网甄别中…' : 'AI 联网搜企业'}
          </button>
        </form>

        <div className="chip-list">
          {EXAMPLES.map(ex => (
            <button key={`${ex.country}-${ex.product}`} type="button" className="chip" onClick={() => { setProduct(ex.product); setCountry(ex.country); setRole(ex.role); void runWebSearch(ex.product, ex.country, ex.role); }}>
              {ex.country} · {ex.product}
            </button>
          ))}
        </div>
        {res?.query_sent && <div className="kpi-sub">实际联网检索式：<code className="mono">{res.query_sent}</code></div>}
      </section>

      {error && <div className="alert-bar" role="alert" style={{ marginBottom: 0 }}><span>{error}</span></div>}

      {res && (
        <section className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
            <strong style={{ fontSize: 14 }}>
              AI 甄别出 {visible.length} 家真实企业官网{totalFiltered > 0 ? `（已自动剔除 ${totalFiltered} 个代理/黄页/平台/榜单站点）` : ''}
            </strong>
            {res.search_cost_cny && <span className="badge mono">搜索费用：¥{res.search_cost_cny} CNY</span>}
          </div>

          {visible.length === 0 ? (
            <p className="kpi-sub" style={{ margin: 0 }}>本轮检索结果经 AI 甄别均为目录/代理页，建议输入更具体的英文细分产品词（如 ball valve、check valve）。</p>
          ) : (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(min(100%, 320px), 1fr))', gap: 12 }}>
              {visible.map(item => {
                const crmId = addedMap[item.domain];
                const href = safeUrl(item.url || item.domain);
                return (
                  <article key={item.domain} className="card" style={{ padding: 14, display: 'flex', flexDirection: 'column', gap: 8 }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, alignItems: 'flex-start' }}>
                      <strong style={{ fontSize: 14, overflowWrap: 'anywhere' }}>{item.company_name}</strong>
                      <span className="badge positive" style={{ flexShrink: 0 }}>
                        {TYPE_LABELS[item.company_type] || '企业官网'}
                      </span>
                    </div>
                    <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', alignItems: 'center' }}>
                      {href && (
                        <a href={href} target="_blank" rel="noopener noreferrer" className="kpi-sub" style={{ color: 'var(--accent)', display: 'inline-flex', alignItems: 'center', gap: 4, overflowWrap: 'anywhere' }}>
                          <Globe size={12} /> {item.domain} <ExternalLink size={11} />
                        </a>
                      )}
                      {item.country && <span className="kpi-sub">· {item.country}</span>}
                    </div>
                    {item.summary && <p className="kpi-sub" style={{ margin: 0, lineHeight: 1.5, overflowWrap: 'anywhere' }}>{item.summary}</p>}
                    <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 'auto', paddingTop: 4 }}>
                      {crmId ? (
                        <Link href={`/companies/${encodeURIComponent(crmId)}`} className="btn-secondary" style={{ minHeight: 30, fontSize: 12 }}>
                          已入 CRM · 查看画像 →
                        </Link>
                      ) : (
                        <button type="button" className="btn-primary" style={{ minHeight: 30, fontSize: 12 }} disabled={adding === item.domain} onClick={() => void handleAddCrm(item)}>
                          <Plus size={13} /> {adding === item.domain ? '加入中…' : '一键加入 CRM'}
                        </button>
                      )}
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </section>
      )}
    </div>
  );
}
