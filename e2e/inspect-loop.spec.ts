import { test } from '@playwright/test';

test('inspect loop flow', async ({ page, request }) => {
  await page.goto('http://localhost:5173/login');
  await page.fill('input[type="email"]', 'dev@tamtree.local');
  await page.fill('input[type="password"]', 'tamtree dev sandbox');
  await page.click('button[type="submit"]');
  await page.waitForURL(/\/(flows|dashboard|home)?$/, { timeout: 15000 }).catch(() => {});

  let flowJson: any = null;
  page.on('response', async (res) => {
    if (res.url().includes('/api/flows/019fc4a1-23b7-7f74-a7df-50dc86de6df4') && res.request().method() === 'GET') {
      try { flowJson = await res.json(); } catch {}
    }
  });

  await page.goto('http://localhost:5173/flows/019fc4a1-23b7-7f74-a7df-50dc86de6df4/edit');
  await page.waitForTimeout(4000);

  console.log('FLOW_JSON_START');
  console.log(JSON.stringify(flowJson, null, 2));
  console.log('FLOW_JSON_END');

  await page.screenshot({ path: '/tmp/loop-flow.png', fullPage: true });
});
