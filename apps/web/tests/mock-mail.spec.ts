import { expect, test } from "@playwright/test";
import { randomUUID } from "node:crypto";

test("queues a mock approved draft and reflects a mock reply in CRM", async ({ page, request }) => {
  test.setTimeout(75_000);
  const email = process.env.E2E_EMAIL;
  const password = process.env.E2E_PASSWORD;
  test.skip(!email || !password || process.env.E2E_MOCK_EMAIL !== "1", "Requires isolated mock events environment.");
  const headers = { "X-GlobalLead-Request": "1" };
  const api = async (path: string, data: object) => {
    const response = await request.post("/api/v1" + path, { headers, data });
    expect(response.ok(), await response.text()).toBeTruthy();
    return response.json();
  };
  await api("/auth/login", { email, password });
  const company = await api("/companies", { name: "QA Mail " + Date.now() });
  try {
    const contact = await api("/contacts", { company_id: company.id, full_name: "QA Mail Operator",
      business_email: "qa-recipient@example.com", source_type: "authorized_business",
      source_reference: "QA", collection_purpose: "QA", lawful_basis_reference: "QA" });
    const recipient = "/contacts/" + contact.id;
    await api(recipient + "/preference", { version: 1, channel: "email", status: "allowed", basis: "QA", reason: "QA" });
    await api(recipient + "/verification", { version: 2, status: "verified", reference: "QA" });
    const template = await api("/email-templates", { name: "QA Mail", category: "custom",
      subject_template: "Mock parts {{company_name}}", body_template: "Hello {{contact_name}}." });
    const generate = () => api("/outreach-drafts/generate", { company_id: company.id, contact_id: contact.id,
      template_id: template.id, product_name: "Parts", sender_name: "QA", sender_company: "QA" });
    const draft = await generate();
    await api("/outreach-drafts/" + draft.id + "/submit-review", { version: 1 });
    await api("/outreach-drafts/" + draft.id + "/approve", { version: 2 });
    const account = await api("/email-accounts/mock", { address: "qa-" + Date.now() + "@mock.invalid", display_name: "QA Mail Account" });

    await page.goto("/login");
    await page.getByLabel("邮箱").fill(email!);
    await page.getByLabel("密码").fill(password!);
    await page.getByRole("button", { name: "登录", exact: true }).click();
    await expect(page.getByRole("navigation", { name: "主导航" })).toBeVisible();
    await page.goto("/emails?company=" + company.id);
    const mail = page.getByRole("region", { name: "模拟邮件工作台" });
    await expect(mail).toContainText("真实邮箱连接、同步和发送均已关闭");
    await mail.getByLabel("发送草稿").selectOption(draft.id);
    await mail.getByLabel("发件测试账户").selectOption(account.id);
    await mail.getByRole("button", { name: "检查模拟发送资格" }).click();
    await expect(mail.getByText("模拟发送资格检查通过")).toBeVisible();
    await mail.getByRole("button", { name: "创建模拟发送计划" }).click();
    await expect(mail.getByText("已创建模拟发送计划")).toBeVisible();
    await expect(mail.getByText(/模拟供应商已接受/)).toBeVisible({ timeout: 20_000 });
    await page.reload();
    await mail.getByRole("button", { name: "查看模拟事件" }).click();
    const details = mail.getByRole("region", { name: "邮件事件详情" });
    await details.getByRole("button", { name: "模拟回复" }).click();
    await expect(details.getByText("Mock · 模拟回复", { exact: true })).toBeVisible();
    await details.getByRole("link", { name: "查看自动跟进任务" }).click();
    await expect(page.getByRole("region", { name: "任务详情" }).getByText("已取消", { exact: false })).toBeVisible();

    const second = await generate();
    await api("/outreach-drafts/" + second.id + "/submit-review", { version: 1 });
    await api("/outreach-drafts/" + second.id + "/approve", { version: 2 });
    const pending = await api("/email-send-jobs", { account_id: account.id, draft_id: second.id, draft_version: 3,
      operation_id: randomUUID(), scheduled_at: new Date(Date.now() + 2 * 86400_000).toISOString() });
    await api(recipient + "/preference", { version: 3, channel: "email", status: "opted_out", basis: "QA", reason: "QA" });
    const stopped = await request.get("/api/v1/email-send-jobs/" + pending.id);
    expect(await stopped.json()).toMatchObject({ status: "cancelled" });
    await page.goto("/companies?company=" + company.id);
    await expect(page.getByRole("region", { name: "客户开发时间线" }).getByText(/Mock 邮件事件/).first()).toBeVisible();
  } finally {
    await request.delete("/api/v1/companies/" + company.id, { headers });
  }
});
