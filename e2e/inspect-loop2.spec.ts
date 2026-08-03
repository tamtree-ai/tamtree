import { test } from '@playwright/test';

test('inspect loop node config', async ({ page }) => {
  await page.goto('http://localhost:5173/login');
  await page.fill('input[type="email"]', 'dev@tamtree.local');
  await page.fill('input[type="password"]', 'tamtree dev sandbox');
  await page.click('button[type="submit"]');
  await page.waitForTimeout(1500);

  let flowJson: any = null;
  page.on('response', async (res) => {
    const url = res.url();
    if (/\/api\/flows\/019fc4a1-23b7-7f74-a7df-50dc86de6df4($|\?)/.test(url) && res.request().method() === 'GET') {
      try { flowJson = await res.json(); } catch {}
    }
  });

  await page.goto('http://localhost:5173/flows/019fc4a1-23b7-7f74-a7df-50dc86de6df4/edit');
  await page.waitForTimeout(3000);

  console.log('FLOW_JSON_START');
  console.log(JSON.stringify(flowJson, null, 2));
  console.log('FLOW_JSON_END');

  // click the Loop node to open its config panel
  await page.getByText('Loop', { exact: true }).click();
  await page.waitForTimeout(1000);
  await page.screenshot({ path: '/tmp/loop-node-config.png', fullPage: true });

  // click Manual Trigger to see its pinned data
  await page.getByText('Manual Trigger', { exact: true }).click();
  await page.waitForTimeout(1000);
  await page.screenshot({ path: '/tmp/manual-trigger-config.png', fullPage: true });
});
