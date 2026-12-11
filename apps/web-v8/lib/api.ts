export type DatasetPermission = {
  reference?: string;
  source_locator?: string;
  expires_at?: string;
  ai_allowed?: boolean;
};

export type CompanySource = {
  id: string;
  label?: string;
  type?: string;
  permission?: DatasetPermission | null;
};

export type RelatedRecord = {
  id: string;
  kind: string;
  line: number;
  fields: Record<string, unknown>;
};

export type ReviewedResearchLink = {
  job_id: string;
  candidate_id: string;
  normalized_host?: string;
};

export type Company = {
  id: string;
  name: string;
  country: string;
  industry: string;
  domain: string | null;
  notes: string;
  identity_status: string;
  import_id: string;
  line: number;
  updated_at: string;
  favorite?: boolean;
  sources?: CompanySource[];
  related_records?: RelatedRecord[];
  reviewed_research?: ReviewedResearchLink[];
};

export type CompanyPage = {
  items: Company[];
  total: number;
  page: number;
  page_size: number;
};

export type Overview = {
  company_count: number;
  pending_review_rows: number;
  valid_enterprises: number;
  distributions: {
    country: { value: string; count: number }[];
    industry: { value: string; count: number }[];
  };
};

export type Profile = {
  id: string;
  email: string;
  organization: string;
  role: string;
};

export type MatchItem = {
  id: string;
  summary: string;
  matched_terms?: string[];
  recommended?: boolean;
  relationship?: string;
  acquisition_classification?: string;
  purchase_record_ids?: string[];
  website_purchase_evidence?: boolean;
  evidence_layers?: {
    purchase_facts?: { trade_record_ids?: string[]; website_evidence_ids?: string[] };
    company_products?: string[];
    application_matches?: string[];
    inference?: { relationship?: string; scores?: Record<string, number> };
  };
  trade_history: { id?: string; direction?: string; product_desc?: string }[];
  hs_candidates?: string[];
};

export type WebsiteEvidencePage = {
  id: string;
  source_url: string;
  source_type: string;
  fetched_at: string;
  retain_until: string;
  evidence: {
    id: string;
    source_excerpt: string;
    source_locator: string;
    verification_status: string;
  }[];
};

export type WebsiteEvidenceResponse = {
  status: string;
  pages: WebsiteEvidencePage[];
};

export type FollowUpTask = {
  id: string;
  title: string;
  due_at: string;
  company_id: string;
};

export type FollowUpTaskPage = {
  items: FollowUpTask[];
  total: number;
};

export type UsageCurrent = {
  period_start: string;
  period_end: string;
  metrics: Record<string, { used: number; reserved: number }>;
};

export type OfflineKnowledgeStats = {
  available: boolean;
  source_tag: string;
  review_status?: string;
  companies_total: number;
  companies_with_products: number;
  products_total: number;
  built_at?: string | null;
  company_evidence_backed?: boolean;
  crm_write?: boolean;
  ai_allowed?: boolean;
  model_calls?: number;
};

export type OfflineSearchItem = {
  canonical_id: string;
  domain: string | null;
  name: string;
  country: string | null;
  main_business: string;
  product_categories: string[];
  products_count: number;
  last_crawled: string | null;
  source_tag: string;
  review_status: string;
};

export type OfflineSearchResponse = {
  items: OfflineSearchItem[];
  count: number;
  query: string;
  country: string;
  source_tag: string;
  company_evidence_backed: boolean;
  crm_write: boolean;
  model_calls: number;
};

export type OfflineProductDetail = {
  product_id: string;
  name: string;
  category_id: string | null;
  category_name: string | null;
  taxonomy_status: string | null;
  confidence: number | null;
  source: string | null;
  page_role: string | null;
  source_url: string | null;
  selector: string | null;
  snippet: string | null;
  last_seen: string | null;
  source_tag: string;
};

