import { test, expect, type Page } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';

const SHOT_DIR = path.resolve(__dirname, '../../../docs/v8/phase-2/screenshots/v3-prod');
fs.mkdirSync(SHOT_DIR, { recursive: true });

const ID_A = '11111111-1111-4111-8111-111111111111';
const ID_B = '22222222-2222-4222-8222-222222222222';
const ID_C = '33333333-3333-4333-8333-333333333333';

const COMPANIES = [
  {
    id: ID_A, name: 'Keller Automotive Systems GmbH', country: 'Germany', industry: 'Automotive Tier-1',
    domain: 'keller-auto-sys.de', notes: 'Seat frame stamping Tier-1 in Stuttgart.',
    identity_status: 'confirmed', import_id: 'imp-de', line: 42, updated_at: '2026-12-05T09:00:00Z',
    favorite: false, reviewed_research: [{ job_id: 'job-a', candidate_id: 'cand-a' }],
  },
  {
    id: ID_B, name: 'Midwest Air & Blower Solutions Inc.', country: 'United States', industry: 'Industrial Machinery',
    domain: 'midwest-blowers.com', notes: 'North American ring blower distributor.',
    identity_status: 'candidate', import_id: 'imp-us', line: 108, updated_at: '2026-12-04T15:30:00Z',
    favorite: true, reviewed_research: [{ job_id: 'job-b', candidate_id: 'cand-b' }],
  },
  {
    id: ID_C, name: 'Nagoya Precision Seating Co., Ltd.', country: 'Japan', industry: 'Automotive Components',
    domain: 'nagoya-seating.co.jp', notes: 'Seat slide rails and frame welding.',
    identity_status: 'confirmed', import_id: 'imp-jp', line: 77, updated_at: '2026-12-03T11:00:00Z',
    favorite: false, reviewed_research: [{ job_id: 'job-c', candidate_id: 'cand-c' }],
  },
];

