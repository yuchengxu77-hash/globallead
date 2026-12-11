'use client';

import React, { useEffect, useState, type FormEvent } from 'react';
import { Archive, CheckCircle2, RotateCcw, Send } from 'lucide-react';
import { api, formatDate, type CrmCompany, type OutreachDraftItem, type Profile } from '../../lib/api';
import { DRAFT_STATUS_LABELS, ELIGIBILITY_LABELS, type OutreachDraftDetailResponse } from '../../lib/crm-types';

type Props = {
  profile?: Profile;
  companies: CrmCompany[];
  drafts: OutreachDraftItem[];
  initialDraftId?: string;
  onRefresh: () => Promise<void>;
  onNotice: (msg: string) => void;
  onError: (msg: string) => void;
};

export default function CRMOutreachDrafts({
  profile, companies, drafts, initialDraftId, onRefresh, onNotice, onError,
}: Props) {
  const [selected, setSelected] = useState<OutreachDraftItem | null>(drafts.find(d => d.id === initialDraftId) ?? drafts[0] ?? null);
  const [detail, setDetail] = useState<OutreachDraftDetailResponse | null>(null);
  const [editSubject, setEditSubject] = useState(selected?.subject ?? '');
  const [editBody, setEditBody] = useState(selected?.body_text ?? '');
  const [reviewNote, setReviewNote] = useState('');
  const [busy, setBusy] = useState(false);

  const coMap = new Map(companies.map(c => [c.id, c.name]));

  function selectDraft(d: OutreachDraftItem) {
    setSelected(d);
    setEditSubject(d.subject);
    setEditBody(d.body_text);
    setReviewNote('');
  }

  useEffect(() => {
    if (initialDraftId) {
      const found = drafts.find(d => d.id === initialDraftId);
      if (found) selectDraft(found);
    }
  }, [initialDraftId, drafts]);

  useEffect(() => {
    if (!selected?.id) { setDetail(null); return; }
    let cancelled = false;
    api<OutreachDraftDetailResponse>(`/outreach-drafts/${selected.id}`)
      .then(res => { if (!cancelled) setDetail(res); })
      .catch(() => { if (!cancelled) setDetail(null); });
    return () => { cancelled = true; };
  }, [selected?.id, selected?.version]);

  async function handleSaveEdit(e: FormEvent) {
    e.preventDefault();
    if (!selected) return;
    setBusy(true);
    onError('');
    try {
      const updated = await api<OutreachDraftItem>(`/outreach-drafts/${selected.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ version: selected.version, subject: editSubject.trim(), body_text: editBody.trim() }),
      });
      selectDraft(updated);
      onNotice('草稿已保存（已批准草稿修改后需重新审核）。');
      await onRefresh();
    } catch (err) {
      onError((err as Error).message || '保存草稿失败（可能存在 409 版本冲突）');
    } finally {
      setBusy(false);
    }
  }

  async function handleAction(action: 'submit-review' | 'approve' | 'return' | 'archive') {
    if (!selected) return;
    setBusy(true);
    onError('');
    try {
      const updated = await api<OutreachDraftItem>(`/outreach-drafts/${selected.id}/${action}`, {
        method: 'POST',
        body: JSON.stringify({ version: selected.version, note: reviewNote.trim() }),
      });
      selectDraft(updated);
      onNotice(`草稿状态已更新为：${DRAFT_STATUS_LABELS[updated.status] || updated.status}`);
      await onRefresh();
    } catch (err) {
      onError((err as Error).message || '审核状态流转失败');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 320px), 1fr))', gap: 16, alignItems: 'start' }}>
      <section className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 8 }}>
        <h3 style={{ margin: 0, fontSize: 15 }}>开发信草稿列表（{drafts.length}）</h3>
        {drafts.length === 0 ? (
          <p className="kpi-sub" style={{ margin: 0 }}>暂无开发信草稿，请前往「规则生成与预览」创建。</p>
        ) : (
          drafts.map(d => (
            <button
              key={d.id}
              type="button"
              onClick={() => selectDraft(d)}
              style={{
                textAlign: 'left', padding: 10, borderRadius: 10, cursor: 'pointer', color: 'var(--text)',
                border: `1px solid ${selected?.id === d.id ? 'var(--accent)' : 'var(--border)'}`,
                background: selected?.id === d.id ? 'var(--accent-soft)' : 'var(--surface-2)',
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: 6, alignItems: 'center' }}>
                <strong style={{ fontSize: 13, overflowWrap: 'anywhere' }}>{d.subject}</strong>
                <span className={`badge ${d.status === 'approved' ? 'positive' : d.status === 'needs_review' ? 'caution' : ''}`} style={{ flexShrink: 0 }}>
                  {DRAFT_STATUS_LABELS[d.status] || d.status}
                </span>
              </div>
              <div className="kpi-sub" style={{ marginTop: 4 }}>
                {coMap.get(d.company_id) || d.company_id.slice(0, 8)} · v{d.version} · {formatDate(d.updated_at)}
              </div>
            </button>
          ))
        )}
      </section>

      <section className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 12 }}>
        <h3 style={{ margin: 0, fontSize: 15 }}>草稿编辑器与审核中心</h3>
        {!selected ? (
          <p className="kpi-sub" style={{ margin: 0 }}>请从左侧选择一封开发信草稿。</p>
        ) : (
          <>
            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', fontSize: 12 }}>
              <span className="badge">状态：{DRAFT_STATUS_LABELS[selected.status] || selected.status}</span>
              <span className="badge mono">版本：v{selected.version}</span>
              <span className="badge">方式：{selected.generation_method}</span>
              {detail && (
                <span className="badge">联系人许可：{ELIGIBILITY_LABELS[detail.contact_eligibility] || detail.contact_eligibility}</span>
              )}
              {detail && (
                <span className={`badge ${detail.evidence_current ? 'positive' : 'danger'}`}>
                  证据有效性：{detail.evidence_current ? '有效' : '已变更'}
                </span>
              )}
            </div>

            <form onSubmit={handleSaveEdit} style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              <label style={{ fontSize: 12, display: 'flex', flexDirection: 'column', gap: 4 }}>
                Subject（邮件主题）
                <input className="filter-in" value={editSubject} onChange={e => setEditSubject(e.target.value)} required />
              </label>
              <label style={{ fontSize: 12, display: 'flex', flexDirection: 'column', gap: 4 }}>
                Email Body（纯文本正文）
                <textarea className="filter-in" rows={7} style={{ height: 'auto', padding: 10 }} value={editBody} onChange={e => setEditBody(e.target.value)} required />
              </label>
              {selected.evidence_references?.length > 0 && (
                <div className="kpi-sub">Evidence References：{selected.evidence_references.map(r => r.url).join('；')}</div>
              )}
              {selected.missing_information?.length > 0 && (
                <div className="kpi-sub">Missing Information：{selected.missing_information.join('、')}</div>
              )}
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                <button type="submit" className="btn-secondary" disabled={busy || selected.status === 'archived'}>保存修改</button>
                {(selected.status === 'draft' || selected.status === 'revision_requested') && (
                  <button type="button" className="btn-primary" disabled={busy} onClick={() => void handleAction('submit-review')}>
                    <Send size={13} /> 提交审核
                  </button>
                )}
              </div>
            </form>

            {profile?.role === 'admin' && selected.status !== 'archived' && (
              <div style={{ borderTop: '1px solid var(--border)', paddingTop: 12, display: 'flex', flexDirection: 'column', gap: 8 }}>
                <div className="kpi-label">管理员审核操作</div>
                <input className="filter-in" value={reviewNote} onChange={e => setReviewNote(e.target.value)} placeholder="审核备注（可选）…" aria-label="审核备注" />
                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                {selected.status === 'needs_review' && (
                  <>
                    <button type="button" className="btn-primary" disabled={busy} onClick={() => void handleAction('approve')}><CheckCircle2 size={13} /> 批准草稿</button>
                    <button type="button" className="btn-secondary" disabled={busy} onClick={() => void handleAction('return')}><RotateCcw size={13} /> 退回修改</button>
                  </>
                )}
                <button type="button" className="btn-ghost" disabled={busy} onClick={() => void handleAction('archive')}><Archive size={13} /> 归档</button>
                </div>
              </div>
            )}

            {detail && detail.history.items.length > 0 && (
              <div style={{ borderTop: '1px solid var(--border)', paddingTop: 10, display: 'flex', flexDirection: 'column', gap: 4 }}>
                <div className="kpi-label">版本快照历史（{detail.history.total}）</div>
                {detail.history.items.slice(0, 6).map(h => (
                  <div key={h.id} className="kpi-sub" style={{ fontSize: 12 }}>
                    v{h.revision?.version ?? '?'} · {h.revision?.status || h.activity_type} · {formatDate(h.activity_at)}{h.description ? ` · ${h.description}` : ''}
                  </div>
                ))}
              </div>
            )}
          </>
        )}
      </section>
    </div>
  );
}
