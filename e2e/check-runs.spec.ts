import { test } from '@playwright/test';
const H = { 'X-Tamtree-Client': 'studio' };
test('list runs', async ({ page }) => {
  await page.goto('http://localhost:5173/login');
  await page.fill('input[type="email"]', 'dev@tamtree.local');
  await page.fill('input[type="password"]', 'tamtree dev sandbox');
  await page.click('button[type="submit"]');
  await page.waitForTimeout(1000);
  const res = await page.request.get('http://localhost:5173/api/runs?flow_id=019fc4a1-23b7-7f74-a7df-50dc86de6df4', { headers: H });
  console.log(await res.text());
});
