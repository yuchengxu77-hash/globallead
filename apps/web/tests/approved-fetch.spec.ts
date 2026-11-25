import { randomUUID } from "node:crypto";
import { expect, test } from "@playwright/test";

test("lists approved-test evidence and removes it on revocation", async ({ page }) => {
  test.setTimeout(60_000);
  const email = process.env.E2E_EMAIL;
  const password = process.env.E2E_PASSWORD;
  test.skip(process.env.E2E_APPROVED_FETCH !== "1" || !email || !password, "Requires isolated approved-test fetch.");
  const headers = { "X-GlobalLead-Request": "1" };
  const response = await page.request.post("/api/v1/auth/login", { headers, data: { email, password } });
  expect(response.ok()).toBeTruthy();

  const search = await page.request.post("/api/v1/search-jobs", {
    headers, data: { request_id: randomUUID(), product_keyword: "Automotive Parts",
      target_countries: ["Germany"], target_customer_types: ["Distributor"] },
  });
  expect(search.status()).toBe(202);
  const { id } = await search.json();
  const base = `/api/v1/search-jobs/${id}`;
  await expect.poll(async () => (await (await page.request.get(base)).json()).status,
                    { timeout: 25_000 }).toBe("completed");
  const candidates = await (await page.request.get(base + "/candidates")).json();
  const candidate = candidates.find((item: { website_type: string }) => item.website_type === "official_candidate");
  expect(candidate).toBeTruthy();
  const approval = await page.request.post("/api/v1/fetch-authorizations", {
    headers, data: { candidate_id: candidate.id, purpose: "Browser QA", basis: "Bundled QA fixture",
      fields: ["business_description_observed", "company_name_observed"],
      expires_at: new Date(Date.now() + 3600000).toISOString(),
      retain_until: new Date(Date.now() + 7200000).toISOString() },
  });
  expect(approval.status()).toBe(201);
  const { id: authorizationId } = await approval.json();
  const review = `/api/v1/fetch-authorizations/${authorizationId}/review`;
  expect((await page.request.post(review, { headers, data: { action: "approve", reason: "QA" } })).ok()).toBeTruthy();
  const fetch = await page.request.post("/api/v1/fetch-jobs", {
    headers, data: { authorization_id: authorizationId, operation_id: randomUUID() },
  });
  expect(fetch.status()).toBe(202);
  const fetchPath = `/api/v1/fetch-jobs/${(await fetch.json()).id}`;
  await expect.poll(async () => (await (await page.request.get(fetchPath)).json()).status,
                    { timeout: 15_000 }).toBe("completed");

  await page.goto(`/search?job=${id}`);
  const card = page.getByRole("article").filter({ has: page.getByRole("heading", {
    name: candidate.website_url, exact: true,
  }) });
  await card.getByRole("button", { name: "网页资料与证据" }).click();
  await expect(page.getByText("批准测试来源 · 模拟网页")).toBeVisible();
  expect((await page.request.post(review, { headers, data: { action: "revoke", reason: "QA finished" } })).ok()).toBeTruthy();
  const evidence = await (await page.request.get(`${base}/candidates/${candidate.id}/website-evidence`)).json();
  expect(evidence.pages.some((item: { source_type: string }) => item.source_type === "approved_test_html")).toBeFalsy();
});
