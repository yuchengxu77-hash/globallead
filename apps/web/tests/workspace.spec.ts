import { test, expect } from "@playwright/test";

test("login, eight pages, and persisted company CRUD", async ({ page, request }) => {
  const email = process.env.E2E_EMAIL;
  const password = process.env.E2E_PASSWORD;
  test.skip(!email || !password, "Provide E2E_EMAIL and E2E_PASSWORD for an isolated test organization.");

  expect((await request.get("/api/v1/health")).ok()).toBeTruthy();
  expect((await request.get("/api/v1/companies")).status()).toBe(401);
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "登录工作台" })).toBeVisible();
  await page.getByLabel("邮箱").fill(email!);
  await page.getByLabel("密码").fill(password!);
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await expect(page.getByRole("heading", { name: "工作台", exact: true })).toBeVisible();

  const nav = page.getByRole("navigation", { name: "主导航" });
  for (const name of ["工作台", "AI 客户搜索", "联系人管理", "AI 开发信", "任务中心", "数据分析", "系统设置", "企业客户库"]) {
    await nav.getByRole("link", { name, exact: true }).click();
    await expect(page.getByRole("heading", { name, exact: true })).toBeVisible();
    if (name === "AI 客户搜索") {
      await page.getByLabel("产品关键词").fill("工业阀门");
      await page.getByLabel("目标国家或地区").fill("德国");
      await page.getByLabel("客户类型").selectOption("进口商");
      await page.getByRole("button", { name: "校验输入" }).click();
      await expect(page.getByRole("status")).toContainText("未提交任务");
      if (process.env.E2E_SEARCH_TASKS === "1") {
        await page.getByLabel("产品关键词").fill("Automotive Parts");
        await page.getByRole("button", { name: "运行模拟搜索" }).click();
        await expect(page.getByText("已完成 · 100%")).toBeVisible({ timeout: 20_000 });
        await expect(page.getByText("已完成 · 2 条模拟结果")).toHaveCount(4);
        const candidates = page.getByRole("region", { name: "候选网站" });
        await expect(candidates.getByText("Fixture / 模拟数据 · 疑似企业官网")).toBeVisible();
        await expect(candidates.getByText("待审核", { exact: false })).toHaveCount(2);
        await candidates.getByRole("article").filter({ hasText: "疑似企业官网" })
          .getByRole("button", { name: "确认候选" }).click();
        await expect(candidates.getByText(/100 · 确认候选/)).toBeVisible();
        await page.reload();
        await expect(candidates.getByText(/100 · 确认候选/)).toBeVisible();
        const official = candidates.getByRole("article").filter({ hasText: "疑似企业官网" });
        await official.getByRole("button", { name: "网页资料与证据" }).click();
        const evidence = official.getByRole("region", { name: "网页资料与证据" });
        await expect(evidence.getByText("Brake components", { exact: true })).toBeVisible();
        await expect(evidence.getByText("https://globallead-fixture.invalid/products", { exact: true })).toBeVisible();
        await official.getByRole("button", { name: "模拟分析报告" }).click();
        const report = official.getByRole("region", { name: "模拟分析报告" });
        await expect(report.getByText(/匹配评分/)).toBeVisible();
        await expect(report.getByText(/暂无采购证据/)).toBeVisible();
        await report.getByText("查看证据来源").click();
        await expect(report.getByText("Brake components", { exact: true })).toBeVisible();
        await report.getByRole("button", { name: "提交分析反馈" }).click();
        await expect(report.getByText(/已记录反馈/)).toBeVisible();
        await official.getByRole("button", { name: "审核历史" }).click();
        await expect(official.getByRole("list", { name: "网站审核历史" })).toContainText("确认候选");
        await official.getByRole("button", { name: "模拟入库预览" }).click();
        const preview = official.getByRole("region", { name: "入库预览" });
        await expect(preview.getByText("模拟候选禁止写入正式企业库")).toBeVisible();
        await expect(preview.getByRole("button", { name: "确认写入企业库" })).toHaveCount(0);
        await candidates.getByLabel("网站类型").selectOption("official_candidate");
        await candidates.getByRole("button", { name: "筛选候选" }).click();
        await expect(candidates.getByRole("article")).toHaveCount(1);
        await candidates.getByLabel("候选审核状态").selectOption("rejected");
        await candidates.getByRole("button", { name: "筛选候选" }).click();
        await expect(candidates.getByText("暂无候选网站。")).toBeVisible();
      }
    }
    if (name === "联系人管理") {
      await expect(page.getByRole("button", { name: "新增联系人" })).toBeVisible();
    }
    if (name === "AI 开发信") {
      await expect(page.getByText("当前为草稿管理模式，尚未连接真实邮件发送服务。")).toBeVisible();
    }
  }

  const name = "验收测试企业 " + Date.now();
  await page.getByRole("button", { name: "新增企业" }).click();
  await page.getByLabel("企业名称").fill(name);
  await page.getByLabel("企业域名").fill("https://WWW." + Date.now() + ".example.invalid/products");
  await page.getByRole("button", { name: "保存企业" }).click();
  await expect(page.getByRole("heading", { name: "企业详情" })).toBeVisible();
  await page.reload();
  await page.getByRole("textbox", { name: "企业关键词" }).fill(name);
  await page.getByRole("button", { name: "筛选" }).click();
  await page.getByRole("button", { name: "查看 " + name }).click();
  await page.getByRole("button", { name: "编辑", exact: true }).click();
  await page.getByLabel("企业名称").fill(name + " 更新");
  await page.getByRole("button", { name: "保存企业" }).click();
  await expect(page.getByRole("region", { name: "企业详情" })).toContainText(name + " 更新");
  await page.getByRole("button", { name: "删除", exact: true }).click();
  await page.getByRole("button", { name: "确认删除" }).click();
  await expect(page.getByText("未找到匹配的企业。")).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(nav).toBeHidden();
  await page.getByRole("button", { name: "切换导航" }).click();
  await nav.getByRole("link", { name: "工作台", exact: true }).click();
  await expect(page.getByRole("heading", { name: "工作台", exact: true })).toBeVisible();
  await expect(nav).toBeHidden();
  await page.getByRole("button", { name: "退出登录" }).click();
  await expect(page.getByRole("heading", { name: "登录工作台" })).toBeVisible();
});
