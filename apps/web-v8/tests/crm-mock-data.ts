import type { Page } from '@playwright/test';

export const CO_ID = 'aaaaaaaa-1111-4111-8111-111111111111';
export const CT_ID = 'bbbbbbbb-2222-4222-8222-222222222222';
export const TP_ID = 'cccccccc-3333-4333-8333-333333333333';
export const DR_ID = 'dddddddd-4444-4444-8444-444444444444';
export const TK_ID = 'eeeeeeee-5555-4555-8555-555555555555';

export async function setupCrmMockApi(page: Page) {
  const companies = [{
    id: CO_ID, name: 'Keller Automotive Systems GmbH', domain: 'keller-auto-sys.de',
    country: 'Germany', industry: 'Automotive Tier-1', notes: 'Seat frame buyer',
    created_at: '2026-12-01T08:00:00Z', updated_at: '2026-12-06T09:00:00Z',
  }];
  const contacts = [{
    id: CT_ID, company_id: CO_ID, full_name: 'Lukas Weber', job_title: 'Head of Procurement',
    department: 'Purchasing', business_email: 'l.weber@keller-auto-sys.de', phone: '+49-711-555019',
    country: 'Germany', preferred_language: 'en', source_type: 'authorized_business',
    source_reference: 'Automechanika 2026 Business Card', collection_purpose: 'B2B supplier inquiry',
    lawful_basis_reference: 'LEGIT-2026-001', verification_status: 'verified', verification_reference: 'Manual domain check',
    archived: false, anonymized: false, version: 1, email_eligibility: 'allowed',
    created_at: '2026-12-02T09:00:00Z', updated_at: '2026-12-06T09:00:00Z',
  }];
  const templates = [{
    id: TP_ID, name: 'Tier-1 Seat Frame Intro (EN)', category: 'first_contact',
    subject_template: 'Seat Frame Supply Inquiry for {{company_name}}',
    body_template: 'Hello {{contact_name}}, we manufacture {{product_name}} for {{company_name}}.',
    archived: false, version: 1, created_at: '2026-12-01T08:00:00Z', updated_at: '2026-12-06T08:00:00Z',
  }];
  const drafts = [{
    id: DR_ID, company_id: CO_ID, contact_id: CT_ID, template_id: TP_ID, template_version: 1,
    subject: 'Seat Frame Supply Inquiry for Keller Automotive Systems GmbH',
    body_text: 'Hello Lukas Weber,\n\nWe manufacture Automotive Seat Frames for Keller Automotive Systems GmbH.',
    generation_method: 'rule_based', evidence_references: [{ id: 'ev-1', url: 'https://keller-auto-sys.de/about' }],
    missing_information: [], status: 'needs_review', reviewed_by: null, approved_at: null, version: 1,
    created_at: '2026-12-05T10:00:00Z', updated_at: '2026-12-06T10:00:00Z',
  }];
  const tasks = [{
    id: TK_ID, company_id: CO_ID, contact_id: CT_ID, outreach_draft_id: DR_ID,
    title: '跟进 Keller Automotive 座椅骨架样品需求', description: '确认 IATF 16949 认证文件与交期',
    task_type: 'follow_up', priority: 'high', status: 'todo', due_at: '2026-12-05T10:00:00Z',
    assigned_to: 'u1', completed_at: null, overdue: true, version: 1,
    created_at: '2026-12-04T08:00:00Z', updated_at: '2026-12-06T08:00:00Z',
  }];
  const activities = [{
    id: 'act-1', activity_at: '2026-12-06T08:30:00Z', activity_type: 'draft_needs_review',
    source_type: 'system', description: '开发信提交管理员审核', created_by: 'u1',
    contact_id: CT_ID, related_draft_id: DR_ID,
  }, {
    id: 'act-2', activity_at: '2026-12-05T14:20:00Z', activity_type: 'external_contact',
    source_type: 'manual', description: '电话沟通确认 Q1 试产窗口', created_by: 'u1',
    contact_id: CT_ID, related_draft_id: null,
  }];

  await page.route('**/api/v1/**', async route => {
    const url = new URL(route.request().url());
    const p = url.pathname.replace('/api/v1', '');
    const m = route.request().method();

    if (p === '/auth/me') return route.fulfill({ json: { id: 'u1', email: 'admin@globallead.test', organization: 'GlobalLead QA Org', role: 'admin' } });
    if (p === '/companies') return route.fulfill({ json: { items: companies, total: companies.length, page: 1, page_size: 100 } });
    if (p === `/companies/${CO_ID}`) return route.fulfill({ json: companies[0] });
    if (p === `/catalog/companies/${CO_ID}`) return route.fulfill({ status: 404, json: { detail: 'not in catalog' } });
    if (p === '/contacts' && m === 'GET') return route.fulfill({ json: { items: contacts, total: contacts.length, page: 1, page_size: 20 } });
    if (p === `/contacts/${CT_ID}`) {
      return route.fulfill({
        json: {
          contact: contacts[0], email_eligibility: 'allowed', phone_eligibility: 'permission_unknown',
          preferences: [{ id: 'pr-1', channel: 'email', status: 'allowed', basis: 'LEGIT-2026-001', reason: 'Business card consent', actor_id: 'u1', created_at: '2026-12-03T10:00:00Z' }],
        },
      });
    }
    if (p === '/email-templates' && m === 'GET') return route.fulfill({ json: { items: templates, total: templates.length, page: 1, page_size: 20 } });
    if (p === `/email-templates/${TP_ID}`) {
      return route.fulfill({ json: { template: templates[0], history: { items: [{ id: 'rev-1', version: 1, created_at: '2026-12-01T08:00:00Z', content: templates[0] }], total: 1, page: 1, page_size: 20 } } });
    }
    if (p === `/companies/${CO_ID}/outreach-evidence`) {
      return route.fulfill({ json: [{ id: 'ev-1', url: 'https://keller-auto-sys.de/about', excerpt: 'Keller Automotive Systems manufactures precision automotive seat structures.' }] });
    }
    if (p === '/outreach-drafts' && m === 'GET') return route.fulfill({ json: { items: drafts, total: drafts.length, page: 1, page_size: 20 } });
    if (p === `/outreach-drafts/${DR_ID}` && m === 'GET') {
      return route.fulfill({ json: { draft: drafts[0], contact_eligibility: 'allowed', evidence_current: true, history: { items: [{ id: 'dh-1', activity_at: '2026-12-06T08:30:00Z', activity_type: 'draft_needs_review', description: '', revision: { version: 1, status: 'needs_review', subject: drafts[0].subject, body_text: drafts[0].body_text } }], total: 1, page: 1, page_size: 20 } } });
    }
    if (p === '/follow-up-tasks' && m === 'GET') return route.fulfill({ json: { items: tasks, total: tasks.length, page: 1, page_size: 20 } });
    if (p === '/sales-assignees') return route.fulfill({ json: { items: [{ id: 'u1', email: 'admin@globallead.test' }], total: 1, page: 1, page_size: 50 } });
    if (p === `/companies/${CO_ID}/activities` && m === 'GET') return route.fulfill({ json: { items: activities, total: activities.length, page: 1, page_size: 20 } });
    return route.fulfill({ status: 200, json: {} });
  });
}