export type OfflineCompanyProfile = {
  canonical_id: string;
  company_id: string;
  domain: string | null;
  domain_root: string | null;
  website: string | null;
  display_name: string | null;
  legal_name: string | null;
  country: string | null;
  main_business: string;
  product_categories: string[];
  industries_served: string[];
  applications: string[];
  products: string[];
  product_details: OfflineProductDetail[];
  products_count: number;
  pages_ok: number;
  classification_status: string | null;
  confidence: number | null;
  quality_score: number | null;
  last_crawled: string | null;
  source_tag: string;
  review_status: string;
  company_evidence_backed: boolean;
  crm_write: boolean;
  ai_allowed: boolean;
  model_calls: number;
};

export type LocalCatalogStatus = {
  enabled: boolean;
  enhanced?: boolean;
  scope?: string;
  ai_allowed?: boolean;
  online_allowed?: boolean;
  companies_total?: number;
  trade_records_total?: number;
};

export type LocalMatchItem = {
  canonical_id?: string;
  id?: string;
  company_id?: string;
  name?: string;
  company_name?: string;
  domain?: string | null;
  country?: string | null;
  industry?: string | null;
  identity_status?: string | null;
  score?: number | null;
  matched_products?: string[];
  products?: string[];
  trade_count?: number | null;
  source?: string | null;
  reason?: string | null;
};

export type LocalMatchResponse = {
  items?: LocalMatchItem[];
  matches?: LocalMatchItem[];
  total?: number;
  count?: number;
  summary?: Record<string, unknown> | null;
  elapsed_ms?: number | null;
};

export type LocalContactItem = {
  name: string;
  title: string;
  email: string;
  phone: string;
  source_family: string;
  confidence: number;
};

export type LocalCompanyDetail = {
  canonical_id?: string;
  name: string;
  domain: string | null;
  country: string | null;
  industry?: string | null;
  contacts?: LocalContactItem[];
  notes?: string | null;
  identity_status: string;
  address?: string | null;
  registration_id?: string | null;
  is_branch?: boolean | null;
  quality_score?: number | null;
  identity_records?: Record<string, unknown>[];
  related_counts?: Record<string, number>;
  products?: (string | Record<string, unknown>)[];
  trade_observations?: Record<string, unknown>[];
  purchase_relationship?: Record<string, unknown> | null;
  ai_analysis?: Record<string, unknown> | null;
  website_knowledge?: {
    main_business: string[];
    products: string[];
    product_categories: string[];
    application_industries: string[];
    business_scope: string[];
    updated_at: string | null;
    evidence: { fingerprint: string; value: string; source_excerpt: string; source_url: string; locator: string }[];
  };
  offline_website_knowledge?: OfflineCompanyProfile | null;
};

export type CrmCompany = {
  id: string;
  name: string;
  domain: string | null;
  country: string;
  industry: string;
  notes: string;
  created_at: string;
  updated_at: string;
};

export type CrmCompanyPage = {
  items: CrmCompany[];
  total: number;
  page: number;
  page_size: number;
};

export type CrmContact = {
  id: string;
  company_id: string;
  full_name: string;
  job_title: string;
  department: string;
  business_email: string | null;
  phone: string;
  country: string;
  preferred_language: string;
  source_type: 'manual' | 'authorized_business' | 'authorized_material';
  source_reference: string;
  collection_purpose: string;
  lawful_basis_reference: string;
  verification_status: string;
  verification_reference: string;
  archived: boolean;
  anonymized: boolean;
  version: number;
  email_eligibility?: string;
  created_at: string;
  updated_at: string;
};

export type CrmContactPage = {
  items: CrmContact[];
  total: number;
  page: number;
  page_size: number;
};

export type EmailTemplateItem = {
  id: string;
  name: string;
  category: string;
  subject_template: string;
  body_template: string;
  archived: boolean;
  version: number;
  created_at: string;
  updated_at: string;
};

export type EmailTemplatePage = {
  items: EmailTemplateItem[];
  total: number;
  page: number;
  page_size: number;
};

