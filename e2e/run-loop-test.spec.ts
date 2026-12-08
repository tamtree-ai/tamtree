import { test } from '@playwright/test';

const PARENT_ID = '019fc4a1-23b7-7f74-a7df-50dc86de6df4';
const H = { 'X-Tamtree-Client': 'studio', 'Content-Type': 'application/json' };

test('test-run the fixed loop flow', async ({ page }) => {
  await page.goto('http://localhost:5173/login');
  await page.fill('input[type="email"]', 'dev@tamtree.local');
  await page.fill('input[type="password"]', 'tamtree dev sandbox');
  await page.click('button[type="submit"]');
  await page.waitForTimeout(1000);
  const base = 'http://localhost:5173';

  const runRes = await page.request.post(`${base}/api/flows/${PARENT_ID}/test-run`, { headers: H, data: {} });
  console.log('RUN_STATUS', runRes.status());
  const run = await runRes.json();
  console.log('RUN', JSON.stringify(run));
  const runId = run.id;

  let status = run.status;
  let lastRun = run;
  for (let i = 0; i < 40 && !['succeeded', 'failed', 'cancelled'].includes(status); i++) {
    await page.waitForTimeout(1500);
    const r = await page.request.get(`${base}/api/runs/${runId}`, { headers: H });
    lastRun = await r.json();
    status = lastRun.status;
  }
  console.log('FINAL_RUN', JSON.stringify(lastRun));

  const stepsRes = await page.request.get(`${base}/api/runs/${runId}/steps`, { headers: H });
  console.log('STEPS', await stepsRes.text());
});
