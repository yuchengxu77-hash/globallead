import { randomUUID } from "node:crypto";
import { expect, test } from "@playwright/test";

test("authenticated search job completes through the Next.js proxy", async ({ request }) => {
  const email = process.env.E2E_EMAIL;
  const password = process.env.E2E_PASSWORD;
  test.skip(
    process.env.E2E_SEARCH_TASKS !== "1" || !email || !password,
    "Enable E2E_SEARCH_TASKS with a test account, dispatcher and worker.",
  );

  const headers = { "X-GlobalLead-Request": "1" };
  const login = await request.post("/api/v1/auth/login", { headers, data: { email, password } });
  expect(login.ok()).toBeTruthy();
  const data = {
    request_id: randomUUID(),
    product_keyword: "Automotive Parts",
    target_countries: ["Germany"],
    target_customer_types: ["Distributor"],
  };
  const response = await request.post("/api/v1/search-jobs", { headers, data });
  expect(response.status()).toBe(202);
  const job = await response.json();
  expect(job.execution_mode).toBe("fixture");

  const replay = await request.post("/api/v1/search-jobs", { headers, data });
  expect(replay.status()).toBe(202);
  expect((await replay.json()).id).toBe(job.id);

  await expect.poll(async () => {
    const detail = await request.get(`/api/v1/search-jobs/${job.id}`);
    expect(detail.ok()).toBeTruthy();
    return detail.json();
  }, { timeout: 20_000 }).toMatchObject({
    status: "completed", progress: 100, fixture_call_count: 4, external_call_count: 0,
    actual_cost: "0.0000",
  });
  const queries = await request.get(`/api/v1/search-jobs/${job.id}/queries`);
  expect(queries.ok()).toBeTruthy();
  expect((await queries.json()).map((row: { status: string }) => row.status)).toEqual(Array(4).fill("completed"));
  const path = `/api/v1/search-jobs/${job.id}`;
  const results = await request.get(path + "/workbench?sort=score&page_size=1&has_evidence=true");
  expect(results.ok()).toBeTruthy();
  const workbench = await results.json();
  expect(workbench.summary).toMatchObject({ query_count: 4, candidate_count: 2, valid_analysis: 1 });
  const candidate = workbench.items[0];
  const candidatePath = `${path}/candidates/${candidate.id}`;
  const preview = await request.get(candidatePath + "/import-preview");
  expect(preview.ok()).toBeTruthy();
  const dataPreview = await preview.json();
  expect(dataPreview).toMatchObject({ fixture: true, eligible: false });
  const denied = await request.post(candidatePath + "/import", {
    headers, data: { operation_id: randomUUID(), confirmation: true, preview_hash: dataPreview.preview_hash },
  });
  expect(denied.status()).toBe(409);
  expect((await denied.json()).detail.reasons).toContain("fixture_only");
});
