'use client';

import React, { useState } from 'react';
import { Mail, Phone, UserPlus, Users } from 'lucide-react';
import { api, type CrmCompany, type LocalContactItem } from '../../lib/api';

type Props = {
  contacts: LocalContactItem[];
  crmCompany: CrmCompany | null;
  onEnsureCrmCompany: () => Promise<CrmCompany | null>;
};

export default function CompanyProfileContactsCard({ contacts, crmCompany, onEnsureCrmCompany }: Props) {
  const [busyKey, setBusyKey] = useState('');
  const [imported, setImported] = useState<Record<string, boolean>>({});
  const [msg, setMsg] = useState('');

  if (!contacts.length) return null;

  async function importOne(ct: LocalContactItem, key: string) {
    setBusyKey(key);
    setMsg('');
    try {
      const co = crmCompany ?? (await onEnsureCrmCompany());
      if (!co) {
        setMsg('请先将该企业加入 CRM 后再导入联系人。');
        return;
      }
      await api('/contacts', {
        method: 'POST',
        body: JSON.stringify({
          company_id: co.id,
          full_name: ct.name || ct.email.split('@')[0] || 'Business Contact',
          job_title: ct.title || '',
          department: '',
          business_email: ct.email || null,
          phone: ct.phone || '',
          country: co.country || '',
          preferred_language: 'en',
          source_type: 'authorized_business',
          source_reference: `${ct.source_family || 'catalog'} company contacts`,
          collection_purpose: 'B2B business inquiry',
          lawful_basis_reference: 'B2B-CATALOG',
        }),
      });
      setImported(prev => ({ ...prev, [key]: true }));
      setMsg(`已将 ${ct.name || ct.email || ct.phone} 导入 CRM 联系人。`);
    } catch (err) {
      setMsg((err as Error).message || '导入联系人失败');
    } finally {
      setBusyKey('');
    }
  }

  async function importBatch() {
    setBusyKey('__all__');
    setMsg('');
    try {
      const co = crmCompany ?? (await onEnsureCrmCompany());
      if (!co) {
        setMsg('请先将该企业加入 CRM 后再导入联系人。');
        return;
      }
      let ok = 0;
      for (let i = 0; i < Math.min(contacts.length, 10); i++) {
        const ct = contacts[i];
        const key = `${ct.email}|${ct.phone}|${i}`;
        if (imported[key]) continue;
        try {
          await api('/contacts', {
            method: 'POST',
            body: JSON.stringify({
              company_id: co.id,
              full_name: ct.name || ct.email.split('@')[0] || 'Business Contact',
              job_title: ct.title || '',
              department: '',
              business_email: ct.email || null,
              phone: ct.phone || '',
              country: co.country || '',
              preferred_language: 'en',
              source_type: 'authorized_business',
              source_reference: `${ct.source_family || 'catalog'} company contacts`,
              collection_purpose: 'B2B business inquiry',
              lawful_basis_reference: 'B2B-CATALOG',
            }),
          });
          setImported(prev => ({ ...prev, [key]: true }));
          ok++;
        } catch { /* skip duplicate/invalid email */ }
      }
      setMsg(`已批量导入 ${ok} 位联系人到 CRM。`);
    } finally {
      setBusyKey('');
    }
  }

  return (
    <section className="card" style={{ padding: 18, display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
        <h2 style={{ margin: 0, fontSize: 16, display: 'inline-flex', alignItems: 'center', gap: 6 }}>
          <Users size={16} aria-hidden="true" /> 企业联系人与邮箱（{contacts.length}）
        </h2>
        <button type="button" className="btn-primary" style={{ minHeight: 32, fontSize: 12 }} disabled={!!busyKey} onClick={() => void importBatch()}>
          <UserPlus size={13} /> {busyKey === '__all__' ? '导入中…' : '批量导入前 10 位到 CRM'}
        </button>
      </div>
      {msg && <div className="badge positive" role="status" style={{ padding: '6px 10px', alignSelf: 'flex-start' }}>{msg}</div>}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(min(100%, 280px), 1fr))', gap: 10 }}>
        {contacts.map((ct, idx) => {
          const key = `${ct.email}|${ct.phone}|${idx}`;
          const done = !!imported[key];
          return (
            <article key={key} className="card" style={{ padding: 12, display: 'flex', flexDirection: 'column', gap: 6 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: 6, alignItems: 'center' }}>
                <strong style={{ fontSize: 14, overflowWrap: 'anywhere' }}>{ct.name || '商务联系人'}</strong>
                <span className="badge">{ct.source_family || 'catalog'}</span>
              </div>
              {ct.title && <div className="kpi-sub">{ct.title}</div>}
              {ct.email && (
                <a href={`mailto:${ct.email}`} style={{ fontSize: 13, color: 'var(--accent)', display: 'inline-flex', alignItems: 'center', gap: 5, overflowWrap: 'anywhere' }}>
                  <Mail size={12} aria-hidden="true" /> {ct.email}
                </a>
              )}
              {ct.phone && (
                <div className="kpi-sub" style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
                  <Phone size={12} aria-hidden="true" /> {ct.phone}
                </div>
              )}
              <div style={{ marginTop: 'auto', paddingTop: 4 }}>
                <button type="button" className={done ? 'btn-ghost' : 'btn-secondary'} style={{ minHeight: 28, fontSize: 12 }} disabled={done || !!busyKey} onClick={() => void importOne(ct, key)}>
                  {done ? '已导入 CRM' : busyKey === key ? '导入中…' : '导入 CRM'}
                </button>
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}
