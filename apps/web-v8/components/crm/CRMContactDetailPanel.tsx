'use client';

import React, { useCallback, useEffect, useState } from 'react';
import {
  api,
  formatDate,
  type CrmContact,
  type CrmTaskItem,
  type OutreachDraftItem,
  type Profile,
} from '../../lib/api';
import {
  ELIGIBILITY_LABELS,
  VERIFICATION_LABELS,
  eligibilityBadgeClass,
  type ContactDetailResponse,
} from '../../lib/crm-types';
import CRMContactAdminActions from './CRMContactAdminActions';

type Props = {
  contactId: string;
  companyName: string;
  profile?: Profile;
  drafts: OutreachDraftItem[];
  tasks: CrmTaskItem[];
  onRefresh: () => Promise<void>;
  onNotice: (msg: string) => void;
  onError: (msg: string) => void;
};

export default function CRMContactDetailPanel({
  contactId, companyName, profile, drafts, tasks, onRefresh, onNotice, onError,
}: Props) {
  const [detail, setDetail] = useState<ContactDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);

  const loadDetail = useCallback(async () => {
    setLoading(true);
    try {
      setDetail(await api<ContactDetailResponse>(`/contacts/${contactId}`));
    } catch (err) {
      onError((err as Error).message || '加载联系人详情失败');
    } finally {
      setLoading(false);
    }
  }, [contactId, onError]);

  useEffect(() => {
    void loadDetail();
  }, [loadDetail]);

  const c: CrmContact | undefined = detail?.contact;
  const isAdmin = profile?.role === 'admin';
  const relatedDrafts = drafts.filter(d => d.contact_id === contactId);
  const relatedTasks = tasks.filter(t => t.contact_id === contactId);

  if (loading || !detail || !c) {
    return <section className="card" style={{ padding: 16 }}><p className="kpi-sub" style={{ margin: 0 }}>正在加载联系人详情…</p></section>;
  }

  return (
    <section className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8, flexWrap: 'wrap' }}>
        <div>
          <h3 style={{ margin: 0, fontSize: 16 }}>{c.full_name || '（已匿名或未命名）'}</h3>
          <div className="kpi-sub">{companyName} · {c.job_title || '未填写职位'} · v{c.version}</div>
        </div>
        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
          <span className={eligibilityBadgeClass(detail.email_eligibility)}>邮件：{ELIGIBILITY_LABELS[detail.email_eligibility] || detail.email_eligibility}</span>
          <span className={eligibilityBadgeClass(c.verification_status)}>核验：{VERIFICATION_LABELS[c.verification_status] || c.verification_status}</span>
        </div>
      </div>

      <dl style={{ margin: 0, display: 'grid', gridTemplateColumns: '88px 1fr', gap: '6px 10px', fontSize: 13 }}>
        <dt className="kpi-sub">商务邮箱</dt><dd style={{ margin: 0, overflowWrap: 'anywhere' }}>{c.business_email || '—'}</dd>
        <dt className="kpi-sub">电话</dt><dd style={{ margin: 0 }}>{c.phone || '—'}</dd>
        <dt className="kpi-sub">来源类型</dt><dd style={{ margin: 0 }}>{c.source_type} · {c.source_reference || '—'}</dd>
        <dt className="kpi-sub">采集用途</dt><dd style={{ margin: 0 }}>{c.collection_purpose || '—'}</dd>
        <dt className="kpi-sub">合法依据</dt><dd style={{ margin: 0 }}>{c.lawful_basis_reference || '未填写'}</dd>
        <dt className="kpi-sub">关联记录</dt><dd style={{ margin: 0 }}>开发信 {relatedDrafts.length} 封 · 跟进任务 {relatedTasks.length} 项</dd>
      </dl>

      {isAdmin && !c.anonymized && (
        <CRMContactAdminActions
          contact={c}
          onUpdated={async updated => {
            if (updated) setDetail(updated);
            else await loadDetail();
            await onRefresh();
          }}
          onNotice={onNotice}
          onError={onError}
        />
      )}

      {detail.preferences.length > 0 && (
        <div style={{ borderTop: '1px solid var(--border)', paddingTop: 10, display: 'flex', flexDirection: 'column', gap: 6 }}>
          <div className="kpi-label">联系偏好历史（{detail.preferences.length}）</div>
          {detail.preferences.slice(0, 6).map(p => (
            <div key={p.id} className="kpi-sub" style={{ fontSize: 12 }}>
              [{p.channel} · <strong>{p.status}</strong>] {p.basis} / {p.reason} · {formatDate(p.created_at)}
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
