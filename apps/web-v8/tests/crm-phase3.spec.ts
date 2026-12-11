import { test, expect } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import { CO_ID, setupCrmMockApi } from './crm-mock-data';

const SHOT_DIR = path.resolve(__dirname, '../../../docs/v8/phase-3/screenshots');
fs.mkdirSync(SHOT_DIR, { recursive: true });

const VIEWPORTS = [
  { name: '1440x900', width: 1440, height: 900 },
  { name: '1280x800', width: 1280, height: 800 },
  { name: '768x1024', width: 768, height: 1024 },
  { name: '390x844', width: 390, height: 844 },
  { name: '320x800', width: 320, height: 800 },
];

test.describe('Phase 3 CRM UI & Visual Matrix (Mock API)', () => {
  test('Capture all 10 required CRM screenshots & verify module flows', async ({ page }) => {
    await setupCrmMockApi(page);
    await page.setViewportSize({ width: 1440, height: 900 });

    // 1. CRM Overview Desktop
    await page.goto('/crm');
    await expect(page.getByRole('heading', { name: 'CRM Customer Management' })).toBeVisible();
    await expect(page.getByText('Keller Automotive Systems GmbH')).toBeVisible();
    await page.screenshot({ path: path.join(SHOT_DIR, 'crm-overview-desktop.png'), fullPage: true });

    // 2. Dark Theme
    await page.evaluate(() => document.documentElement.setAttribute('data-theme', 'dark'));
    await page.screenshot({ path: path.join(SHOT_DIR, 'crm-dark-theme.png'), fullPage: true });
    await page.evaluate(() => document.documentElement.setAttribute('data-theme', 'light'));

    // 3. Contacts List & 4. Contact Detail
    await page.getByRole('button', { name: /联系人管理/ }).click();
    await expect(page.getByText('Lukas Weber').first()).toBeVisible();
    await page.screenshot({ path: path.join(SHOT_DIR, 'crm-contacts-list.png'), fullPage: true });
    await expect(page.getByText('管理员：联系偏好与退出管理')).toBeVisible();
    await page.screenshot({ path: path.join(SHOT_DIR, 'crm-contact-detail.png'), fullPage: true });

    // 5. Outreach Editor & 6. Outreach Review
    await page.getByRole('button', { name: /AI 开发信中心/ }).click();
    await expect(page.getByText('草稿编辑器与审核中心')).toBeVisible();
    await page.screenshot({ path: path.join(SHOT_DIR, 'crm-outreach-editor.png'), fullPage: true });
    await expect(page.getByRole('button', { name: /批准草稿/ })).toBeVisible();
    await page.screenshot({ path: path.join(SHOT_DIR, 'crm-outreach-review.png'), fullPage: true });

    // 7. Email Templates
    await page.getByRole('button', { name: /英文模板管理/ }).click();
    await expect(page.getByText('Tier-1 Seat Frame Intro (EN)')).toBeVisible();
    await page.screenshot({ path: path.join(SHOT_DIR, 'crm-templates.png'), fullPage: true });

    // 8. Follow-up Tasks
    await page.getByRole('button', { name: /销售跟进任务/ }).click();
    await expect(page.getByText('跟进 Keller Automotive 座椅骨架样品需求')).toBeVisible();
    await page.screenshot({ path: path.join(SHOT_DIR, 'crm-tasks.png'), fullPage: true });

    // 9. Company Activity Timeline
    await page.getByRole('button', { name: /活动时间线/ }).click();
    await expect(page.getByText('电话沟通确认 Q1 试产窗口')).toBeVisible();
    await page.screenshot({ path: path.join(SHOT_DIR, 'crm-timeline.png'), fullPage: true });

    // 10. CRM Overview Mobile
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto('/crm');
    await expect(page.getByText('Keller Automotive Systems GmbH')).toBeVisible();
    await page.screenshot({ path: path.join(SHOT_DIR, 'crm-overview-mobile.png'), fullPage: true });

    // Company Profile CRM Linkage (/companies/{uuid})
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto(`/companies/${CO_ID}`);
    await expect(page.getByText('CRM 客户联动数据')).toBeVisible();
    await expect(page.getByText('Lukas Weber').first()).toBeVisible();
    await expect(page.getByText('电话沟通确认 Q1 试产窗口')).toBeVisible();
  });

  test('10-combo responsive matrix (5 viewports x Light/Dark) has zero horizontal overflow', async ({ page }) => {
    await setupCrmMockApi(page);
    for (const vp of VIEWPORTS) {
      await page.setViewportSize({ width: vp.width, height: vp.height });
      for (const theme of ['light', 'dark'] as const) {
        await page.goto('/crm');
        await page.evaluate(t => document.documentElement.setAttribute('data-theme', t), theme);
        await expect(page.getByRole('heading', { name: 'CRM Customer Management' })).toBeVisible();
        const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
        expect(overflow, `Overflow at ${vp.name} (${theme})`).toBeLessThanOrEqual(2);
      }
    }
  });
});
