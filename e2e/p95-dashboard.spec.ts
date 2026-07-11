import { expect, test } from '@playwright/test';

// Drives the P9.5 insights dashboard against the running dev stack. The dev
// workspace is pre-seeded (runs / usage_ledger / quality_rollups) so the tiles,
// charts, most-active table and a drift alert all render with real data.
const DEV = { email: 'dev@tamtree.local', password: 'tamtree dev sandbox' };
const SHOTS = process.env.SHOT_DIR ?? '/tmp/p95-shots';

async function signIn(page: import('@playwright/test').Page) {
  await page.goto('/login');
  await page.getByLabel('Email').fill(DEV.email);
  await page.getByLabel('Password').fill(DEV.password);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await page.waitForURL('**/dashboard');
}

test('P9.5 dashboard renders spend/quality/activity', async ({ page }) => {
  await signIn(page);

  // Stat tiles.
  await expect(page.getByText('Runs', { exact: true })).toBeVisible();
  await expect(page.getByText('Failure rate')).toBeVisible();
  await expect(page.getByText('Spend', { exact: true })).toBeVisible();
  await expect(page.getByText('Answer quality')).toBeVisible();

  // Both inline-SVG charts.
  await expect(page.getByLabel('Runs per day, succeeded and failed')).toBeVisible();
  await expect(page.getByLabel('Spend per day in US dollars')).toBeVisible();

  // Most-active workflows table + a drift alert row.
  await expect(page.getByRole('link', { name: 'Support Assistant' })).toBeVisible();
  await expect(page.getByText(/Quality dropped to/)).toBeVisible();

  await page.screenshot({ path: `${SHOTS}/dashboard-light.png`, fullPage: true });

  // 90-day range still renders.
  await page.getByLabel('Time range').click();
  await page.getByRole('option', { name: 'Last 90 days' }).click();
  await expect(page.getByLabel('Runs per day, succeeded and failed')).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/dashboard-90d.png`, fullPage: true });
});

test('P9.5 dashboard in dark mode', async ({ browser }) => {
  const context = await browser.newContext({ colorScheme: 'dark' });
  const page = await context.newPage();
  await signIn(page);
  await expect(page.getByLabel('Runs per day, succeeded and failed')).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/dashboard-dark.png`, fullPage: true });
  await context.close();
});
