import { expect, test } from "@playwright/test";
import { randomUUID } from "node:crypto";

test("manages simulated subscription, seats, quota and audit", async ({ page, request }) => {
  test.setTimeout(60_000);
  const email = process.env.E2E_SAAS_EMAIL;
  const password = process.env.E2E_SAAS_PASSWORD;
  test.skip(!email || !password, "Use an isolated organization dedicated to SaaS quota tests.");
  const headers = { "X-GlobalLead-Request": "1" };
  expect((await request.post("/api/v1/auth/login", { headers, data: { email, password } })).ok()).toBeTruthy();

  await page.goto("/login");
  await page.getByLabel("邮箱").fill(email!);
  await page.getByLabel("密码").fill(password!);
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await expect(page.getByRole("navigation", { name: "主导航" })).toBeVisible();
  await page.getByRole("link", { name: "系统设置" }).click();
  const settings = page.getByRole("region", { name: "组织与订阅" });
  await settings.getByLabel("目标套餐").selectOption({ label: "Free" });
  await settings.getByLabel("订阅操作原因").fill("QA free");
  await settings.getByRole("button", { name: "保存模拟订阅" }).click();
  await expect(settings.getByText(/Free · active/)).toBeVisible();
  const memberEmail = "saas-invite-" + Date.now() + "@example.com";
  await settings.getByLabel("受邀邮箱").fill(memberEmail);
  await settings.getByRole("button", { name: "创建邀请" }).click();
  const token = await settings.locator("code").textContent();
  await page.goto("/invite");
  await page.getByLabel("受邀邮箱").fill(memberEmail);
  await page.getByLabel("邀请令牌").fill(token!);
  await page.getByLabel("设置密码").fill("isolated-invite-password");
  await page.getByRole("button", { name: "接受邀请" }).click();
  await expect(page.getByText(/邀请已接受/)).toBeVisible();
  await page.goto("/settings");
  const usage = settings.getByRole("list", { name: "套餐用量" });
  await expect(usage.getByRole("listitem").filter({ hasText: "成员席位" })).toContainText("已用 2");

  async function search() {
    return request.post("/api/v1/search-jobs", { headers, data: { request_id: randomUUID(),
      product_keyword: "SaaS QA fixtures", target_countries: ["Germany"], target_customer_types: ["Distributor"] } });
  }
  expect((await search()).status()).toBe(202);
  expect((await search()).status()).toBe(202);
  expect((await search()).status()).toBe(429);
  await page.reload();
  await expect(usage.getByRole("listitem").filter({ hasText: "搜索任务" })).toContainText("已用 2");
  await settings.getByLabel("目标套餐").selectOption({ label: "Pro" });
  await settings.getByLabel("订阅操作原因").fill("QA upgrade");
  await settings.getByRole("button", { name: "保存模拟订阅" }).click();
  await expect(settings.getByText(/Pro · active/)).toBeVisible();
  expect((await search()).status()).toBe(202);
  await expect(settings.getByText(/mock_subscription_changed/).first()).toBeVisible();
});