async function setupMockApi(page: Page, opts: { analyzeMode?: 'out_of_order' | 'timeout'; overviewStatus?: number; authStatus?: number } = {}) {
  let analyzeCalls = 0;
  let crmPayloads: unknown[] = [];

  await page.route('**/api/v1/**', async route => {
    const url = new URL(route.request().url());
    const p = url.pathname.replace('/api/v1', '');
    if (p === '/auth/me') {
      if (opts.authStatus === 401) return route.fulfill({ status: 401, json: { detail: '请先登录' } });
      return route.fulfill({ json: { id: 'u1', email: 'qa@globallead.test', organization: '华东精密 · 欧洲组', role: 'admin' } });
    }
    if (p === '/catalog/overview') {
      if (opts.overviewStatus) return route.fulfill({ status: opts.overviewStatus, json: { detail: '后端异常' } });
      return route.fulfill({
        json: {
          company_count: 2764180, valid_enterprises: 418920, pending_review_rows: 142,
          distributions: { country: [{ value: 'Germany', count: 84200 }, { value: 'United States', count: 69100 }], industry: [] },
        },
      });
    }
    if (p === '/follow-up-tasks') {
      return route.fulfill({ json: { total: 1, items: [{ id: 't1', title: '复核 Keller Automotive 采购联系人', due_at: '2026-12-06T09:00:00Z', company_id: ID_A }] } });
    }
    if (p === '/usage/current') {
      return route.fulfill({ json: { period_start: '2026-12-01T00:00:00Z', period_end: '2027-01-01T00:00:00Z', metrics: { ai_analyses: { used: 18, reserved: 2 } } } });
    }
    if (p === '/catalog/companies') {
      return route.fulfill({ json: { items: COMPANIES, total: 3, page: 1, page_size: 25 } });
    }
    if (p.endsWith('/crm') && route.request().method() === 'POST') {
      const body = route.request().postDataJSON();
      crmPayloads.push(body);
      const cid = p.split('/')[3];
      if (cid === ID_C) return route.fulfill({ status: 409, json: { detail: 'Company already reviewed into CRM' } });
      return route.fulfill({ status: 200, json: { catalog_id: cid, company_id: '99999999-9999-4999-8999-999999999999', line: 42 } });
    }
    if (p.endsWith('/favorite')) {
      return route.fulfill({ json: { favorite: url.searchParams.get('saved') === 'true' } });
    }
    if (p.startsWith('/catalog/companies/')) {
      const id = p.split('/').pop();
      return route.fulfill({ json: COMPANIES.find(c => c.id === id) ?? COMPANIES[0] });
    }
    if (p.includes('/cand-b/website-evidence')) {
      // B4 negative: invalid retain_until date
      return route.fulfill({
        json: {
          status: 'approved',
          pages: [{ id: 'pb', source_url: 'https://midwest-blowers.com/oem', source_type: '官网', fetched_at: '2026-12-01T00:00:00Z', retain_until: 'not-a-valid-date',
            evidence: [{ id: 'eb', source_excerpt: 'SHOULD_NOT_BE_VISIBLE_INVALID_DATE', source_locator: 'p.oem', verification_status: 'verified' }] }],
        },
      });
    }
    if (p.includes('/cand-c/website-evidence')) {
      // B4 negative: revoked evidence
      return route.fulfill({
        json: {
          status: 'revoked',
          pages: [{ id: 'pc', source_url: 'https://nagoya-seating.co.jp/p', source_type: '官网', fetched_at: '2026-12-01T00:00:00Z', retain_until: '2027-08-01T00:00:00Z',
            evidence: [{ id: 'ec', source_excerpt: 'SHOULD_NOT_BE_VISIBLE_REVOKED', source_locator: 'p.prod', verification_status: 'rejected' }] }],
        },
      });
    }
    if (p.includes('/website-evidence')) {
      return route.fulfill({
        json: {
          status: 'approved',
          pages: [{ id: 'pa', source_url: 'https://keller-auto-sys.de/procurement', source_type: '官网采购页', fetched_at: '2026-12-03T06:22:00Z', retain_until: '2027-06-30T00:00:00Z',
            evidence: [{ id: 'ea', source_excerpt: 'Qualifying Tier-2 partners for automotive seat frame stamping.', source_locator: 'section#proc > p:nth-of-type(2)', verification_status: 'verified' }] }],
        },
      });
    }
    if (p === '/catalog/match') {
      return route.fulfill({
        json: [{
          id: ID_A, summary: '主营座椅骨架冲压与焊接。', matched_terms: ['seat frame'],
          evidence_layers: { purchase_facts: { trade_record_ids: ['tr1', 'tr2'], website_evidence_ids: ['ea'] }, company_products: ['Seat Frame Assemblies', 'High-Strength Stamping'] },
          trade_history: [{ id: 'tr1', direction: 'import', product_desc: 'seat frame' }, { id: 'tr2', direction: 'import', product_desc: 'stamping' }],
          hs_candidates: ['9401.99', '8708.29'],
        }],
      });
    }
    if (p === '/catalog/analyze-list') {
      analyzeCalls += 1;
      if (opts.analyzeMode === 'timeout') return route.fulfill({ status: 504, json: { detail: 'Gateway timeout' } });
      // B1 + B5: out-of-order (C then A, duplicate A, missing B), object cost on C, cached null cost on A!
      return route.fulfill({
        json: {
          operation_id: 'op-1', search_calls: 0,
          items: [
            { id: ID_C, status: 'completed', cached: false, estimated_cny: { peak: '0.06', off_peak: '0.03' }, analysis: { summary: 'C 企业分析完成（对象费用）' } },
            { id: ID_A, status: 'completed', cached: true, estimated_cny: null, analysis: { summary: 'A 企业缓存复用结果' } },
            { id: ID_A, status: 'blocked', reason: 'duplicate_should_be_ignored' },
          ],
        },
      });
    }
    if (p.endsWith('/analysis')) {
      return route.fulfill({ json: { status: 'completed', cached: true, estimated_cny: null, analysis: { summary: '超时恢复的既有分析结果' } } });
    }
    return route.fulfill({ status: 404, json: { detail: 'unmocked' } });
  });
  return { getAnalyzeCalls: () => analyzeCalls, getCrmPayloads: () => crmPayloads };
}

