'use client';

import React, { useEffect, useState, type FormEvent } from 'react';
import {
  api,
  type CrmCompany,
  type CrmContact,
  type OutreachDraftItem,
  type SalesAssignee,
} from '../../lib/api';
import { toAwareIso } from '../../lib/crm-types';

type Props = {
  companies: CrmCompany[];
  contacts: CrmContact[];
  drafts: OutreachDraftItem[];
  assignees: SalesAssignee[];
  initialCompanyId?: string;
  onCreated: () => Promise<void>;
  onError: (msg: string) => void;
};

export default function CRMTaskCreateForm({
  companies, contacts, drafts, assignees, initialCompanyId, onCreated, onError,
}: Props) {
  const [busy, setBusy] = useState(false);
  const [companyId, setCompanyId] = useState(initialCompanyId || companies[0]?.id || '');
  const [contactId, setContactId] = useState('');
  const [draftId, setDraftId] = useState('');
  const [assignee, setAssignee] = useState('');
  const [title, setTitle] = useState('');
  const [desc, setDesc] = useState('');
  const [taskType, setTaskType] = useState('follow_up');
  const [priority, setPriority] = useState<'low' | 'normal' | 'high'>('normal');
  const [due, setDue] = useState('');

  useEffect(() => {
    if (initialCompanyId) setCompanyId(initialCompanyId);
  }, [initialCompanyId]);

  const activeCompanyId = companyId || companies[0]?.id || '';
  const coContacts = contacts.filter(c => c.company_id === activeCompanyId && !c.archived);
  const coDrafts = drafts.filter(d => d.company_id === activeCompanyId);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!activeCompanyId || !title.trim()) return;
    setBusy(true);
    onError('');
    try {
      await api('/follow-up-tasks', {
        method: 'POST',
        body: JSON.stringify({
          company_id: activeCompanyId,
          contact_id: contactId || null,
          outreach_draft_id: draftId || null,
          assigned_to: assignee || null,
          title: title.trim(),
          description: desc.trim(),
          task_type: taskType,
          priority,
          status: 'todo',
          due_at: toAwareIso(due),
        }),
      });
      setTitle(''); setDesc(''); setDue(''); setContactId(''); setDraftId('');
      await onCreated();
    } catch (err) {
      onError((err as Error).message || '创建跟进任务失败');
    } finally {
      setBusy(false);
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      style={{ borderTop: '1px solid var(--border)', paddingTop: 12, display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 200px), 1fr))', gap: 8 }}
    >
      <select className="filter-sel" value={activeCompanyId} onChange={e => { setCompanyId(e.target.value); setContactId(''); setDraftId(''); }} required aria-label="关联企业">
        {companies.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
      </select>
      <input className="filter-in" value={title} onChange={e => setTitle(e.target.value)} placeholder="任务标题（必填）" required />
      <select className="filter-sel" value={contactId} onChange={e => setContactId(e.target.value)} aria-label="关联联系人">
        <option value="">可选：关联联系人</option>
        {coContacts.map(c => <option key={c.id} value={c.id}>{c.full_name || c.business_email}</option>)}
      </select>
      <select className="filter-sel" value={assignee} onChange={e => setAssignee(e.target.value)} aria-label="销售负责人">
        <option value="">可选：指派负责人</option>
        {assignees.map(a => <option key={a.id} value={a.id}>{a.email}</option>)}
      </select>
      <select className="filter-sel" value={draftId} onChange={e => setDraftId(e.target.value)} aria-label="关联草稿">
        <option value="">可选：关联开发信草稿</option>
        {coDrafts.map(d => <option key={d.id} value={d.id}>{d.subject}</option>)}
      </select>
      <select className="filter-sel" value={taskType} onChange={e => setTaskType(e.target.value)} aria-label="任务类型">
        <option value="follow_up">跟进（follow_up）</option>
        <option value="first_contact">首次联系</option>
        <option value="quote_preparation">报价准备</option>
        <option value="product_information">产品资料</option>
        <option value="meeting_preparation">会议准备</option>
        <option value="customer_research">客户背调</option>
        <option value="other">其他</option>
      </select>
      <select className="filter-sel" value={priority} onChange={e => setPriority(e.target.value as 'low' | 'normal' | 'high')} aria-label="优先级">
        <option value="normal">普通优先级</option>
        <option value="high">高优先级</option>
        <option value="low">低优先级</option>
      </select>
      <input type="datetime-local" className="filter-in" value={due} onChange={e => setDue(e.target.value)} aria-label="截止时间" />
      <input className="filter-in" value={desc} onChange={e => setDesc(e.target.value)} placeholder="任务说明（可选）" />
      <button type="submit" className="btn-primary" disabled={busy}>{busy ? '创建中…' : '保存任务'}</button>
    </form>
  );
}
