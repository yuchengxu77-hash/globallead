'use client';

import React, { useEffect, useState } from 'react';
import { Eye, ShieldCheck } from 'lucide-react';
import {
  api,
  type CrmCompany,
  type CrmContact,
  type EmailTemplateItem,
  type OutreachDraftItem,
  type Profile,
} from '../../lib/api';
import type { OutreachEvidenceItem } from '../../lib/crm-types';

type Props = {
  profile?: Profile;
  companies: CrmCompany[];
  contacts: CrmContact[];
  templates: EmailTemplateItem[];
  onCreated: (draft: OutreachDraftItem) => Promise<void>;
  onNotice: (msg: string) => void;
  onError: (msg: string) => void;
};

export default function CRMOutreachGenerate({
  profile, companies, contacts, templates, onCreated, onNotice, onError,
}: Props) {
  const [busy, setBusy] = useState(false);
  const [companyId, setCompanyId] = useState(companies[0]?.id ?? '');
  const [contactId, setContactId] = useState('');
  const [templateId, setTemplateId] = useState(templates.find(t => !t.archived)?.id ?? '');
  const [productName, setProductName] = useState('');
  const [productDesc, setProductDesc] = useState('');
  const [productCategory, setProductCategory] = useState('');
  const [targetMarket, setTargetMarket] = useState('');
  const [senderName, setSenderName] = useState(profile?.email?.split('@')[0] || 'Sales Team');
  const [senderCompany, setSenderCompany] = useState(profile?.organization || 'GlobalLead AI');
  const [tone, setTone] = useState<'professional' | 'concise'>('professional');

  const [evidenceList, setEvidenceList] = useState<OutreachEvidenceItem[]>([]);
  const [selectedEvidence, setSelectedEvidence] = useState<string[]>([]);
  const [previewOut, setPreviewOut] = useState<{
    subject: string;
    body_text: string;
    missing_information: string[];
    evidence_references: { id: string; url: string }[];
  } | null>(null);

  const activeCompanyId = companyId || companies[0]?.id || '';
  const activeTemplateId = templateId || templates.find(t => !t.archived)?.id || '';

  useEffect(() => {
    if (!activeCompanyId) { setEvidenceList([]); setSelectedEvidence([]); return; }
    let cancelled = false;
    api<OutreachEvidenceItem[]>(`/companies/${activeCompanyId}/outreach-evidence`)
      .then(list => { if (!cancelled) { setEvidenceList(list || []); setSelectedEvidence([]); } })
      .catch(() => { if (!cancelled) { setEvidenceList([]); setSelectedEvidence([]); } });
    return () => { cancelled = true; };
  }, [activeCompanyId]);

  const eligibleContacts = contacts.filter(
    c => c.company_id === activeCompanyId && !c.archived && c.email_eligibility !== 'suppressed',
  );

  function toggleEvidence(id: string) {
    setSelectedEvidence(prev => {
      if (prev.includes(id)) return prev.filter(x => x !== id);
      if (prev.length >= 8) {
        onError('每封开发信最多选择 8 条已授权企业证据。');
        return prev;
      }
      return [...prev, id];
    });
  }

  async function handleGenerate(preview: boolean) {
    if (!activeCompanyId || !activeTemplateId || !productName.trim()) {
      onError('请选择目标企业、有效模板并填写产品名称。');
      return;
    }
    setBusy(true);
    onError('');
    try {
      const payload = {
        company_id: activeCompanyId,
        contact_id: contactId || null,
        template_id: activeTemplateId,
        product_name: productName.trim(),
        product_description: productDesc.trim(),
        product_category: productCategory.trim(),
        target_market: targetMarket.trim(),
        sender_name: senderName.trim() || 'Sales Team',
        sender_company: senderCompany.trim() || 'GlobalLead AI',
        language: 'en',
        tone,
        selected_evidence_ids: selectedEvidence,
        ai_model: null, // Strictly rule-based generation (¥0)
        ai_thinking: false,
        ai_use_evidence: false,
      };
      const res = await api<OutreachDraftItem & { missing_information: string[]; evidence_references: { id: string; url: string }[] }>(
        `/outreach-drafts/generate?preview=${preview ? 'true' : 'false'}`,
        { method: 'POST', body: JSON.stringify(payload) },
      );
      if (preview) {
        setPreviewOut({
          subject: res.subject,
          body_text: res.body_text,
          missing_information: res.missing_information || [],
          evidence_references: res.evidence_references || [],
        });
        onNotice('预览已生成。');
      } else {
        setPreviewOut(null);
        onNotice('规则开发信草稿已保存（¥0，未触发真实发信）。');
        await onCreated(res);
      }
    } catch (err) {
      onError((err as Error).message || '生成开发信失败');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 320px), 1fr))', gap: 16, alignItems: 'start' }}>
      <section className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 10 }}>
        <h3 style={{ margin: 0, fontSize: 15 }}>规则开发信生成（¥0 · 优先预览）</h3>
        <select className="filter-sel" value={activeCompanyId} onChange={e => { setCompanyId(e.target.value); setContactId(''); }} aria-label="目标企业">
          {companies.map(c => <option key={c.id} value={c.id}>{c.name}（{c.country || '—'}）</option>)}
        </select>
        <select className="filter-sel" value={contactId} onChange={e => setContactId(e.target.value)} aria-label="目标联系人">
          <option value="">不指定联系人（自动过滤已退出/禁止联系）</option>
          {eligibleContacts.map(c => <option key={c.id} value={c.id}>{c.full_name}（{c.job_title || c.email_eligibility}）</option>)}
        </select>
        <select className="filter-sel" value={activeTemplateId} onChange={e => setTemplateId(e.target.value)} aria-label="开发信模板">
          {templates.filter(t => !t.archived).map(t => <option key={t.id} value={t.id}>{t.name} (v{t.version})</option>)}
        </select>
        <input className="filter-in" value={productName} onChange={e => setProductName(e.target.value)} placeholder="产品名称（如 Automotive Seat Frame）" />
        <input className="filter-in" value={productDesc} onChange={e => setProductDesc(e.target.value)} placeholder="产品核心卖点描述（可选）" />
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
          <input className="filter-in" value={productCategory} onChange={e => setProductCategory(e.target.value)} placeholder="产品类别（可选）" />
          <input className="filter-in" value={targetMarket} onChange={e => setTargetMarket(e.target.value)} placeholder="目标市场（可选）" />
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
          <input className="filter-in" value={senderName} onChange={e => setSenderName(e.target.value)} placeholder="发送人姓名" />
          <input className="filter-in" value={senderCompany} onChange={e => setSenderCompany(e.target.value)} placeholder="发送方企业" />
        </div>
        <select className="filter-sel" value={tone} onChange={e => setTone(e.target.value as 'professional' | 'concise')} aria-label="语气">
          <option value="professional">Professional（专业商务）</option>
          <option value="concise">Concise（简洁直接）</option>
        </select>

        <div style={{ borderTop: '1px solid var(--border)', paddingTop: 10 }}>
          <div className="kpi-label" style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
            <ShieldCheck size={13} /> 已授权企业证据（已选 {selectedEvidence.length}/8）
          </div>
          {evidenceList.length === 0 ? (
            <p className="kpi-sub" style={{ margin: '4px 0 0' }}>当前企业暂无关联的企业资料摘录，可直接基于模板与产品信息生成草稿。</p>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 6, marginTop: 6, maxHeight: 160, overflowY: 'auto' }}>
              {evidenceList.map(ev => (
                <label key={ev.id} style={{ fontSize: 12, display: 'flex', gap: 6, alignItems: 'flex-start' }}>
                  <input type="checkbox" checked={selectedEvidence.includes(ev.id)} onChange={() => toggleEvidence(ev.id)} />
                  <span style={{ overflowWrap: 'anywhere' }}>{ev.excerpt.slice(0, 120)}</span>
                </label>
              ))}
            </div>
          )}
        </div>

        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button type="button" className="btn-secondary" disabled={busy} onClick={() => void handleGenerate(true)}>
            <Eye size={14} /> 预览效果（¥0）
          </button>
          <button type="button" className="btn-primary" disabled={busy} onClick={() => void handleGenerate(false)}>
            生成并保存草稿（¥0）
          </button>
        </div>
      </section>

      <section className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 10 }}>
        <h3 style={{ margin: 0, fontSize: 15 }}>规则预览结果</h3>
        {!previewOut ? (
          <p className="kpi-sub" style={{ margin: 0 }}>填写左侧参数并点击「预览效果（¥0）」查看英文渲染结果、证据引用与缺失变量提示。</p>
        ) : (
          <>
            <div style={{ fontWeight: 600 }}>Subject: {previewOut.subject}</div>
            <pre style={{ margin: 0, whiteSpace: 'pre-wrap', fontFamily: 'inherit', fontSize: 13, lineHeight: 1.6, padding: 12, borderRadius: 10, background: 'var(--surface-2)' }}>
              {previewOut.body_text}
            </pre>
            <div className="kpi-sub">引用正式证据：{previewOut.evidence_references.length} 条</div>
            {previewOut.missing_information.length > 0 && (
              <div className="kpi-sub">缺失信息提示：{previewOut.missing_information.join(', ')}</div>
            )}
          </>
        )}
      </section>
    </div>
  );
}
