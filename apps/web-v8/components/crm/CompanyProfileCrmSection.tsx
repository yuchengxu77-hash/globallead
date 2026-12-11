'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { Clock3, Mail, Users } from 'lucide-react';
import {
  api,
  formatDate,
  type CrmContact,
  type CrmContactPage,
  type CrmTaskItem,
  type CrmTaskPage,
  type OutreachDraftItem,
  type OutreachDraftPage,
} from '../../lib/api';
import {
  DRAFT_STATUS_LABELS,
  ELIGIBILITY_LABELS,
  TASK_STATUS_LABELS,
  eligibilityBadgeClass,
} from '../../lib/crm-types';
import CRMTimelineTab from './CRMTimelineTab';

type Props = {
  companyId: string;
};

export default function CompanyProfileCrmSection({ companyId }: Props) {
  const [contacts, setContacts] = useState<CrmContact[]>([]);
  const [drafts, setDrafts] = useState<OutreachDraftItem[]>([]);
  const [tasks, setTasks] = useState<CrmTaskItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    Promise.allSettled([
      api<CrmContactPage>(`/contacts?company_id=${companyId}&page=1&page_size=20`),
      api<OutreachDraftPage>(`/outreach-drafts?company_id=${companyId}&page=1&page_size=20`),
      api<CrmTaskPage>(`/follow-up-tasks?company_id=${companyId}&page=1&page_size=20`),
    ]).then(([ctR, drR, tkR]) => {
      if (cancelled) return;
      if (ctR.status === 'fulfilled') setContacts(ctR.value.items || []);
      if (drR.status === 'fulfilled') setDrafts(drR.value.items || []);
      if (tkR.status === 'fulfilled') setTasks(tkR.value.items || []);
      setLoading(false);
    });
    return () => { cancelled = true; };
  }, [companyId]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
        <h2 style={{ margin: 0, fontSize: 17 }}>CRM 客户联动数据</h2>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <Link href={`/crm?tab=contacts&company=${encodeURIComponent(companyId)}`} className="btn-secondary" style={{ minHeight: 32, fontSize: 12 }}>
            在 CRM 管理联系人 →
          </Link>
          <Link href={`/crm?tab=tasks&company=${encodeURIComponent(companyId)}`} className="btn-secondary" style={{ minHeight: 32, fontSize: 12 }}>
            在 CRM 管理跟进任务 →
          </Link>
        </div>
      </div>

      {notice && <div className="badge positive" role="status" style={{ padding: '6px 10px', alignSelf: 'flex-start' }}>{notice}</div>}
      {error && <div className="alert-bar" role="alert" style={{ marginBottom: 0 }}><span>{error}</span></div>}

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 280px), 1fr))', gap: 14 }}>
        <section className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 8 }}>
          <h3 style={{ margin: 0, fontSize: 15, display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <Users size={15} /> 企业联系人（{contacts.length}）
          </h3>
          {loading ? (
            <p className="kpi-sub" style={{ margin: 0 }}>加载中…</p>
          ) : contacts.length === 0 ? (
            <p className="kpi-sub" style={{ margin: 0 }}>暂无已录入联系人。</p>
          ) : (
            contacts.slice(0, 6).map(c => (
              <div key={c.id} className="card" style={{ padding: 10 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', gap: 6, flexWrap: 'wrap' }}>
                  <strong style={{ fontSize: 13 }}>{c.full_name || '（未命名）'}</strong>
                  <span className={eligibilityBadgeClass(c.email_eligibility)}>{ELIGIBILITY_LABELS[c.email_eligibility || ''] || c.verification_status}</span>
                </div>
                <div className="kpi-sub">{c.job_title || '—'} · {c.business_email || '无邮箱'}</div>
              </div>
            ))
          )}
        </section>

        <section className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 8 }}>
          <h3 style={{ margin: 0, fontSize: 15, display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <Mail size={15} /> 相关开发信（{drafts.length}）
          </h3>
          {loading ? (
            <p className="kpi-sub" style={{ margin: 0 }}>加载中…</p>
          ) : drafts.length === 0 ? (
            <p className="kpi-sub" style={{ margin: 0 }}>暂无相关开发信草稿。</p>
          ) : (
            drafts.slice(0, 6).map(d => (
              <div key={d.id} className="card" style={{ padding: 10 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', gap: 6, flexWrap: 'wrap' }}>
                  <strong style={{ fontSize: 13, overflowWrap: 'anywhere' }}>{d.subject}</strong>
                  <span className="badge">{DRAFT_STATUS_LABELS[d.status] || d.status}</span>
                </div>
                <div className="kpi-sub">v{d.version} · {formatDate(d.updated_at)}</div>
              </div>
            ))
          )}
        </section>

        <section className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 8 }}>
          <h3 style={{ margin: 0, fontSize: 15, display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <Clock3 size={15} /> 待跟进任务（{tasks.length}）
          </h3>
          {loading ? (
            <p className="kpi-sub" style={{ margin: 0 }}>加载中…</p>
          ) : tasks.length === 0 ? (
            <p className="kpi-sub" style={{ margin: 0 }}>暂无销售跟进任务。</p>
          ) : (
            tasks.slice(0, 6).map(t => (
              <div key={t.id} className="card" style={{ padding: 10 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', gap: 6, flexWrap: 'wrap' }}>
                  <strong style={{ fontSize: 13 }}>{t.title}</strong>
                  <span className={`badge ${t.overdue ? 'danger' : ''}`}>{t.overdue ? '已逾期' : (TASK_STATUS_LABELS[t.status] || t.status)}</span>
                </div>
                <div className="kpi-sub">截止：{formatDate(t.due_at)}</div>
              </div>
            ))
          )}
        </section>
      </div>

      <CRMTimelineTab
        fixedCompanyId={companyId}
        contacts={contacts}
        onNotice={setNotice}
        onError={setError}
      />
    </div>
  );
}
