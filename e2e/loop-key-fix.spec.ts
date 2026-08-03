import { test, expect } from '@playwright/test';

const PARENT_ID = '019fc4a1-23b7-7f74-a7df-50dc86de6df4';
const H = { 'X-Tamtree-Client': 'studio', 'Content-Type': 'application/json' };
const BASE = 'http://localhost:5173';

test('loop pass keys survive the real object store end to end', async ({ page }) => {
  test.setTimeout(300_000);
  await page.goto(`${BASE}/login`);
  await page.fill('input[type="email"]', 'dev@tamtree.local');
  await page.fill('input[type="password"]', 'tamtree dev sandbox');
  await page.click('button[type="submit"]');
  await page.waitForTimeout(1500);

  const runRes = await page.request.post(`${BASE}/api/flows/${PARENT_ID}/test-run`, {
    headers: H,
    data: {},
  });
  expect(runRes.status()).toBeLessThan(300);
  const run = await runRes.json();
  const runId = run.id;
  console.log('RUN_ID', runId);

  let last = run;
  for (let i = 0; i < 100 && !['succeeded', 'failed', 'cancelled'].includes(last.status); i++) {
    await page.waitForTimeout(2000);
    last = await (await page.request.get(`${BASE}/api/runs/${runId}`, { headers: H })).json();
  }
  console.log('FINAL_RUN', JSON.stringify(last));

  const steps = await (
    await page.request.get(`${BASE}/api/runs/${runId}/steps`, { headers: H })
  ).json();
  const list = Array.isArray(steps) ? steps : (steps.items ?? steps.steps ?? []);
  console.log(
    'STEP_IDS',
    JSON.stringify(list.map((s: any) => [s.node_id, s.node_type, s.status])),
  );

  const out = await page.request.get(`${BASE}/api/runs/${runId}/nodes/code_1/output`, {
    headers: H,
  });
  console.log('CODE_1_OUTPUT_STATUS', out.status());
  console.log('CODE_1_OUTPUT', await out.text());
});
