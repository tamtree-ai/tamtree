/**
 * Canvas mode strip + frame: the canvas says which mode it is in — the plain
 * draft (nothing), a run as it ran (slate, read-only), the draft on a run's
 * data or a test case's (brand) — and switches between them in one click.
 * Drives a running dev stack. FLOW_ID / RUN_ID name a flow with a finished run
 * and at least one test case of its own.
 */
import { expect, test, type Page } from '@playwright/test';

const DEV = { email: 'dev@tamtree.local', password: 'tamtree dev sandbox' };
const FLOW = process.env.FLOW_ID ?? '01a166ad-402b-758a-a928-5d485697cfe4';
const RUN = process.env.RUN_ID ?? '01a166ad-4057-7713-b06b-2d89e499c43e';
const SHOT_DIR = process.env.SHOT_DIR ?? 'test-results/canvas-mode-strip';

async function signIn(page: Page) {
  await page.goto('/login');
  await page.fill('#email', DEV.email);
  await page.fill('#password', DEV.password);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

const strip = (page: Page) => page.getByTestId('canvas-mode-strip');
const frame = (page: Page) => page.getByTestId('canvas-mode-frame');
const shot = (page: Page, name: string) => page.screenshot({ path: `${SHOT_DIR}/${name}.png` });

test('the canvas names its mode and switches between them', async ({ page }) => {
  await signIn(page);

  await page.goto(`/flows/${FLOW}/edit`);
  await expect(page.locator('.react-flow')).toBeVisible();
  await expect(strip(page)).toHaveCount(0);
  await expect(frame(page)).toHaveCount(0);
  await shot(page, '1-draft');

  await page.goto(`/flows/${FLOW}/edit?run=${RUN}`);
  await expect(strip(page)).toHaveAttribute('data-mode', 'run-view');
  await expect(strip(page)).toContainText(/Viewing Run #\w+.* as it ran/);
  await expect(strip(page)).toContainText('Read-only');
  await expect(frame(page)).toBeVisible();
  await shot(page, '2-run-view');

  await strip(page).getByRole('button', { name: 'Draft with this data' }).click();
  await expect(page).toHaveURL(/mode=edit/);
  await expect(strip(page)).toHaveAttribute('data-mode', 'run-data');
  await shot(page, '3-run-data');

  await strip(page).getByRole('button', { name: 'As it ran' }).click();
  await expect(page).not.toHaveURL(/mode=edit/);
  await expect(strip(page)).toHaveAttribute('data-mode', 'run-view');

  await strip(page).getByRole('button', { name: 'Draft', exact: true }).click();
  await expect(strip(page)).toHaveCount(0);
  await expect(page).not.toHaveURL(/run=/);

  await page.getByRole('button', { name: /Test with/ }).click();
  await page.getByRole('menuitem').filter({ hasNotText: /New test case|Generate|Manage/ }).first().click();
  await expect(page).toHaveURL(/case=/);
  await expect(strip(page)).toHaveAttribute('data-mode', 'case');
  await expect(strip(page)).toContainText('Draft, tested with “');
  await shot(page, '5-case');

  await strip(page).getByRole('button', { name: 'Draft', exact: true }).click();
  await expect(strip(page)).toHaveCount(0);
  await expect(page).not.toHaveURL(/case=/);
  await shot(page, '6-draft-again');
});
