'use client';

import React, { useCallback, useEffect, useState } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { Activity, Building2, Clock3, Mail, Plus, RefreshCw, Users } from 'lucide-react';
import AppShell from './AppShell';
import CRMCompaniesTab from './crm/CRMCompaniesTab';
import CRMContactsTab from './crm/CRMContactsTab';
import CRMOutreachCenter from './crm/CRMOutreachCenter';
import CRMTasksTab from './crm/CRMTasksTab';
import CRMTimelineTab from './crm/CRMTimelineTab';
import {
  api,
  ApiError,
  type CrmCompany,
  type CrmCompanyPage,
  type CrmContact,
  type CrmContactPage,
  type CrmTaskItem,
  type CrmTaskPage,
  type EmailTemplateItem,
  type EmailTemplatePage,
  type OutreachDraftItem,
  type OutreachDraftPage,
  type Profile,
  type SalesAssignee,
} from '../lib/api';

type CrmTab = 'overview' | 'contacts' | 'outreach' | 'tasks' | 'timeline';
const VALID_TABS: CrmTab[] = ['overview', 'contacts', 'outreach', 'tasks', 'timeline'];

export default function CRMPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const paramTab = searchParams.get('tab') as CrmTab | null;
  const paramCompany = searchParams.get('company') || '';

  const [tab, setTab] = useState<CrmTab>(paramTab && VALID_TABS.includes(paramTab) ? paramTab : 'overview');
  const [focusCompanyId, setFocusCompanyId] = useState(paramCompany);
  const [globalSearch, setGlobalSearch] = useState('');
  const [contactCreateSig, setContactCreateSig] = useState(0);
  const [taskCreateSig, setTaskCreateSig] = useState(0);

  const [profile, setProfile] = useState<Profile>();
  const [authError, setAuthError] = useState('');
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

  const [companies, setCompanies] = useState<CrmCompany[]>([]);
  const [companiesTotal, setCompaniesTotal] = useState(0);
  const [contacts, setContacts] = useState<CrmContact[]>([]);
  const [contactsTotal, setContactsTotal] = useState(0);
  const [templates, setTemplates] = useState<EmailTemplateItem[]>([]);
  const [drafts, setDrafts] = useState<OutreachDraftItem[]>([]);
  const [tasks, setTasks] = useState<CrmTaskItem[]>([]);
  const [pendingTasksTotal, setPendingTasksTotal] = useState(0);
  const [overdueTasksTotal, setOverdueTasksTotal] = useState(0);
  const [assignees, setAssignees] = useState<SalesAssignee[]>([]);

  useEffect(() => {
    if (paramTab && VALID_TABS.includes(paramTab)) setTab(paramTab);
    if (paramCompany) setFocusCompanyId(paramCompany);
  }, [paramTab, paramCompany]);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setAuthError('');
    try {
      const me = await api<Profile>('/auth/me');
      setProfile(me);
    } catch (err) {
      setProfile(undefined);
      setAuthError(err instanceof ApiError && err.status === 401 ? '请先登录企业账户以使用 CRM 客户管理中心。' : (err as Error).message);
      setLoading(false);
      return;
    }

    const [coR, ctR, tpR, drR, tkR, ovR, asR] = await Promise.allSettled([
      api<CrmCompanyPage>('/companies?page=1&page_size=100'),
      api<CrmContactPage>('/contacts?page=1&page_size=100'),
      api<EmailTemplatePage>('/email-templates?page=1&page_size=100'),
      api<OutreachDraftPage>('/outreach-drafts?page=1&page_size=100'),
      api<CrmTaskPage>('/follow-up-tasks?page=1&page_size=100'),
      api<CrmTaskPage>('/follow-up-tasks?overdue=true&page=1&page_size=1'),
      api<{ items: SalesAssignee[] }>('/sales-assignees?page=1&page_size=50'),
    ]);

    if (coR.status === 'fulfilled') { setCompanies(coR.value.items || []); setCompaniesTotal(coR.value.total || 0); }
    if (ctR.status === 'fulfilled') { setContacts(ctR.value.items || []); setContactsTotal(ctR.value.total || 0); }
    if (tpR.status === 'fulfilled') setTemplates(tpR.value.items || []);
    if (drR.status === 'fulfilled') setDrafts(drR.value.items || []);
    if (tkR.status === 'fulfilled') {
      const list = tkR.value.items || [];
      setTasks(list);
      setPendingTasksTotal(list.filter(t => t.status === 'todo' || t.status === 'in_progress').length);
    }
    if (ovR.status === 'fulfilled') setOverdueTasksTotal(ovR.value.total || 0);
    if (asR.status === 'fulfilled') setAssignees(asR.value.items || []);
    setLoading(false);
  }, []);

  useEffect(() => {
    document.title = 'CRM Customer Management · GlobalLead AI';
    void loadAll();
  }, [loadAll]);

  function switchTab(next: CrmTab, cid?: string) {
    setTab(next);
    if (cid) setFocusCompanyId(cid);
    const sp = new URLSearchParams();
    sp.set('tab', next);
    if (cid) sp.set('company', cid);
    router.replace(`/crm?${sp.toString()}`, { scroll: false });
  }

  const pendingDraftsCount = drafts.filter(d => d.status === 'needs_review').length;

  return (
    <AppShell activePage="crm" profile={profile} authError={authError}>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
        <header className="card" style={{ padding: 18, display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
            <div>
              <h1 style={{ margin: 0, fontSize: 22 }}>CRM Customer Management</h1>
              <p className="kpi-sub" style={{ margin: '4px 0 0' }}>
                统一管理客户企业、联系人、英文开发信、销售跟进任务与沟通时间线
              </p>
            </div>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <button type="button" className="btn-primary" onClick={() => { switchTab('contacts'); setContactCreateSig(s => s + 1); }}>
                <Plus size={14} /> 添加联系人
              </button>
              <button type="button" className="btn-secondary" onClick={() => { switchTab('tasks'); setTaskCreateSig(s => s + 1); }}>
                <Clock3 size={14} /> 创建跟进任务
              </button>
              <button type="button" className="btn-ghost" onClick={() => void loadAll()} aria-label="刷新 CRM 数据">
                <RefreshCw size={14} /> 刷新
              </button>
            </div>
          </div>

          <input
            className="filter-in"
            type="search"
            value={globalSearch}
            onChange={e => setGlobalSearch(e.target.value)}
            placeholder="全局检索已入库 CRM 客户企业名称、国家、行业或域名…"
            aria-label="全局客户搜索"
          />
        </header>

        <section style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 170px), 1fr))', gap: 12 }} aria-label="CRM 核心指标">
          <div className="card" style={{ padding: 14 }}><div className="kpi-label">CRM 企业总数</div><div className="mono" style={{ fontSize: 24, fontWeight: 700 }}>{loading ? '—' : companiesTotal}</div></div>
          <div className="card" style={{ padding: 14 }}><div className="kpi-label">联系人总数</div><div className="mono" style={{ fontSize: 24, fontWeight: 700 }}>{loading ? '—' : contactsTotal}</div></div>
          <div className="card" style={{ padding: 14 }}><div className="kpi-label">待处理跟进任务</div><div className="mono" style={{ fontSize: 24, fontWeight: 700 }}>{loading ? '—' : pendingTasksTotal}</div></div>
          <div className="card" style={{ padding: 14 }}><div className="kpi-label">已逾期任务</div><div className="mono" style={{ fontSize: 24, fontWeight: 700, color: overdueTasksTotal > 0 ? 'var(--danger)' : undefined }}>{loading ? '—' : overdueTasksTotal}</div></div>
          <div className="card" style={{ padding: 14 }}><div className="kpi-label">待审核开发信</div><div className="mono" style={{ fontSize: 24, fontWeight: 700 }}>{loading ? '—' : pendingDraftsCount}</div></div>
        </section>

        <nav style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }} aria-label="CRM 模块切换">
          <button type="button" className={tab === 'overview' ? 'btn-primary' : 'btn-secondary'} onClick={() => switchTab('overview')}><Building2 size={14} /> 客户企业</button>
          <button type="button" className={tab === 'contacts' ? 'btn-primary' : 'btn-secondary'} onClick={() => switchTab('contacts')}><Users size={14} /> 联系人管理</button>
          <button type="button" className={tab === 'outreach' ? 'btn-primary' : 'btn-secondary'} onClick={() => switchTab('outreach')}><Mail size={14} /> AI 开发信中心</button>
          <button type="button" className={tab === 'tasks' ? 'btn-primary' : 'btn-secondary'} onClick={() => switchTab('tasks')}><Clock3 size={14} /> 销售跟进任务</button>
          <button type="button" className={tab === 'timeline' ? 'btn-primary' : 'btn-secondary'} onClick={() => switchTab('timeline')}><Activity size={14} /> 活动时间线</button>
        </nav>

        {notice && <div className="badge positive" role="status" style={{ padding: '8px 12px', alignSelf: 'flex-start' }}>{notice}</div>}
        {error && <div className="alert-bar" role="alert" style={{ marginBottom: 0 }}><span>{error}</span></div>}

        {!authError && (
          <>
            {tab === 'overview' && (
              <CRMCompaniesTab companies={companies} contacts={contacts} tasks={tasks} search={globalSearch} onJumpTab={(t, cid) => switchTab(t, cid)} />
            )}
            {tab === 'contacts' && (
              <CRMContactsTab profile={profile} companies={companies} drafts={drafts} tasks={tasks} initialCompanyId={focusCompanyId} openCreateSignal={contactCreateSig} onRefreshGlobal={loadAll} onNotice={setNotice} onError={setError} />
            )}
            {tab === 'outreach' && (
              <CRMOutreachCenter profile={profile} companies={companies} contacts={contacts} templates={templates} drafts={drafts} onRefresh={loadAll} onNotice={setNotice} onError={setError} />
            )}
            {tab === 'tasks' && (
              <CRMTasksTab companies={companies} contacts={contacts} drafts={drafts} assignees={assignees} initialCompanyId={focusCompanyId} openCreateSignal={taskCreateSig} onRefreshGlobal={loadAll} onNotice={setNotice} onError={setError} />
            )}
            {tab === 'timeline' && (
              <CRMTimelineTab companies={companies} contacts={contacts} initialCompanyId={focusCompanyId} onNotice={setNotice} onError={setError} />
            )}
          </>
        )}
      </div>
    </AppShell>
  );
}
