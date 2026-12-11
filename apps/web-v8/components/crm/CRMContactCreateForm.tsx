'use client';

import React, { useEffect, useState, type FormEvent } from 'react';
import { api, type CrmCompany, type CrmContact } from '../../lib/api';

type Props = {
  companies: CrmCompany[];
  initialCompanyId?: string;
  onCreated: (contact: CrmContact) => Promise<void>;
  onError: (msg: string) => void;
};

export default function CRMContactCreateForm({ companies, initialCompanyId, onCreated, onError }: Props) {
  const [busy, setBusy] = useState(false);
  const [companyId, setCompanyId] = useState(initialCompanyId || companies[0]?.id || '');
  const [fullName, setFullName] = useState('');
  const [jobTitle, setJobTitle] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [sourceType, setSourceType] = useState<'manual' | 'authorized_business' | 'authorized_material'>('manual');
  const [sourceRef, setSourceRef] = useState('');
  const [purpose, setPurpose] = useState('B2B sales outreach');
  const [lawful, setLawful] = useState('');

  useEffect(() => {
    if (initialCompanyId) setCompanyId(initialCompanyId);
  }, [initialCompanyId]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const targetCompany = companyId || companies[0]?.id;
    if (!targetCompany) {
      onError('请先选择已入库的 CRM 企业。');
      return;
    }
    setBusy(true);
    onError('');
    try {
      const created = await api<CrmContact>('/contacts', {
        method: 'POST',
        body: JSON.stringify({
          company_id: targetCompany,
          full_name: fullName.trim(),
          job_title: jobTitle.trim(),
          department: '',
          business_email: email.trim() || null,
          phone: phone.trim(),
          country: '',
          preferred_language: 'en',
          source_type: sourceType,
          source_reference: sourceRef.trim(),
          collection_purpose: purpose.trim(),
          lawful_basis_reference: lawful.trim(),
        }),
      });
      setFullName(''); setJobTitle(''); setEmail(''); setPhone(''); setSourceRef(''); setLawful('');
      await onCreated(created);
    } catch (err) {
      onError((err as Error).message || '创建联系人失败');
    } finally {
      setBusy(false);
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      style={{ borderTop: '1px solid var(--border)', paddingTop: 12, display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 200px), 1fr))', gap: 8 }}
    >
      <select className="filter-sel" value={companyId || companies[0]?.id || ''} onChange={e => setCompanyId(e.target.value)} required aria-label="所属企业">
        {companies.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
      </select>
      <input className="filter-in" value={fullName} onChange={e => setFullName(e.target.value)} placeholder="联系人姓名" required />
      <input className="filter-in" value={jobTitle} onChange={e => setJobTitle(e.target.value)} placeholder="职位（Job Title）" />
      <input className="filter-in" type="email" value={email} onChange={e => setEmail(e.target.value)} placeholder="商务邮箱（Business Email）" />
      <input className="filter-in" value={phone} onChange={e => setPhone(e.target.value)} placeholder="电话（Phone）" />
      <select className="filter-sel" value={sourceType} onChange={e => setSourceType(e.target.value as 'manual' | 'authorized_business' | 'authorized_material')} aria-label="来源类型">
        <option value="manual">manual（人工录入）</option>
        <option value="authorized_business">authorized_business（授权商务名片）</option>
        <option value="authorized_material">authorized_material（授权商业资料）</option>
      </select>
      <input className="filter-in" value={sourceRef} onChange={e => setSourceRef(e.target.value)} placeholder="来源说明（必填）" required />
      <input className="filter-in" value={purpose} onChange={e => setPurpose(e.target.value)} placeholder="采集用途（必填）" required />
      <input className="filter-in" value={lawful} onChange={e => setLawful(e.target.value)} placeholder="合法依据（允许联系必填）" />
      <button type="submit" className="btn-primary" disabled={busy}>{busy ? '创建中…' : '保存联系人'}</button>
    </form>
  );
}