test('B1/B2/B4/B5: out-of-order/dup/missing ID, object cost, real CRM & 409, invalid/revoked evidence', async ({ page }) => {
  const m = await setupMockApi(page, { analyzeMode: 'out_of_order' });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('http://127.0.0.1:3008/discovery?q=seat+frame');
  await expect(page.getByText('Keller Automotive Systems GmbH')).toBeVisible();
  expect(m.getAnalyzeCalls()).toBe(0);

  // Free match & purchase facts
  await page.getByRole('button', { name: '本页规则匹配（¥0）' }).click();
  await expect(page.getByText('Seat Frame Assemblies / High-Strength Stamping')).toBeVisible();

  // B5: Cancel confirmation triggers 0 AI calls
  await page.getByLabel('全选当前页').check();
  await page.click('#dock-ai');
  await page.getByRole('button', { name: '取消', exact: true }).click();
  expect(m.getAnalyzeCalls()).toBe(0);

  // B1 + B5: Submit 3 companies -> out-of-order [C, A, dup A], missing B!
  await page.click('#dock-ai');
  await page.getByRole('button', { name: '确认开始分析' }).click();
  expect(m.getAnalyzeCalls()).toBe(1);
  // Row A -> cached ¥0; Row B -> 结果缺失; Row C -> object cost ¥0.06（高峰）/ ¥0.03（非高峰）CNY
  await expect(page.getByText('应用缓存复用 ¥0')).toBeVisible();
  await expect(page.getByText('结果缺失')).toBeVisible();
  await expect(page.getByText('估算 ¥0.06（高峰）/ ¥0.03（非高峰）CNY')).toBeVisible();

  // B2: Real CRM promotion on confirmed company A
  await page.getByRole('button', { name: '证据 ▾' }).nth(0).click();
  await expect(page.getByText('Qualifying Tier-2 partners for automotive seat frame stamping.')).toBeVisible();
  await page.getByRole('button', { name: '加入 CRM' }).click();
  await page.getByRole('button', { name: '确认加入 CRM' }).click();
  expect(m.getCrmPayloads().length).toBe(1);
  await expect(page.getByText('已入 CRM').first()).toBeVisible();

  // B4 negative: Company B has invalid retain_until -> excerpt hidden!
  await page.getByRole('button', { name: '证据 ▾' }).nth(0).click();
  await expect(page.getByText('保留期限无效，停止展示原文')).toBeVisible();
  await expect(page.getByText('SHOULD_NOT_BE_VISIBLE_INVALID_DATE')).toHaveCount(0);

  // B4 negative + B2 409 duplicate: Company C has revoked evidence + CRM 409 already reviewed
  await page.getByRole('button', { name: '证据 ▾' }).nth(1).click();
  await expect(page.getByText('证据已撤销，停止展示原文')).toBeVisible();
  await expect(page.getByText('SHOULD_NOT_BE_VISIBLE_REVOKED')).toHaveCount(0);
  // Real backend allows CRM for confirmed company even if website-evidence is revoked (no artificial gate!)
  await page.getByRole('button', { name: '加入 CRM' }).click();
  await page.getByRole('button', { name: '确认加入 CRM' }).click();
  await expect(page.getByText('该企业此前已加入 CRM')).toBeVisible();
});

test('B5 negative: 504 timeout blocks resubmit and recovers via GET /analysis', async ({ page }) => {
  const m = await setupMockApi(page, { analyzeMode: 'timeout' });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('http://127.0.0.1:3008/discovery?q=seat+frame');
  await page.getByLabel('选择 Keller Automotive Systems GmbH').check();
  await page.click('#dock-ai');
  await page.getByRole('button', { name: '确认开始分析' }).click();
  expect(m.getAnalyzeCalls()).toBe(1);
  await expect(page.getByText('上次请求状态未知，已禁止重复提交')).toBeVisible();
  await page.getByRole('button', { name: '查询已有分析' }).click();
  expect(m.getAnalyzeCalls()).toBe(1); // Must NOT re-invoke analyze-list!
  await expect(page.getByText('应用缓存复用 ¥0')).toBeVisible();
});

test('B3: Overview has zero fabricated sparklines and distinguishes 401 vs 502 error vs real data', async ({ page }) => {
  // 401 unauthenticated
  await setupMockApi(page, { authStatus: 401 });
  await page.goto('http://127.0.0.1:3008/');
  await expect(page.getByText('请登录现有账户')).toBeVisible();
  await expect(page.locator('svg.spark')).toHaveCount(0);

  // 502 overview failure
  await page.unrouteAll();
  await setupMockApi(page, { overviewStatus: 502 });
  await page.goto('http://127.0.0.1:3008/');
  await expect(page.getByText('服务暂时不可用，请稍后重试')).toBeVisible();
  await expect(page.getByRole('button', { name: '重试' })).toBeVisible();
});

test('Visual matrix: 2 pages x 5 viewports x 2 themes (20 groups) zero overflow', async ({ page }) => {
  await setupMockApi(page);
  const viewports = [[1440, 900], [1280, 800], [768, 1024], [390, 844], [320, 800]] as const;
  for (const [w, h] of viewports) {
    await page.setViewportSize({ width: w, height: h });
    for (const [routePath, tag] of [['/', 'overview'], ['/discovery?q=seat+frame', 'discovery']] as const) {
      await page.goto(`http://127.0.0.1:3008${routePath}`);
      await page.waitForTimeout(180);
      for (const theme of ['light', 'dark'] as const) {
        await page.evaluate(t => document.documentElement.setAttribute('data-theme', t), theme);
        await page.waitForTimeout(80);
        const ov = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
        expect(ov, `Overflow at ${tag} ${w}x${h} ${theme}`).toBe(false);
        await page.screenshot({ path: path.join(SHOT_DIR, `p21-${tag}-${w}-${theme}.png`) });
      }
    }
  }
});
