'use client';

import React, { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, Clock3, Plus, XCircle } from 'lucide-react';
import { api, formatDate, type CrmCompany, type CrmContact, type CrmTaskItem, type CrmTaskPage, type OutreachDraftItem, type SalesAssignee } from '../../lib/api';
import { TASK_STATUS_LABELS } from '../../lib/crm-types';
import CRMTaskCreateForm from './CRMTaskCreateForm';

type Props = {
  companies: CrmCompany[];
  contacts: CrmContact[];
  drafts: OutreachDraftItem[];
  assignees: SalesAssignee[];
  initialCompanyId?: string;
  openCreateSignal?: number;
  onRefreshGlobal: () => Promise<void>;
  onNotice: (msg: string) => void;
  onError: (msg: string) => void;
};

export default function CRMTasksTab({
  companies, contacts, drafts, assignees, initialCompanyId, openCreateSignal,
  onRefreshGlobal, onNotice, onError,
}: Props) {
  const [items, setItems] = useState<CrmTaskItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const [statusFilter, setStatusFilter] = useState('');
  const [companyFilter, setCompanyFilter] = useState(initialCompanyId || '');
  const [assigneeFilter, setAssigneeFilter] = useState('');
  const [overdueOnly, setOverdueOnly] = useState(false);
  const [sort, setSort] = useState<'due' | 'newest'>('due');
  const [showCreate, setShowCreate] = useState(false);

  useEffect(() => {
    if (initialCompanyId) setCompanyFilter(initialCompanyId);
  }, [initialCompanyId]);

  useEffect(() => {
    if (openCreateSignal && openCreateSignal > 0) setShowCreate(true);
  }, [openCreateSignal]);

  const loadTasks = useCallback(async () => {
    setLoading(true);
    try {
      const sp = new URLSearchParams({ page: String(page), page_size: '20', sort });
      if (statusFilter) sp.set('status', statusFilter);
      if (companyFilter) sp.set('company_id', companyFilter);
      if (assigneeFilter) sp.set('assigned_to', assigneeFilter);
      if (overdueOnly) sp.set('overdue', 'true');
      const res = await api<CrmTaskPage>(`/follow-up-tasks?${sp.toString()}`);
      setItems(res.items || []);
      setTotal(res.total || 0);
    } catch (err) {
      onError((err as Error).message || '加载跟进任务失败');
    } finally {
      setLoading(false);
    }
  }, [page, sort, statusFilter, companyFilter, assigneeFilter, overdueOnly, onError]);

  useEffect(() => {
    void loadTasks();
  }, [loadTasks]);

  const coMap = new Map(companies.map(c => [c.id, c.name]));
  const contactMap = new Map(contacts.map(c => [c.id, c.full_name || c.business_email || '联系人']));
  const assigneeMap = new Map(assignees.map(a => [a.id, a.email]));

  async function handleFinish(task: CrmTaskItem, action: 'complete' | 'cancel') {
    setBusy(true);
    onError('');
    try {
      await api(`/follow-up-tasks/${task.id}/${action}`, {
        method: 'POST',
        body: JSON.stringify({ version: task.version }),
      });
      onNotice(action === 'complete' ? '任务已标记完成。' : '任务已取消。');
      await loadTasks();
      await onRefreshGlobal();
    } catch (err) {
      onError((err as Error).message || '更新任务状态失败');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <section className="card" style={{ padding: 14, display: 'flex', flexDirection: 'column', gap: 10 }}>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
          <select className="filter-sel" value={statusFilter} onChange={e => { setStatusFilter(e.target.value); setPage(1); }} aria-label="任务状态">
            <option value="">全部状态</option>
            <option value="todo">待处理（todo）</option>
            <option value="in_progress">进行中（in_progress）</option>
            <option value="completed">已完成（completed）</option>
            <option value="cancelled">已取消（cancelled）</option>
          </select>
          <select className="filter-sel" value={companyFilter} onChange={e => { setCompanyFilter(e.target.value); setPage(1); }} aria-label="按企业筛选">
            <option value="">全部企业</option>
            {companies.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          <select className="filter-sel" value={assigneeFilter} onChange={e => { setAssigneeFilter(e.target.value); setPage(1); }} aria-label="按负责人筛选">
            <option value="">全部负责人</option>
            {assignees.map(a => <option key={a.id} value={a.id}>{a.email}</option>)}
          </select>
          <select className="filter-sel" value={sort} onChange={e => setSort(e.target.value as 'due' | 'newest')} aria-label="排序方式">
            <option value="due">按到期时间排序</option>
            <option value="newest">按创建时间排序</option>
          </select>
          <label style={{ fontSize: 13, display: 'inline-flex', alignItems: 'center', gap: 4 }}>
            <input type="checkbox" checked={overdueOnly} onChange={e => { setOverdueOnly(e.target.checked); setPage(1); }} /> 仅看已逾期
          </label>
          <button type="button" className="btn-primary" onClick={() => setShowCreate(v => !v)}>
            <Plus size={14} /> {showCreate ? '收起表单' : '创建跟进任务'}
          </button>
        </div>

        {showCreate && (
          <CRMTaskCreateForm
            companies={companies}
            contacts={contacts}
            drafts={drafts}
            assignees={assignees}
            initialCompanyId={companyFilter || initialCompanyId}
            onError={onError}
            onCreated={async () => {
              setShowCreate(false);
              onNotice('跟进任务已创建并持久化。');
              await loadTasks();
              await onRefreshGlobal();
            }}
          />
        )}
      </section>

      <section className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 10 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <h3 style={{ margin: 0, fontSize: 15, display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <Clock3 size={15} /> 销售跟进任务列表（{total}）
          </h3>
          {total > 20 && (
            <div style={{ display: 'flex', gap: 6 }}>
              <button type="button" className="btn-ghost" style={{ minHeight: 28, fontSize: 12 }} disabled={page <= 1} onClick={() => setPage(p => p - 1)}>上一页</button>
              <button type="button" className="btn-ghost" style={{ minHeight: 28, fontSize: 12 }} disabled={page * 20 >= total} onClick={() => setPage(p => p + 1)}>下一页</button>
            </div>
          )}
        </div>

        {loading ? (
          <p className="kpi-sub" role="status" style={{ margin: 0 }}>正在加载任务…</p>
        ) : items.length === 0 ? (
          <p className="kpi-sub" style={{ margin: 0 }}>暂无符合条件的跟进任务。</p>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {items.map(t => (
              <article key={t.id} className="card" style={{ padding: 12, display: 'flex', flexDirection: 'column', gap: 6 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                  <strong style={{ fontSize: 14, overflowWrap: 'anywhere' }}>{t.title}</strong>
                  <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                    {t.overdue && <span className="badge danger">已逾期</span>}
                    <span className={`badge ${t.status === 'completed' ? 'positive' : t.status === 'cancelled' ? '' : 'caution'}`}>
                      {TASK_STATUS_LABELS[t.status] || t.status}
                    </span>
                  </div>
                </div>
                <div className="kpi-sub">
                  企业：{coMap.get(t.company_id) || t.company_id.slice(0, 8)}
                  {t.contact_id ? ` · 联系人：${contactMap.get(t.contact_id) || t.contact_id.slice(0, 8)}` : ''}
                  {t.assigned_to ? ` · 负责人：${assigneeMap.get(t.assigned_to) || t.assigned_to.slice(0, 8)}` : ''}
                </div>
                <div className="kpi-sub">截止：{formatDate(t.due_at)} · 创建：{formatDate(t.created_at)} · v{t.version}</div>
                {t.description && <div style={{ fontSize: 13 }}>{t.description}</div>}
                {(t.status === 'todo' || t.status === 'in_progress') && (
                  <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', paddingTop: 4 }}>
                    <button type="button" className="btn-primary" style={{ minHeight: 30, fontSize: 12 }} disabled={busy} onClick={() => void handleFinish(t, 'complete')}>
                      <CheckCircle2 size={13} /> 完成任务
                    </button>
                    <button type="button" className="btn-ghost" style={{ minHeight: 30, fontSize: 12 }} disabled={busy} onClick={() => void handleFinish(t, 'cancel')}>
                      <XCircle size={13} /> 取消任务
                    </button>
                  </div>
                )}
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
