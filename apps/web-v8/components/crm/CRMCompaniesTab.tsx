'use client';

import React from 'react';
import Link from 'next/link';
import { Building2, Clock3, ExternalLink, Users } from 'lucide-react';
import { formatDate, safeUrl, type CrmCompany, type CrmContact, type CrmTaskItem } from '../../lib/api';

type Props = {
  companies: CrmCompany[];
  contacts: CrmContact[];
  tasks: CrmTaskItem[];
  search: string;
  onJumpTab: (tab: 'contacts' | 'tasks' | 'timeline', companyId: string) => void;
};

export default function CRMCompaniesTab({ companies, contacts, tasks, search, onJumpTab }: Props) {
  const q = search.trim().toLowerCase();
  const filtered = q
    ? companies.filter(c =>
        [c.name, c.country, c.industry, c.domain ?? ''].some(v => v.toLowerCase().includes(q)),
      )
    : companies;

  const contactCount = new Map<string, number>();
  for (const c of contacts) {
    if (!c.archived) contactCount.set(c.company_id, (contactCount.get(c.company_id) ?? 0) + 1);
  }

  const openTaskCount = new Map<string, number>();
  for (const t of tasks) {
    if (t.status === 'todo' || t.status === 'in_progress') {
      openTaskCount.set(t.company_id, (openTaskCount.get(t.company_id) ?? 0) + 1);
    }
  }

  return (
    <section className="card" style={{ padding: 18, display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
        <div>
          <h2 style={{ margin: 0, fontSize: 16, display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <Building2 size={16} aria-hidden="true" /> CRM 正式客户企业（{filtered.length}）
          </h2>
          <p className="kpi-sub" style={{ margin: '4px 0 0' }}>
            企业入库由 Discovery 人工审核完成，与企业联系人创建相互独立；点击企业进入深度画像。
          </p>
        </div>
        <Link href="/discovery" className="btn-secondary" style={{ minHeight: 34, fontSize: 13 }}>
          前往智能获客入库 →
        </Link>
      </div>

      {filtered.length === 0 ? (
        <div className="empty-card" style={{ border: 'none', boxShadow: 'none', padding: '28px 12px' }}>
          <Building2 size={24} style={{ color: 'var(--secondary)' }} />
          <h3>{q ? '未找到匹配的 CRM 企业' : '暂无已入库 CRM 客户企业'}</h3>
          <p>{q ? '请尝试更换关键词。' : '请先在 AI 智能获客中完成企业审核并正式入库 CRM。'}</p>
          <Link href="/discovery" className="btn-primary">前往智能获客</Link>
        </div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(min(100%, 320px), 1fr))', gap: 12 }}>
          {filtered.map(co => {
            const href = safeUrl(co.domain);
            const cCount = contactCount.get(co.id) ?? 0;
            const tCount = openTaskCount.get(co.id) ?? 0;
            return (
              <article
                key={co.id}
                className="card"
                style={{ padding: 14, display: 'flex', flexDirection: 'column', gap: 8, minWidth: 0 }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8 }}>
                  <Link
                    href={`/companies/${encodeURIComponent(co.id)}`}
                    style={{ fontWeight: 600, fontSize: 15, color: 'var(--text)', textDecoration: 'none', overflowWrap: 'anywhere' }}
                  >
                    {co.name}
                  </Link>
                  <span className="badge positive" style={{ flexShrink: 0 }}>CRM 已关联</span>
                </div>

                <div className="kpi-sub">
                  {co.country || '未知国家'} · {co.industry || '未知行业'}
                </div>

                {href && (
                  <a
                    href={href}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="kpi-sub"
                    style={{ color: 'var(--accent)', display: 'inline-flex', alignItems: 'center', gap: 4, overflowWrap: 'anywhere' }}
                  >
                    {co.domain} <ExternalLink size={11} aria-hidden="true" />
                  </a>
                )}

                <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', fontSize: 12, marginTop: 2 }}>
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                    <Users size={13} aria-hidden="true" /> 联系人 <strong>{cCount}</strong>
                  </span>
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                    <Clock3 size={13} aria-hidden="true" /> 待跟进 <strong>{tCount}</strong>
                  </span>
                  <span className="kpi-sub">更新：{formatDate(co.updated_at)}</span>
                </div>

                <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginTop: 'auto', paddingTop: 6 }}>
                  <Link href={`/companies/${encodeURIComponent(co.id)}`} className="btn-primary" style={{ minHeight: 30, fontSize: 12 }}>
                    企业画像
                  </Link>
                  <button type="button" className="btn-secondary" style={{ minHeight: 30, fontSize: 12 }} onClick={() => onJumpTab('contacts', co.id)}>
                    联系人
                  </button>
                  <button type="button" className="btn-secondary" style={{ minHeight: 30, fontSize: 12 }} onClick={() => onJumpTab('tasks', co.id)}>
                    任务
                  </button>
                  <button type="button" className="btn-ghost" style={{ minHeight: 30, fontSize: 12 }} onClick={() => onJumpTab('timeline', co.id)}>
                    活动
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
