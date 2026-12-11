'use client';

import React, { useCallback, useEffect, useState } from 'react';
import { Plus, Search, Users } from 'lucide-react';
import {
  api,
  formatDate,
  type CrmCompany,
  type CrmContact,
  type CrmContactPage,
  type CrmTaskItem,
  type OutreachDraftItem,
  type Profile,
} from '../../lib/api';
import { ELIGIBILITY_LABELS, VERIFICATION_LABELS, eligibilityBadgeClass } from '../../lib/crm-types';
import CRMContactCreateForm from './CRMContactCreateForm';
import CRMContactDetailPanel from './CRMContactDetailPanel';

type Props = {
  profile?: Profile;
  companies: CrmCompany[];
  drafts: OutreachDraftItem[];
  tasks: CrmTaskItem[];
  initialCompanyId?: string;
  openCreateSignal?: number;
  onRefreshGlobal: () => Promise<void>;
  onNotice: (msg: string) => void;
  onError: (msg: string) => void;
};

export default function CRMContactsTab({
  profile, companies, drafts, tasks, initialCompanyId, openCreateSignal,
  onRefreshGlobal, onNotice, onError,
}: Props) {
  const [items, setItems] = useState<CrmContact[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  const [q, setQ] = useState('');
  const [companyFilter, setCompanyFilter] = useState(initialCompanyId || '');
  const [titleFilter, setTitleFilter] = useState('');
  const [verFilter, setVerFilter] = useState('');
  const [showArchived, setShowArchived] = useState(false);
  const [selectedId, setSelectedId] = useState('');
  const [showCreate, setShowCreate] = useState(false);

  useEffect(() => {
    if (initialCompanyId) setCompanyFilter(initialCompanyId);
  }, [initialCompanyId]);

  useEffect(() => {
    if (openCreateSignal && openCreateSignal > 0) setShowCreate(true);
  }, [openCreateSignal]);

  const loadContacts = useCallback(async () => {
    setLoading(true);
    try {
      const sp = new URLSearchParams({ page: String(page), page_size: '20', archived: String(showArchived) });
      if (q.trim()) sp.set('q', q.trim());
      if (companyFilter) sp.set('company_id', companyFilter);
      if (titleFilter.trim()) sp.set('job_title', titleFilter.trim());
      if (verFilter) sp.set('verification', verFilter);
      const res = await api<CrmContactPage>(`/contacts?${sp.toString()}`);
      setItems(res.items || []);
      setTotal(res.total || 0);
      if (!selectedId && res.items?.[0]) setSelectedId(res.items[0].id);
    } catch (err) {
      onError((err as Error).message || '加载联系人列表失败');
    } finally {
      setLoading(false);
    }
  }, [page, showArchived, q, companyFilter, titleFilter, verFilter, selectedId, onError]);

  useEffect(() => {
    void loadContacts();
  }, [loadContacts]);

  const coMap = new Map(companies.map(c => [c.id, c.name]));

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <section className="card" style={{ padding: 14, display: 'flex', flexDirection: 'column', gap: 10 }}>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
          <input className="filter-in" style={{ flex: '1 1 180px' }} value={q} onChange={e => { setQ(e.target.value); setPage(1); }} placeholder="搜索姓名或邮箱…" aria-label="搜索联系人" />
          <input className="filter-in" style={{ flex: '1 1 140px' }} value={titleFilter} onChange={e => { setTitleFilter(e.target.value); setPage(1); }} placeholder="职位筛选…" aria-label="职位筛选" />
          <select className="filter-sel" value={companyFilter} onChange={e => { setCompanyFilter(e.target.value); setPage(1); }} aria-label="按企业筛选">
            <option value="">全部 CRM 企业</option>
            {companies.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          <select className="filter-sel" value={verFilter} onChange={e => { setVerFilter(e.target.value); setPage(1); }} aria-label="邮箱核验状态">
            <option value="">全部核验状态</option>
            <option value="verified">已核验</option>
            <option value="unverified">待核验</option>
            <option value="unknown">未核验</option>
            <option value="invalid">无效</option>
            <option value="opted_out">已退出</option>
          </select>
          <label style={{ fontSize: 13, display: 'inline-flex', alignItems: 'center', gap: 4 }}>
            <input type="checkbox" checked={showArchived} onChange={e => { setShowArchived(e.target.checked); setPage(1); }} /> 已归档
          </label>
          <button type="button" className="btn-primary" onClick={() => setShowCreate(v => !v)}>
            <Plus size={14} /> {showCreate ? '收起表单' : '新增联系人'}
          </button>
        </div>

        {showCreate && (
          <CRMContactCreateForm
            companies={companies}
            initialCompanyId={companyFilter || initialCompanyId}
            onError={onError}
            onCreated={async created => {
              setShowCreate(false);
              setSelectedId(created.id);
              onNotice('联系人已创建；来源与联系许可独立于官网采集许可。');
              await loadContacts();
              await onRefreshGlobal();
            }}
          />
        )}
      </section>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 320px), 1fr))', gap: 16, alignItems: 'start' }}>
        <section className="card" style={{ padding: 14, display: 'flex', flexDirection: 'column', gap: 8 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <h3 style={{ margin: 0, fontSize: 15, display: 'inline-flex', alignItems: 'center', gap: 6 }}><Users size={15} /> 联系人列表（{total}）</h3>
            {total > 20 && (
              <div style={{ display: 'flex', gap: 6 }}>
                <button type="button" className="btn-ghost" style={{ minHeight: 28, fontSize: 12 }} disabled={page <= 1} onClick={() => setPage(p => p - 1)}>上一页</button>
                <button type="button" className="btn-ghost" style={{ minHeight: 28, fontSize: 12 }} disabled={page * 20 >= total} onClick={() => setPage(p => p + 1)}>下一页</button>
              </div>
            )}
          </div>
          {loading ? (
            <p className="kpi-sub" role="status" style={{ margin: 0 }}>正在加载联系人…</p>
          ) : items.length === 0 ? (
            <div className="kpi-sub" style={{ padding: 12 }}><Search size={14} /> 暂无符合条件的联系人。</div>
          ) : (
            items.map(c => (
              <button
                key={c.id}
                type="button"
                onClick={() => setSelectedId(c.id)}
                style={{
                  textAlign: 'left', padding: 10, borderRadius: 10, cursor: 'pointer', color: 'var(--text)',
                  border: `1px solid ${selectedId === c.id ? 'var(--accent)' : 'var(--border)'}`,
                  background: selectedId === c.id ? 'var(--accent-soft)' : 'var(--surface-2)',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', gap: 6, flexWrap: 'wrap', alignItems: 'center' }}>
                  <strong style={{ fontSize: 13 }}>{c.full_name || '（未命名）'}</strong>
                  <span className={eligibilityBadgeClass(c.email_eligibility)}>{ELIGIBILITY_LABELS[c.email_eligibility || ''] || VERIFICATION_LABELS[c.verification_status] || c.verification_status}</span>
                </div>
                <div className="kpi-sub" style={{ marginTop: 3 }}>{coMap.get(c.company_id) || c.company_id.slice(0, 8)} · {c.job_title || '未填职位'}</div>
                <div className="kpi-sub">{c.business_email || '无邮箱'} · {c.phone || '无电话'} · {formatDate(c.updated_at)}</div>
              </button>
            ))
          )}
        </section>

        {selectedId ? (
          <CRMContactDetailPanel
            contactId={selectedId}
            companyName={coMap.get(items.find(x => x.id === selectedId)?.company_id || '') || '所属企业'}
            profile={profile}
            drafts={drafts}
            tasks={tasks}
            onRefresh={async () => { await loadContacts(); await onRefreshGlobal(); }}
            onNotice={onNotice}
            onError={onError}
          />
        ) : (
          <section className="card" style={{ padding: 16 }}>
            <p className="kpi-sub" style={{ margin: 0 }}>选择左侧联系人查看详情、核验记录与联系偏好。</p>
          </section>
        )}
      </div>
    </div>
  );
}
