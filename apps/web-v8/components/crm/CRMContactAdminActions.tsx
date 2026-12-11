'use client';

import React, { useState, type FormEvent } from 'react';
import { Archive, ShieldAlert, ShieldCheck, UserX } from 'lucide-react';
import { api, type CrmContact } from '../../lib/api';
import type { ContactDetailResponse } from '../../lib/crm-types';

type Props = {
  contact: CrmContact;
  onUpdated: (detail?: ContactDetailResponse) => Promise<void>;
  onNotice: (msg: string) => void;
  onError: (msg: string) => void;
};

export default function CRMContactAdminActions({ contact, onUpdated, onNotice, onError }: Props) {
  const [busy, setBusy] = useState(false);
  const [prefChannel, setPrefChannel] = useState<'email' | 'phone'>('email');
  const [prefStatus, setPrefStatus] = useState<'unknown' | 'allowed' | 'blocked' | 'opted_out'>('allowed');
  const [prefBasis, setPrefBasis] = useState('');
  const [prefReason, setPrefReason] = useState('');
  const [verStatus, setVerStatus] = useState<'unknown' | 'unverified' | 'verified' | 'invalid'>('verified');
  const [verRef, setVerRef] = useState('');

  async function handleVerification(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    onError('');
    try {
      await api(`/contacts/${contact.id}/verification`, {
        method: 'POST',
        body: JSON.stringify({ version: contact.version, status: verStatus, reference: verRef.trim() }),
      });
      setVerRef('');
      onNotice('邮箱核验状态已更新。');
      await onUpdated();
    } catch (err) {
      onError((err as Error).message || '更新邮箱核验失败');
    } finally {
      setBusy(false);
    }
  }

  async function handlePreference(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    onError('');
    try {
      const updated = await api<ContactDetailResponse>(`/contacts/${contact.id}/preference`, {
        method: 'POST',
        body: JSON.stringify({
          version: contact.version,
          channel: prefChannel,
          status: prefStatus,
          basis: prefBasis.trim(),
          reason: prefReason.trim(),
        }),
      });
      setPrefBasis(''); setPrefReason('');
      onNotice('联系偏好已更新并写入审计记录。');
      await onUpdated(updated);
    } catch (err) {
      onError((err as Error).message || '更新联系偏好失败');
    } finally {
      setBusy(false);
    }
  }

  async function handleRestricted(action: 'archive' | 'anonymize') {
    if (action === 'anonymize' && !window.confirm('确认匿名化该联系人当前档案？历史活动、草稿及审核记录中的个人信息不会自动清除。')) {
      return;
    }
    setBusy(true);
    onError('');
    try {
      await api(`/contacts/${contact.id}/${action}`, {
        method: 'POST',
        body: JSON.stringify({ version: contact.version }),
      });
      onNotice(action === 'archive' ? '联系人已归档。' : '联系人当前档案已匿名化（历史活动/草稿需另行复核）。');
      await onUpdated();
    } catch (err) {
      onError((err as Error).message || '联系人操作失败');
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <form onSubmit={handleVerification} style={{ borderTop: '1px solid var(--border)', paddingTop: 10, display: 'flex', flexDirection: 'column', gap: 8 }}>
        <div className="kpi-label" style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}><ShieldCheck size={13} /> 管理员：邮箱核验</div>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
          <select className="filter-sel" value={verStatus} onChange={e => setVerStatus(e.target.value as 'unknown' | 'unverified' | 'verified' | 'invalid')} aria-label="核验状态">
            <option value="verified">verified（已核验）</option>
            <option value="unverified">unverified（待核验）</option>
            <option value="invalid">invalid（无效）</option>
            <option value="unknown">unknown（未知）</option>
          </select>
          <input className="filter-in" value={verRef} onChange={e => setVerRef(e.target.value)} placeholder="人工核验证明（verified 必填）" />
        </div>
        <button type="submit" className="btn-secondary" disabled={busy || contact.archived}>保存核验结果</button>
      </form>

      <form onSubmit={handlePreference} style={{ borderTop: '1px solid var(--border)', paddingTop: 10, display: 'flex', flexDirection: 'column', gap: 8 }}>
        <div className="kpi-label" style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}><ShieldAlert size={13} /> 管理员：联系偏好与退出管理</div>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
          <select className="filter-sel" value={prefChannel} onChange={e => setPrefChannel(e.target.value as 'email' | 'phone')} aria-label="渠道">
            <option value="email">email</option>
            <option value="phone">phone</option>
          </select>
          <select className="filter-sel" value={prefStatus} onChange={e => setPrefStatus(e.target.value as 'unknown' | 'allowed' | 'blocked' | 'opted_out')} aria-label="偏好状态">
            <option value="allowed">allowed（允许）</option>
            <option value="unknown">unknown（未知）</option>
            <option value="blocked">blocked（禁止）</option>
            <option value="opted_out">opted_out（已退出）</option>
          </select>
        </div>
        <input className="filter-in" value={prefBasis} onChange={e => setPrefBasis(e.target.value)} placeholder="合法依据（必填）" required />
        <input className="filter-in" value={prefReason} onChange={e => setPrefReason(e.target.value)} placeholder="变更原因（必填）" required />
        <button type="submit" className="btn-primary" disabled={busy}>提交联系偏好</button>
      </form>

      <div style={{ borderTop: '1px solid var(--border)', paddingTop: 10, display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        {!contact.archived && (
          <button type="button" className="btn-secondary" disabled={busy} onClick={() => void handleRestricted('archive')}>
            <Archive size={13} /> 归档联系人
          </button>
        )}
        <button type="button" className="btn-ghost" disabled={busy} onClick={() => void handleRestricted('anonymize')}>
          <UserX size={13} /> 匿名化当前档案
        </button>
      </div>
      <p className="kpi-sub" style={{ margin: 0 }}>
        提示：匿名化仅清除当前联系人档案字段，不会自动删除历史活动、草稿及审核记录中的个人信息。
      </p>
    </>
  );
}
