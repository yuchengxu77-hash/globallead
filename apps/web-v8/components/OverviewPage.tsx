'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { ArrowRight, Clock3, RefreshCw, Search } from 'lucide-react';
import AppShell from './AppShell';
import {
  api,
  ApiError,
  formatDate,
  identityLabel,
  identityLevel,
  initials,
  type Company,
  type CompanyPage,
  type FollowUpTaskPage,
  type OfflineKnowledgeStats,
  type Overview,
  type Profile,
  type UsageCurrent,
} from '../lib/api';

export default function OverviewPage() {
  const router = useRouter();
  const [profile, setProfile] = useState<Profile>();
  const [authError, setAuthError] = useState('');
  const [overview, setOverview] = useState<Overview>();
  const [overviewError, setOverviewError] = useState('');
  const [candidates, setCandidates] = useState<Company[]>([]);
  const [candError, setCandError] = useState('');
  const [tasks, setTasks] = useState<FollowUpTaskPage>();
  const [taskError, setTaskError] = useState('');
  const [usage, setUsage] = useState<UsageCurrent>();
  const [usageError, setUsageError] = useState('');
  const [offlineStats, setOfflineStats] = useState<OfflineKnowledgeStats | null>(null);
  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(true);
  const imeComposing = useRef(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setAuthError('');
    setOverviewError('');
    setCandError('');
    setTaskError('');
    setUsageError('');

    let me: Profile | undefined;
    try {
      me = await api<Profile>('/auth/me');
      setProfile(me);
    } catch (e) {
      setProfile(undefined);
      setAuthError((e as Error).message);
      setLoading(false);
      return;
    }

    const [oRes, cRes, tRes, uRes, wkRes] = await Promise.allSettled([
      api<Overview>('/catalog/overview'),
      api<CompanyPage>('/catalog/companies?page=1&identity_status=candidate'),
      api<FollowUpTaskPage>('/follow-up-tasks?status=todo&page_size=3'),
      api<UsageCurrent>('/usage/current'),
      api<OfflineKnowledgeStats>('/catalog/local/knowledge/offline/stats'),
    ]);

    if (oRes.status === 'fulfilled') setOverview(oRes.value);
    else setOverviewError((oRes.reason as ApiError)?.message ?? '概览加载失败');

    if (cRes.status === 'fulfilled') setCandidates(cRes.value.items.slice(0, 4));
    else setCandError((cRes.reason as ApiError)?.message ?? '候选队列加载失败');

    if (tRes.status === 'fulfilled') setTasks(tRes.value);
    else setTaskError((tRes.reason as ApiError)?.message ?? '跟进任务加载失败');

    if (uRes.status === 'fulfilled') setUsage(uRes.value);
    else setUsageError((uRes.reason as ApiError)?.message ?? '用量加载失败');

    if (wkRes.status === 'fulfilled' && wkRes.value?.available) setOfflineStats(wkRes.value);
    else setOfflineStats(null);

    setLoading(false);
  }, []);

  useEffect(() => {
    document.title = '情报总览 · GlobalLead AI';
    void loadData();
  }, [loadData]);

  function launchSearch(q: string) {
    const trimmed = q.trim();
    router.push(trimmed ? `/discovery?q=${encodeURIComponent(trimmed)}` : '/discovery');
  }

  const aiMetric = usage?.metrics?.ai_analyses;
  const topCountries = overview?.distributions?.country?.slice(0, 5) ?? [];
  const maxCountry = Math.max(...topCountries.map(x => x.count), 1);

  return (
    <AppShell activePage="overview" profile={profile} authError={authError}>
      <section className="hero-shell" aria-label="产品获客入口">
        <h1>输入产品，发现有据可查的全球买家</h1>
        <p className="hero-sub">基于企业目录、关联产品与历史贸易记录筛选潜在客户</p>
        <div className="omnibox">
          <input
            id="hero-q"
            type="search"
            value={query}
            onChange={e => setQuery(e.target.value)}
            onCompositionStart={() => { imeComposing.current = true; }}
            onCompositionEnd={() => { imeComposing.current = false; }}
            onKeyDown={e => {
              if (e.key === 'Enter' && !imeComposing.current && !e.nativeEvent.isComposing) {
                e.preventDefault();
                launchSearch(query);
              }
            }}
            placeholder="输入产品词、英文品名或 HS Code 候选…"
            aria-label="输入产品或 HS 候选"
          />
          <button className="btn-primary" id="hero-go" type="button" onClick={() => launchSearch(query)}>
            开始检索 <ArrowRight size={15} />
          </button>
        </div>
        <div className="chip-list">
          {['Automotive Seat Frame', 'Precision Stamping', 'Ring Blower'].map(term => (
            <button key={term} className="chip" type="button" onClick={() => launchSearch(term)}>
              {term}
            </button>
          ))}
        </div>
      </section>

      {overviewError && (
        <div className="alert-bar" role="alert">
          <span>{overviewError}</span>
          <button className="btn-secondary" type="button" style={{ minHeight: 32 }} onClick={() => void loadData()}>
            <RefreshCw size={14} /> 重试
          </button>
        </div>
      )}

      {/* B3: Zero fabricated sparklines — strictly real metrics & explicit state */}
      <section className="kpi-row" aria-label="核心资产概览">
        <article className="card">
          <div className="kpi-label">企业目录</div>
          <div className="kpi-val">{typeof overview?.company_count === 'number' ? overview.company_count.toLocaleString() : '—'}</div>
          <div className="kpi-sub">{authError ? '未登录' : overviewError ? '加载失败' : overview ? '当前租户已去重' : '暂无数据'}</div>
        </article>
        <article className="card">
          <div className="kpi-label">身份已确认</div>
          <div className="kpi-val">{typeof overview?.valid_enterprises === 'number' ? overview.valid_enterprises.toLocaleString() : '—'}</div>
          <div className="kpi-sub">{authError ? '未登录' : overviewError ? '加载失败' : overview ? '独立身份核验' : '暂无数据'}</div>
        </article>
        <article className="card">
          <div className="kpi-label">待审核队列</div>
          <div className="kpi-val" style={{ color: 'var(--accent)' }}>
            {typeof overview?.pending_review_rows === 'number' ? overview.pending_review_rows.toLocaleString() : '—'}
          </div>
          <div className="kpi-sub">{authError ? '未登录' : overviewError ? '加载失败' : overview ? '待人工复核' : '暂无数据'}</div>
        </article>
        <article className="card">
          <div className="kpi-label">本月 AI 分析</div>
          <div className="kpi-val mono">{aiMetric ? `${aiMetric.used} 次` : '—'}</div>
          <div className="kpi-sub">
            {authError ? '未登录' : usageError ? '加载失败' : aiMetric ? `预留 ${aiMetric.reserved} · 基础检索免费` : '暂无用量'}
          </div>
        </article>
      </section>

      {offlineStats?.available && (
        <section className="card" style={{ marginBottom: 16 }} aria-label="官网离线知识层概览">
          <div className="sec-head" style={{ flexWrap: 'wrap', gap: 8 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
              <h2 style={{ margin: 0 }}>官网知识层（离线只读）</h2>
              <span className="badge positive">官网产品库</span>
            </div>
            <Link href="/discovery?wk_q=valve" className="btn-ghost">进入官网产品搜索 →</Link>
          </div>
          <p className="kpi-sub" style={{ margin: '4px 0 10px' }}>
            已采集 <strong>{offlineStats.companies_total.toLocaleString()}</strong> 家企业 · 有产品{' '}
            <strong>{offlineStats.companies_with_products.toLocaleString()}</strong> 家 · 产品记录{' '}
            <strong>{offlineStats.products_total.toLocaleString()}</strong> 条产品数据（可一键检索并加入 CRM）
          </p>
          <div className="chip-list">
            {['valve', 'pump', 'cnc', 'bearing'].map(term => (
              <button
                key={term}
                type="button"
                className="chip"
                onClick={() => router.push(`/discovery?wk_q=${encodeURIComponent(term)}`)}
              >
                搜官网：{term}
              </button>
            ))}
          </div>
        </section>
      )}

      <div className="overview-grid">
        <section className="card">
          <div className="sec-head">
            <h2>优先核验队列</h2>
            <Link href="/discovery" className="btn-ghost">全部候选 →</Link>
          </div>
          {authError ? (
            <p className="kpi-sub" style={{ margin: 0 }}>请先登录现有账户查看待核验企业。</p>
          ) : loading ? (
            <p className="kpi-sub" role="status" style={{ margin: 0 }}>正在加载…</p>
          ) : candError ? (
            <div className="alert-bar" role="alert" style={{ marginBottom: 0 }}><span>{candError}</span></div>
          ) : candidates.length > 0 ? (
            candidates.map(c => (
              <article key={c.id} className="q-row" onClick={() => router.push(`/discovery?q=${encodeURIComponent(c.name)}`)}>
                <div className="monogram" aria-hidden="true">{initials(c.name)}</div>
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
                    <strong>{c.name}</strong>
                    <span className={`badge ${identityLevel(c.identity_status)}`}>{identityLabel(c.identity_status)}</span>
                  </div>
                  <div className="kpi-sub">{c.country || '未知国家'} · {c.industry || '未知行业'}</div>
                  {c.notes && <p style={{ margin: '4px 0 0', fontSize: 13 }}>{c.notes}</p>}
                </div>
              </article>
            ))
          ) : (
            <div className="empty-card" style={{ border: 'none', boxShadow: 'none', padding: '24px 12px' }}>
              <Search size={22} style={{ color: 'var(--secondary)' }} />
              <h3>暂无待核验候选</h3>
              <p>前往智能获客按产品检索全球潜在买家。</p>
              <Link href="/discovery" className="btn-primary">开始获客</Link>
            </div>
          )}
        </section>

        <aside style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          {topCountries.length > 0 && (
            <section className="card">
              <div className="sec-head"><h2>区域分布</h2><span className="kpi-sub">当前目录</span></div>
              <div className="funnel-list">
                {topCountries.map(item => (
                  <div key={item.value}>
                    <div className="f-top"><span>{item.value || '未知'}</span><strong className="mono">{item.count.toLocaleString()}</strong></div>
                    <div className="f-bar"><span style={{ width: `${Math.max(6, Math.round((item.count / maxCountry) * 100))}%`, background: 'var(--accent)' }} /></div>
                  </div>
                ))}
              </div>
            </section>
          )}

          <section className="card">
            <div className="sec-head">
              <h2 style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}><Clock3 size={16} />待跟进任务</h2>
              <Link href="/crm?tab=tasks" className="link-more">{tasks ? `${tasks.total} 项 →` : '前往 CRM →'}</Link>
            </div>
            {authError ? (
              <p className="kpi-sub" style={{ margin: 0 }}>未登录</p>
            ) : taskError ? (
              <p className="badge danger" role="alert" style={{ margin: 0 }}>{taskError}</p>
            ) : tasks?.items?.length ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10, fontSize: 13 }}>
                {tasks.items.map(t => (
                  <Link key={t.id} href="/crm?tab=tasks" style={{ color: 'inherit', textDecoration: 'none' }}>
                    <strong>{t.title}</strong>
                    <div className="kpi-sub">到期：{formatDate(t.due_at)}</div>
                  </Link>
                ))}
              </div>
            ) : (
              <p className="kpi-sub" style={{ margin: 0 }}>暂无待跟进任务</p>
            )}
          </section>
        </aside>
      </div>
    </AppShell>
  );
}