export type OutreachDraftItem = {
  id: string;
  company_id: string;
  contact_id: string | null;
  template_id: string;
  template_version: number;
  subject: string;
  body_text: string;
  generation_method: string;
  evidence_references: { id: string; url: string; excerpt?: string }[];
  missing_information: string[];
  status: 'draft' | 'needs_review' | 'approved' | 'revision_requested' | 'archived';
  reviewed_by: string | null;
  approved_at: string | null;
  version: number;
  created_at: string;
  updated_at: string;
};

export type OutreachDraftPage = {
  items: OutreachDraftItem[];
  total: number;
  page: number;
  page_size: number;
};

export type SalesAssignee = {
  id: string;
  email: string;
};

export type CrmTaskItem = {
  id: string;
  company_id: string;
  contact_id: string | null;
  outreach_draft_id: string | null;
  title: string;
  description: string;
  task_type: string;
  priority: 'low' | 'normal' | 'high';
  status: 'todo' | 'in_progress' | 'completed' | 'cancelled';
  due_at: string | null;
  assigned_to: string | null;
  completed_at: string | null;
  overdue: boolean;
  version: number;
  created_at: string;
  updated_at: string;
};

export type CrmTaskPage = {
  items: CrmTaskItem[];
  total: number;
  page: number;
  page_size: number;
};

export type CustomerActivityItem = {
  id: string;
  activity_at: string;
  activity_type: string;
  source_type: string;
  description: string;
  created_by: string;
  contact_id: string | null;
  related_draft_id: string | null;
};

export type CustomerActivityPage = {
  items: CustomerActivityItem[];
  total: number;
  page: number;
  page_size: number;
};

export type TradeScope = 'authorized_dataset' | 'synthetic';

export type TradeRecordItem = {
  id: string;
  scope: TradeScope;
  hs_code: string;
  hs_version: string;
  product: string;
  origin: string;
  destination: string;
  direction: 'import' | 'export';
  trade_date: string;
  importer: string;
  exporter: string;
  importer_key: string;
  exporter_key: string;
  quantity?: string | number | null;
  quantity_unit?: string | null;
  amount?: string | number | null;
  currency?: string | null;
};

export type TradeRecordsResponse = {
  items: TradeRecordItem[];
  has_more: boolean;
};

export type TradeEvidenceItem = {
  batch_id: string;
  source: {
    type?: string;
    label?: string;
    namespace?: string;
    format?: string;
  };
  line: number;
  locator: string;
  ingested_at: string;
};

export type TradeRelationshipNode = {
  id: string;
  label: string;
  kind: 'company' | 'product';
  country?: string;
  roles?: ('importer' | 'exporter')[];
  version?: string;
  catalog_id?: string;
};

export type TradeRelationshipEdge = {
  exporter: string;
  importer: string;
  product: string;
  records: number;
};

export type TradeRelationshipsResponse = {
  nodes: TradeRelationshipNode[];
  edges: TradeRelationshipEdge[];
  records: number;
};

export type TradeTrendPoint = {
  month: string;
  records: number;
  quantity: Record<string, string | number>;
  amount: Record<string, string | number>;
  change: {
    records: number;
    quantity?: Record<string, string | number>;
    amount?: Record<string, string | number>;
  } | null;
};

export type TradeRuleScoreResponse = {
  scores: Record<string, number>;
  explanation: unknown;
  scope: TradeScope;
  ai: { status: string; summary?: string } | null;
  trade_id: string;
  catalog_id: string | null;
  version: string;
};

export type TradeSubscriptionItem = {
  id: string;
  scope: TradeScope;
  filters: Record<string, string>;
};

export type TradeAlertItem = {
  id: string;
  read_at: string | null;
  created_at: string;
  trade: TradeRecordItem;
};

export type CostObject = { peak?: string | number; off_peak?: string | number };

export type AnalysisItem = {
  id?: string;
  company_id?: string;
  status?: string;
  reason?: string;
  analysis?: unknown;
  usage?: { prompt_cache_hit_tokens?: number; total_tokens?: number };
  estimated_cny?: number | CostObject | null;
  actual_cny?: number | string | null;
  historical_cny?: number | CostObject | null;
  cached?: boolean;
  created_at?: string;
  model?: string;
  model_name?: string;
};

