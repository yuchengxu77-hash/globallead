import type { CrmContact, EmailTemplateItem, OutreachDraftItem } from './api';

export type ContactPreferenceRecord = {
  id: string;
  channel: 'email' | 'phone';
  status: 'unknown' | 'allowed' | 'blocked' | 'opted_out';
  basis: string;
  reason: string;
  actor_id: string;
  created_at: string;
};

export type ContactDetailResponse = {
  contact: CrmContact;
  email_eligibility: string;
  phone_eligibility: string;
  preferences: ContactPreferenceRecord[];
};

export type EmailTemplateRevision = {
  id: string;
  version: number;
  created_at: string;
  content: {
    name: string;
    category: string;
    subject_template: string;
    body_template: string;
    archived?: boolean;
  };
};

export type EmailTemplateDetailResponse = {
  template: EmailTemplateItem;
  history: { items: EmailTemplateRevision[]; total: number; page: number; page_size: number };
};

export type OutreachEvidenceItem = {
  id: string;
  url: string;
  excerpt: string;
};

export type DraftHistoryItem = {
  id: string;
  activity_at: string;
  activity_type: string;
  description: string;
  revision?: { version: number; status: string; subject: string; body_text: string } | null;
};

export type OutreachDraftDetailResponse = {
  draft: OutreachDraftItem;
  contact_eligibility: string;
  evidence_current: boolean;
  history: { items: DraftHistoryItem[]; total: number; page: number; page_size: number };
};

export const TEMPLATE_VARIABLES = [
  'company_name',
  'contact_name',
  'contact_title',
  'product_name',
  'product_category',
  'target_market',
  'sender_company',
  'sender_name',
] as const;

export const VERIFICATION_LABELS: Record<string, string> = {
  unknown: '未核验',
  unverified: '待核验',
  verified: '已核验',
  invalid: '无效邮箱',
  opted_out: '已退出',
};

export const ELIGIBILITY_LABELS: Record<string, string> = {
  allowed: '允许联系',
  unverified: '邮箱未核验',
  permission_unknown: '许可未知',
  suppressed: '禁止联系',
  archived: '已归档',
  no_contact: '无联系人',
};

export const DRAFT_STATUS_LABELS: Record<string, string> = {
  draft: '草稿',
  needs_review: '待审核',
  approved: '已批准',
  revision_requested: '退回修改',
  archived: '已归档',
};

export const TASK_STATUS_LABELS: Record<string, string> = {
  todo: '待处理',
  in_progress: '进行中',
  completed: '已完成',
  cancelled: '已取消',
};

export const ACTIVITY_TYPE_LABELS: Record<string, string> = {
  external_contact: '外部沟通',
  reply_recorded: '邮件回复',
  materials_prepared: '资料准备',
  meeting: '会议/拜访',
  follow_up_later: '待跟进记录',
  note: '备注记录',
  contact_created: '创建联系人',
  contact_updated: '更新联系人',
  contact_preference: '联系偏好变更',
  contact_verification: '邮箱核验变更',
  contact_archived: '归档联系人',
  contact_anonymized: '匿名化联系人',
  draft_generated: '生成开发信',
  draft_edited: '编辑开发信',
  draft_needs_review: '提交开发信审核',
  draft_approved: '批准开发信',
  draft_revision_requested: '退回开发信',
  draft_archived: '归档开发信',
  task_created: '创建跟进任务',
  task_updated: '更新跟进任务',
  task_completed: '完成跟进任务',
  task_cancelled: '取消跟进任务',
};

export function eligibilityBadgeClass(status?: string): string {
  if (status === 'allowed' || status === 'verified') return 'badge positive';
  if (status === 'suppressed' || status === 'invalid' || status === 'opted_out') return 'badge danger';
  return 'badge caution';
}

export function toAwareIso(localValue: string): string | null {
  if (!localValue.trim()) return null;
  const d = new Date(localValue);
  return Number.isNaN(d.getTime()) ? null : d.toISOString();
}
