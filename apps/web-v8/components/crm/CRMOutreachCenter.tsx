'use client';

import React, { useState } from 'react';
import { Eye, FileText, Mail } from 'lucide-react';
import type { CrmCompany, CrmContact, EmailTemplateItem, OutreachDraftItem, Profile } from '../../lib/api';
import CRMOutreachDrafts from './CRMOutreachDrafts';
import CRMOutreachGenerate from './CRMOutreachGenerate';
import CRMTemplatesPanel from './CRMTemplatesPanel';

type Props = {
  profile?: Profile;
  companies: CrmCompany[];
  contacts: CrmContact[];
  templates: EmailTemplateItem[];
  drafts: OutreachDraftItem[];
  onRefresh: () => Promise<void>;
  onNotice: (msg: string) => void;
  onError: (msg: string) => void;
};

export default function CRMOutreachCenter(props: Props) {
  const [subTab, setSubTab] = useState<'drafts' | 'generate' | 'templates'>('drafts');
  const [focusDraftId, setFocusDraftId] = useState<string | undefined>(undefined);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between' }}>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button type="button" className={subTab === 'drafts' ? 'btn-primary' : 'btn-secondary'} onClick={() => setSubTab('drafts')}>
            <Mail size={14} /> 草稿编辑与审核（{props.drafts.length}）
          </button>
          <button type="button" className={subTab === 'generate' ? 'btn-primary' : 'btn-secondary'} onClick={() => setSubTab('generate')}>
            <Eye size={14} /> 规则生成与预览（¥0）
          </button>
          <button type="button" className={subTab === 'templates' ? 'btn-primary' : 'btn-secondary'} onClick={() => setSubTab('templates')}>
            <FileText size={14} /> 英文模板管理（{props.templates.length}）
          </button>
        </div>
        <span className="badge caution">草稿模式（支持模板生成、编辑与审核）</span>
      </div>

      {subTab === 'drafts' && (
        <CRMOutreachDrafts
          profile={props.profile}
          companies={props.companies}
          drafts={props.drafts}
          initialDraftId={focusDraftId}
          onRefresh={props.onRefresh}
          onNotice={props.onNotice}
          onError={props.onError}
        />
      )}

      {subTab === 'generate' && (
        <CRMOutreachGenerate
          profile={props.profile}
          companies={props.companies}
          contacts={props.contacts}
          templates={props.templates}
          onCreated={async draft => {
            await props.onRefresh();
            setFocusDraftId(draft.id);
            setSubTab('drafts');
          }}
          onNotice={props.onNotice}
          onError={props.onError}
        />
      )}

      {subTab === 'templates' && (
        <CRMTemplatesPanel
          templates={props.templates}
          onRefresh={props.onRefresh}
          onNotice={props.onNotice}
          onError={props.onError}
        />
      )}
    </div>
  );
}
