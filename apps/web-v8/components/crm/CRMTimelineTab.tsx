'use client';

import React, { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Activity, Plus } from 'lucide-react';
import {
  api,
  formatDate,
  type CrmCompany,
  type CrmContact,
  type CustomerActivityItem,
  type CustomerActivityPage,
} from '../../lib/api';
import { ACTIVITY_TYPE_LABELS, toAwareIso } from '../../lib/crm-types';

type Props = {
  companies?: CrmCompany[];
  contacts?: CrmContact[];
  fixedCompanyId?: string;
  initialCompanyId?: string;
  onNotice?: (msg: string) => void;
  onError?: (msg: string) => void;
};

const MANUAL_TYPES = [
  { value: 'external_contact', label: '外部联系（电话/展会/拜访）' },
  { value: 'reply_recorded', label: '邮件回复记录' },
  { value: 'meeting', label: '视频/现场会议' },
  { value: 'materials_prepared', label: '商务资料准备' },
  { value: 'follow_up_later', label: '后续跟进备注' },
  { value: 'note', label: '其他已发生业务记录' },
] as const;

export default function CRMTimelineTab({
  companies = [],
  contacts = [],
  fixedCompanyId,
  initialCompanyId,
  onNotice,
  onError,
}: Props) {
  const [companyId, setCompanyId] = useState(fixedCompanyId || initialCompanyId || companies[0]?.id || '');
  const [items, setItems] = useState<CustomerActivityItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [localError, setLocalError] = useState('');

  const [actType, setActType] = useState<string>('external_contact');
  const [contactId, setContactId] = useState('');
  const [desc, setDesc] = useState('');
  const [occurredAt, setOccurredAt] = useState('');

  const activeCompanyId = fixedCompanyId || companyId || companies[0]?.id || '';

  useEffect(() => {
    if (!fixedCompanyId && initialCompanyId) setCompanyId(initialCompanyId);
  }, [fixedCompanyId, initialCompanyId]);

  const loadActivities = useCallback(async (cid: string, p: number) => {
    if (!cid) return;
    setLoading(true);
    setLocalError('');
    try {
      const res = await api<CustomerActivityPage>(`/companies/${cid}/activities?page=${p}&page_size=20`);
      setItems(res.items || []);
      setTotal(res.total || 0);
    } catch (err) {
      const msg = (err as Error).message || '加载客户活动时间线失败';
      setLocalError(msg);
      onError?.(msg);
    } finally {
      setLoading(false);
    }
  }, [onError]);

  useEffect(() => {
    if (activeCompanyId) void loadActivities(activeCompanyId, page);
  }, [activeCompanyId, page, loadActivities]);

  async function handleAdd(e: FormEvent) {
    e.preventDefault();
    if (!activeCompanyId || !desc.trim()) return;
    setBusy(true);
    setLocalError('');
    onError?.('');
    try {
      await api(`/companies/${activeCompanyId}/activities`, {
        method: 'POST',
        body: JSON.stringify({
          contact_id: contactId || null,
          related_draft_id: null,
          activity_type: actType,
          description: desc.trim(),
          activity_at: toAwareIso(occurredAt),
        }),
      });
      setDesc('');
      setOccurredAt('');
      onNotice?.('已记录人工客户活动（source_type=manual）。');
      setPage(1);
      await loadActivities(activeCompanyId, 1);
    } catch (err) {
      const msg = (err as Error).message || '记录活动失败（活动时间不能晚于当前时间）';
      setLocalError(msg);
      onError?.(msg);
    } finally {
      setBusy(false);
    }
  }

  const companyContacts = contacts.filter(c => c.company_id === activeCompanyId && !c.archived);

  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 320px), 1fr))', gap: 16, alignItems: 'start' }}>
      <section className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 10 }}>
        <h3 style={{ margin: 0, fontSize: 15, display: 'inline-flex', alignItems: 'center', gap: 6 }}>
          <Plus size={15} aria-hidden="true" /> 记录人工沟通活动（manual）
        </h3>
        <p className="kpi-sub" style={{ margin: 0 }}>
          记录已发生的电话、邮件回复、会议或展会沟通纪要。
        </p>
        {!fixedCompanyId && (
          <select
            className="filter-sel"
            aria-label="选择活动所属企业"
            value={activeCompanyId}
            onChange={e => { setCompanyId(e.target.value); setPage(1); setContactId(''); }}
          >
            {companies.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
        )}
        <form onSubmit={handleAdd} style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          <select className="filter-sel" aria-label="活动类型" value={actType} onChange={e => setActType(e.target.value)}>
            {MANUAL_TYPES.map(t => <option key={t.value} value={t.value}>{t.label}</option>)}
          </select>
          {companyContacts.length > 0 && (
            <select className="filter-sel" aria-label="关联联系人" value={contactId} onChange={e => setContactId(e.target.value)}>
              <option value="">不关联特定联系人</option>
              {companyContacts.map(c => <option key={c.id} value={c.id}>{c.full_name || c.business_email}</option>)}
            </select>
          )}
          <input
            type="datetime-local"
            className="filter-in"
            aria-label="发生时间（可选，不能晚于当前时间）"
            value={occurredAt}
            onChange={e => setOccurredAt(e.target.value)}
          />
          <textarea
            className="filter-in"
            rows={3}
            style={{ height: 'auto', padding: 10 }}
            value={desc}
            onChange={e => setDesc(e.target.value)}
            placeholder="填写已发生的电话、邮件回复、会议或展会沟通纪要…"
            required
          />
          <button type="submit" className="btn-primary" disabled={busy || !activeCompanyId}>
            {busy ? '提交中…' : '保存人工活动记录'}
          </button>
        </form>
      </section>

      <section className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 10 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
          <h3 style={{ margin: 0, fontSize: 15, display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <Activity size={15} aria-hidden="true" /> 企业活动时间线（{total}）
          </h3>
          {total > 20 && (
            <div style={{ display: 'flex', gap: 6 }}>
              <button type="button" className="btn-ghost" style={{ minHeight: 28, fontSize: 12 }} disabled={page <= 1} onClick={() => setPage(p => Math.max(1, p - 1))}>上一页</button>
              <button type="button" className="btn-ghost" style={{ minHeight: 28, fontSize: 12 }} disabled={page * 20 >= total} onClick={() => setPage(p => p + 1)}>下一页</button>
            </div>
          )}
        </div>
        {localError && <div className="badge danger" role="alert">{localError}</div>}
        {loading ? (
          <p className="kpi-sub" role="status" style={{ margin: 0 }}>正在加载活动时间线…</p>
        ) : items.length === 0 ? (
          <p className="kpi-sub" style={{ margin: 0 }}>当前企业暂无真实活动记录。</p>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {items.map(ev => (
              <article key={ev.id} className="card" style={{ padding: 10, display: 'flex', flexDirection: 'column', gap: 4 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
                  <strong style={{ fontSize: 13 }}>{ACTIVITY_TYPE_LABELS[ev.activity_type] || ev.activity_type}</strong>
                  <span className={`badge ${ev.source_type === 'manual' ? 'caution' : ''}`}>{ev.source_type}</span>
                </div>
                {ev.description && <div style={{ fontSize: 13, overflowWrap: 'anywhere' }}>{ev.description}</div>}
                <div className="kpi-sub">{formatDate(ev.activity_at)}</div>
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