export type AnalysisResponse = {
  operation_id?: string;
  items?: AnalysisItem[];
  search_calls?: number;
};

export type CrmReviewResponse = {
  catalog_id: string;
  company_id: string;
  line?: number;
};

export type AiBucket = 'blocked' | 'cached' | 'completed' | 'missing' | 'pending';

export function classifyAiBucket(ai?: AnalysisItem): AiBucket {
  if (!ai) return 'pending';
  if (ai.status === 'missing') return 'missing';
  if (ai.status === 'blocked' || !!ai.reason) return 'blocked';
  if (ai.cached === true) return 'cached';
  if (ai.status === 'completed') return 'completed';
  return 'pending';
}

export function formatEstimatedCny(val?: number | CostObject | null): string | null {
  if (val === null || val === undefined) return null;
  if (typeof val === 'number' && Number.isFinite(val)) return `¥${val} CNY`;
  if (typeof val === 'object') {
    const peak = val.peak !== undefined && val.peak !== null ? `¥${val.peak}` : null;
    const off = val.off_peak !== undefined && val.off_peak !== null ? `¥${val.off_peak}` : null;
    if (peak && off) return `${peak}（高峰）/ ${off}（非高峰）CNY`;
    if (peak) return `${peak} CNY`;
    if (off) return `${off} CNY`;
  }
  return null;
}

export function isValidFutureDate(s?: string | null): 'valid' | 'expired' | 'invalid' {
  if (!s) return 'invalid';
  const ts = new Date(s).getTime();
  if (Number.isNaN(ts)) return 'invalid';
  return ts > Date.now() ? 'valid' : 'expired';
}

export class ApiError extends Error {
  constructor(public status: number, message: string, public detail?: string) {
    super(message);
  }
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const start = performance.now();
  const headers = new Headers(init.headers);
  if (init.body) headers.set('Content-Type', 'application/json');
  if (init.method && init.method !== 'GET') headers.set('x-globallead-request', '1');

  const response = await fetch('/api/v1' + path, {
    ...init,
    headers,
    credentials: 'same-origin',
    cache: 'no-store',
  });
  try {
    performance.measure('api:' + path, { start, end: performance.now() });
  } catch { /* ignore */ }

  if (!response.ok) {
    let detail = '';
    try {
      const errJson = await response.json() as { detail?: string };
      if (typeof errJson?.detail === 'string') detail = errJson.detail;
    } catch { /* ignore non-JSON */ }
    const messages: Record<number, string> = {
      401: '请登录现有账户',
      403: detail || '当前账户无权执行此操作',
      409: detail || '数据状态冲突，请刷新后重试',
      422: detail || '提交参数不符合业务要求',
      429: '请求过于频繁，请稍后重试',
      502: '服务暂时不可用，请稍后重试',
      504: '响应超时，请先查询已有结果',
    };
    throw new ApiError(response.status, messages[response.status] ?? (detail || `请求失败（${response.status}）`), detail);
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

export function formatDate(s?: string | null): string {
  if (!s) return '—';
  const d = new Date(s);
  if (Number.isNaN(d.getTime())) return '无效日期';
  return d.toLocaleString('zh-CN', { timeZone: 'Asia/Shanghai', hour12: false });
}

export function identityLabel(status?: string): string {
  return ({ confirmed: '身份已确认', candidate: '待核验', lead: '线索' } as Record<string, string>)[status ?? ''] ?? '未知';
}

export function identityLevel(status?: string): 'positive' | 'caution' | 'danger' {
  return status === 'confirmed' ? 'positive' : 'caution';
}

export function safeUrl(s?: string | null): string | undefined {
  if (!s) return undefined;
  try {
    const u = new URL(s.startsWith('http://') || s.startsWith('https://') ? s : `https://${s}`);
    return ['https:', 'http:'].includes(u.protocol) ? u.href : undefined;
  } catch { return undefined; }
}

export const date = formatDate;
export const identity = identityLabel;

export function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  return parts.length ? parts.slice(0, 2).map(w => w[0]).join('').toUpperCase() : 'GL';
}
