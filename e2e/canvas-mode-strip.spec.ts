/**
 * Canvas mode strip + frame: the canvas says which mode it is in — the plain
 * draft (nothing), a run as it ran (petrol, read-only), the draft on a run’s
 * data (tangerine) or a test case’s (amber) — and switches between them in one click.
 * Drives a running dev stack. FLOW_ID / RUN_ID name a flow with a finished run
 * and at least one test case of its own.
 */
import { expect, test, type Page } from '@playwright/test';
import { runDraftButton } from './run-draft';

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
  await expect(strip(page)).toContainText('Read-only');
  await expect(strip(page)).toContainText(/Run #\w+, as it ran/);
  await expect(frame(page)).toBeVisible();
  // canvas-mode-salience: the ground says it too, and the edit cluster's place
  // goes to the read-only pill.
  await expect(page.locator('[data-canvas-mode="run-view"]')).toBeVisible();
  await expect(page.getByTestId('read-only-pill')).toBeVisible();
  // The bar keeps only what acts on the run; the draft's controls wait for Exit.
  await expect(runDraftButton(page)).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Publish' })).toHaveCount(0);
  await shot(page, '2-run-view');

  await strip(page).getByRole('button', { name: 'Edit with this data' }).click();
  await expect(page).toHaveURL(/mode=edit/);
  await expect(strip(page)).toHaveAttribute('data-mode', 'run-data');
  await shot(page, '3-run-data');

  await strip(page).getByRole('button', { name: 'As it ran' }).click();
  await expect(page).not.toHaveURL(/mode=edit/);
  await expect(strip(page)).toHaveAttribute('data-mode', 'run-view');

  await strip(page).getByRole('button', { name: 'Exit to the draft' }).click();
  await expect(strip(page)).toHaveCount(0);
  await expect(page).not.toHaveURL(/run=/);

  await page.getByRole('button', { name: /Test with/ }).click();
  await page.getByRole('menuitem').filter({ hasNotText: /New test case|Generate|Manage/ }).first().click();
  await expect(page).toHaveURL(/case=/);
  await expect(strip(page)).toHaveAttribute('data-mode', 'case');
  await expect(strip(page)).toContainText('Testing with “');
  await shot(page, '5-case');

  await strip(page).getByRole('button', { name: 'Exit to the draft' }).click();
  await expect(strip(page)).toHaveCount(0);
  await expect(page).not.toHaveURL(/case=/);
  await shot(page, '6-draft-again');
});

test('a past run’s step panel is read-only but readable', async ({ page }) => {
  await signIn(page);
  await page.goto(`/flows/${FLOW}/edit?run=${RUN}`);
  await expect(strip(page)).toHaveAttribute('data-mode', 'run-view');
  await page.locator('.react-flow__node', { hasText: 'seed' }).dblclick();

  const band = page.getByTestId('read-only-band');
  await expect(band).toContainText('Read-only view');
  // Not `inert`: the body stays in reach, so groups open and views switch.
  await expect(page.locator('[inert] [data-read-only]')).toHaveCount(0);
  await expect(page.locator('[data-read-only]')).toBeVisible();

  const errors = page.getByText('Error handling & retries');
  await errors.click();
  await expect(errors.locator('xpath=ancestor::details[1]')).toHaveAttribute('open', '');

  // The card's own Fields | JSON switch — a view, so it still works.
  const view = page.getByRole('group', { name: 'Fields view' });
  await view.getByRole('button', { name: 'JSON' }).click();
  await expect(view.getByRole('button', { name: 'JSON' })).toHaveAttribute('aria-pressed', 'true');
  await view.getByRole('button', { name: 'Fields' }).click();

  // ...but nothing changes: Add field is refused, so the count holds.
  const count = page.getByText(/^\d+ fields?$/).first();
  const before = await count.textContent();
  await page.getByRole('button', { name: /Add field/ }).first().click();
  await expect(count).toHaveText(before ?? '');
  await shot(page, '7-run-step-panel');
});
