'use client';

import React, { useState, type FormEvent } from 'react';
import Link from 'next/link';
import { ArrowUpRight, Layers, Plus, Search } from 'lucide-react';
import { api, type CrmCompany, type LocalMatchItem, type LocalMatchResponse } from '../../lib/api';

const QUICK = ['valve', 'pump', 'bearing', 'seat frame', 'brake'];

export default function DiscoveryLocalMatchPanel({ initialQuery = '' }: { initialQuery?: string }) {
  const [product, setProduct] = useState(initialQuery);
  const [country, setCountry] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [res, setRes] = useState<LocalMatchResponse | null>(null);
  const [adding, setAdding] = useState('');
  const [added, setAdded] = useState<Record<string, string>>({});

  async function runMatch(p: string, c: string) {
    const trimmed = p.trim();
    if (!trimmed || busy) return;
    setBusy(true);
    setError('');
    try {
      const data = await api<LocalMatchResponse>('/catalog/local/match', {
        method: 'POST',
        body: JSON.stringify({ product: trimmed, country: c.trim(), limit: 30 }),
      });
      setRes(data);
    } catch (err) {
      setError((err as Error).message || '276 万主档智能匹配失败');
    } finally {
      setBusy(false);
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    void runMatch(product, country);
  }

  async function handleAddCrm(item: LocalMatchItem, cid: string) {
    setAdding(cid);
    setError('');
    try {
      const co = await api<CrmCompany>('/companies', {
        method: 'POST',
        body: JSON.stringify({
          name: item.name || item.company_name || cid,
          domain: item.domain || null,
          country: item.country || '',
          industry: item.industry || '',
          notes: (item.reason || '').slice(0, 400),
        }),
      });
      setAdded(prev => ({ ...prev, [cid]: co.id }));
    } catch (err) {
      setError((err as Error).message || '加入 CRM 失败');
    } finally {
      setAdding('');
    }
  }

  const items = res?.items ?? res?.matches ?? [];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <section className="card" style={{ padding: 18, display: 'flex', flexDirection: 'column', gap: 12 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
          <h2 style={{ margin: 0, fontSize: 16, display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <Layers size={16} aria-hidden="true" /> 276 万全球企业主档智能匹配
          </h2>
          <span className="kpi-sub">秒级检索本地 276 万企业与 1,417 万联系人库，直达企业画像与邮箱</span>
        </div>

        <form onSubmit={handleSubmit} style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <input className="filter-in" style={{ flex: '1 1 240px' }} value={product} onChange={e => setProduct(e.target.value)} placeholder="输入产品关键词（如 valve、pump、seat frame）…" />
          <input className="filter-in" style={{ width: 150 }} value={country} onChange={e => setCountry(e.target.value)} placeholder="国家代码（如 DE）" />
          <button type="submit" className="btn-primary" disabled={busy || !product.trim()}>
            <Search size={14} /> {busy ? '匹配中…' : '智能匹配'}
          </button>
        </form>

        <div className="chip-list">
          {QUICK.map(term => (
            <button key={term} type="button" className="chip" onClick={() => { setProduct(term); void runMatch(term, country); }}>
              {term}
            </button>
          ))}
        </div>
      </section>

      {error && <div className="alert-bar" role="alert" style={{ marginBottom: 0 }}><span>{error}</span></div>}

      {res && (
        <section className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 12 }}>
          <strong style={{ fontSize: 14 }}>共匹配 {res.total ?? items.length} 家企业（展示前 {items.length} 家）</strong>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(min(100%, 300px), 1fr))', gap: 12 }}>
            {items.map((item, idx) => {
              const cid = item.canonical_id || item.id || item.company_id || `m-${idx}`;
              const crmId = added[cid];
              return (
                <article key={cid} className="card" style={{ padding: 14, display: 'flex', flexDirection: 'column', gap: 6 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', gap: 6, alignItems: 'flex-start' }}>
                    <strong style={{ fontSize: 14, overflowWrap: 'anywhere' }}>{item.name || item.company_name || cid}</strong>
                    {item.country && <span className="badge">{item.country}</span>}
                  </div>
                  <div className="kpi-sub">{item.domain || '—'} · {item.industry || '制造业'}</div>
                  <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 'auto', paddingTop: 6 }}>
                    <Link href={`/companies/${encodeURIComponent(cid)}`} className="btn-secondary" style={{ minHeight: 30, fontSize: 12 }}>
                      画像与邮箱 <ArrowUpRight size={12} />
                    </Link>
                    {crmId ? (
                      <Link href={`/companies/${encodeURIComponent(crmId)}`} className="btn-ghost" style={{ minHeight: 30, fontSize: 12 }}>已入 CRM</Link>
                    ) : (
                      <button type="button" className="btn-primary" style={{ minHeight: 30, fontSize: 12 }} disabled={adding === cid} onClick={() => void handleAddCrm(item, cid)}>
                        <Plus size={12} /> 加入 CRM
                      </button>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        </section>
      )}
    </div>
  );
}
