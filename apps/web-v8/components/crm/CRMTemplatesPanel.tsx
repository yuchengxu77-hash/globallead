'use client';

import React, { useState, type FormEvent } from 'react';
import { Archive, Copy, Edit3, History, Plus } from 'lucide-react';
import { api, formatDate, type EmailTemplateItem } from '../../lib/api';
import { TEMPLATE_VARIABLES, type EmailTemplateDetailResponse } from '../../lib/crm-types';

type Props = {
  templates: EmailTemplateItem[];
  onRefresh: () => Promise<void>;
  onNotice: (msg: string) => void;
  onError: (msg: string) => void;
};

const CATEGORIES = [
  { value: 'first_contact', label: '首次联系（first_contact）' },
  { value: 'product_introduction', label: '产品介绍（product_introduction）' },
  { value: 'distributor_cooperation', label: '经销合作（distributor_cooperation）' },
  { value: 'follow_up', label: '跟进（follow_up）' },
  { value: 'reconnection', label: '重新联系（reconnection）' },
  { value: 'custom', label: '自定义（custom）' },
];

export default function CRMTemplatesPanel({ templates, onRefresh, onNotice, onError }: Props) {
  const [busy, setBusy] = useState(false);
  const [editing, setEditing] = useState<EmailTemplateItem | null>(null);
  const [historyData, setHistoryData] = useState<EmailTemplateDetailResponse | null>(null);

  const [name, setName] = useState('');
  const [category, setCategory] = useState('first_contact');
  const [subject, setSubject] = useState('Introduction from {{sender_company}}');
  const [body, setBody] = useState('Hello {{contact_name}},\n\nWe supply {{product_name}} for {{company_name}}.\n\nBest regards,\n{{sender_name}}');

  function startEdit(t: EmailTemplateItem) {
    setEditing(t);
    setName(t.name);
    setCategory(t.category);
    setSubject(t.subject_template);
    setBody(t.body_template);
  }

  function resetForm() {
    setEditing(null);
    setName('');
    setCategory('first_contact');
    setSubject('Introduction from {{sender_company}}');
    setBody('Hello {{contact_name}},\n\nWe supply {{product_name}} for {{company_name}}.\n\nBest regards,\n{{sender_name}}');
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    onError('');
    try {
      if (editing) {
        await api(`/email-templates/${editing.id}`, {
          method: 'PATCH',
          body: JSON.stringify({
            version: editing.version,
            name: name.trim(),
            category,
            subject_template: subject.trim(),
            body_template: body.trim(),
          }),
        });
        onNotice('模板已更新并生成新版本。');
      } else {
        await api('/email-templates', {
          method: 'POST',
          body: JSON.stringify({
            name: name.trim(),
            category,
            subject_template: subject.trim(),
            body_template: body.trim(),
          }),
        });
        onNotice('开发信模板已创建并保存初始版本。');
      }
      resetForm();
      await onRefresh();
    } catch (err) {
      onError((err as Error).message || '保存模板失败');
    } finally {
      setBusy(false);
    }
  }

  async function handleAction(tpl: EmailTemplateItem, action: 'copy' | 'archive') {
    setBusy(true);
    onError('');
    try {
      await api(`/email-templates/${tpl.id}/${action}`, {
        method: 'POST',
        body: JSON.stringify({ version: tpl.version }),
      });
      onNotice(action === 'copy' ? '已复制模板副本。' : '已归档模板。');
      await onRefresh();
    } catch (err) {
      onError((err as Error).message || '模板操作失败');
    } finally {
      setBusy(false);
    }
  }

  async function loadHistory(id: string) {
    setBusy(true);
    onError('');
    try {
      const res = await api<EmailTemplateDetailResponse>(`/email-templates/${id}`);
      setHistoryData(res);
    } catch (err) {
      onError((err as Error).message || '加载模板版本历史失败');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 320px), 1fr))', gap: 16, alignItems: 'start' }}>
      <section className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 10 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <h3 style={{ margin: 0, fontSize: 15 }}>{editing ? `编辑模板（v${editing.version}）` : '新建英文开发信模板'}</h3>
          {editing && <button type="button" className="btn-ghost" style={{ minHeight: 28, fontSize: 12 }} onClick={resetForm}>取消编辑</button>}
        </div>
        <div className="kpi-sub" style={{ lineHeight: 1.6 }}>
          白名单变量：{TEMPLATE_VARIABLES.map(v => <code key={v} style={{ marginRight: 6 }}>{`{{${v}}}`}</code>)}
        </div>
        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          <input className="filter-in" value={name} onChange={e => setName(e.target.value)} placeholder="模板名称" required />
          <select className="filter-sel" value={category} onChange={e => setCategory(e.target.value)} aria-label="模板分类">
            {CATEGORIES.map(c => <option key={c.value} value={c.value}>{c.label}</option>)}
          </select>
          <input className="filter-in" value={subject} onChange={e => setSubject(e.target.value)} placeholder="英文主题模板" required />
          <textarea className="filter-in" rows={5} style={{ height: 'auto', padding: 10 }} value={body} onChange={e => setBody(e.target.value)} required />
          <button type="submit" className="btn-primary" disabled={busy}>
            <Plus size={14} /> {editing ? '保存模板修订' : '创建模板'}
          </button>
        </form>
      </section>

      <section className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 10 }}>
        <h3 style={{ margin: 0, fontSize: 15 }}>已有模板（{templates.length}）</h3>
        {templates.length === 0 ? (
          <p className="kpi-sub" style={{ margin: 0 }}>暂无开发信模板，请先在左侧创建。</p>
        ) : (
          templates.map(t => (
            <div key={t.id} className="card" style={{ padding: 12, display: 'flex', flexDirection: 'column', gap: 6 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, alignItems: 'center' }}>
                <strong style={{ fontSize: 13 }}>{t.name}</strong>
                <span className="badge mono">v{t.version}{t.archived ? ' · 已归档' : ''}</span>
              </div>
              <div className="kpi-sub" style={{ overflowWrap: 'anywhere' }}>{t.subject_template}</div>
              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                {!t.archived && (
                  <button type="button" className="btn-secondary" style={{ minHeight: 28, fontSize: 12 }} disabled={busy} onClick={() => startEdit(t)}>
                    <Edit3 size={12} /> 编辑
                  </button>
                )}
                <button type="button" className="btn-secondary" style={{ minHeight: 28, fontSize: 12 }} disabled={busy} onClick={() => void handleAction(t, 'copy')}>
                  <Copy size={12} /> 复制
                </button>
                <button type="button" className="btn-ghost" style={{ minHeight: 28, fontSize: 12 }} disabled={busy} onClick={() => void loadHistory(t.id)}>
                  <History size={12} /> 版本历史
                </button>
                {!t.archived && (
                  <button type="button" className="btn-ghost" style={{ minHeight: 28, fontSize: 12 }} disabled={busy} onClick={() => void handleAction(t, 'archive')}>
                    <Archive size={12} /> 归档
                  </button>
                )}
              </div>
            </div>
          ))
        )}

        {historyData && (
          <div style={{ borderTop: '1px solid var(--border)', paddingTop: 10, display: 'flex', flexDirection: 'column', gap: 6 }}>
            <div className="kpi-label">版本历史：{historyData.template.name}（共 {historyData.history.total} 版）</div>
            {historyData.history.items.map(rev => (
              <div key={rev.id} className="kpi-sub" style={{ fontSize: 12 }}>
                <strong>v{rev.version}</strong> · {formatDate(rev.created_at)} · {rev.content.subject_template}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
