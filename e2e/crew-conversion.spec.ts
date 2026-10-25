/**
 * Crew-canvas Phase 3 (wave 2) — creation & conversion, live-browser.
 *
 * Covers what jsdom can't (U27): the New-workflow dialog's mini-canvas
 * thumbnails, and the trivial **type switch** — whose proof is that the canvas
 * actually re-mounts into the other kind (pipeline ⇄ crew), which only a real
 * React Flow mount shows. DoD-6: a wrong choice on an empty flow is fixed in
 * ≤2 clicks (Settings → Change type). No worker needed — creation + a draft PUT
 * are pure editor/server interactions.
 */

import { expect, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';

async function login(page: import('@playwright/test').Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

test('the New-workflow choice previews both kinds and notes they compose', async ({ page }) => {
  await login(page);
  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();

  const dialog = page.getByRole('dialog', { name: 'New workflow' });
  await expect(dialog).toBeVisible();
  // Each card carries a hand-drawn mini-canvas thumbnail (inline SVG).
  await expect(dialog.locator('svg')).toHaveCount(2);
  await expect(dialog.getByText('Step by step')).toBeVisible();
  await expect(dialog.getByText('AI crew')).toBeVisible();
  // The choice reads as non-final.
  await expect(dialog.getByText(/combine them later/)).toBeVisible();
});

test('a wrong empty choice is fixed in ≤2 clicks: switch a pipeline to a crew', async ({
  page,
}) => {
  await login(page);
  await page.goto('/flows');

  // Create the default pipeline and land on its canvas.
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  await expect(page.locator('.react-flow__node', { hasText: 'Manual Trigger' })).toBeVisible();
  // A pipeline offers Run, not a crew's Test chat.
  await expect(page.getByRole('button', { name: 'Run draft', exact: true })).toBeVisible();

  // Two clicks: Settings → Change to AI crew.
  await page.getByRole('button', { name: 'Settings' }).click();
  await page.getByRole('button', { name: /Change to AI crew/ }).click();

  // The canvas re-mounted as a crew: the Agent starter, the crew badge, the
  // crew palette (Members), and no pipeline Test run.
  await expect(page.locator('.react-flow__node', { hasText: 'Agent' })).toBeVisible();
  await expect(page.getByText('AI crew').first()).toBeVisible();
  await expect(page.getByRole('button', { name: 'Add member' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Run draft', exact: true })).toHaveCount(0);
  await expect(page.getByRole('button', { name: /Test chat/i })).toBeVisible();

  // Now trivial the other way: switch back to a pipeline.
  await page.getByRole('button', { name: 'Settings' }).click();
  await page.getByRole('button', { name: /Change to step-by-step/ }).click();
  await expect(page.locator('.react-flow__node', { hasText: 'Manual Trigger' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Run draft', exact: true })).toBeVisible();
});

test('a published pipeline composes into a crew, editor→editor, with a toast', async ({
  page,
}) => {
  await login(page);
  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  const sourceUrl = page.url();

  // Give the pipeline real work so it is compose_only (an empty pipeline is
  // trivial → the type-switch path, not composition).
  await page.getByLabel('Search steps').fill('set fields');
  await page.getByRole('button', { name: 'Set Fields' }).click();
  await expect(page.locator('.react-flow__node', { hasText: 'Set Fields' })).toBeVisible();

  // Publish (no gates → immediate) so composition is allowed.
  const publish = page.getByRole('button', { name: 'Publish' });
  await expect(publish).toBeEnabled();
  await publish.click();
  await page.getByRole('button', { name: 'Publish now' }).click(); // C1: the optional "What changed?"
  await expect(page.getByRole('button', { name: 'Publishing…' })).toHaveCount(0);

  // Settings → Use this pipeline from a crew → Create crew.
  await page.getByRole('button', { name: 'Settings' }).click();
  const create = page.getByRole('button', { name: 'Create crew' });
  await expect(create).toBeEnabled();
  await create.click();

  // Navigated editor→editor to a NEW crew flow (waitForURL on a glob the source
  // already matches would resolve instantly, so wait for the url to actually
  // change), and the toast fired — the mount-only-effect bug would have
  // swallowed it on this same-route navigation, so this pins the fix.
  await page.waitForURL((url) => url.href !== sourceUrl && /\/flows\/.*\/edit/.test(url.pathname));
  await expect(page.getByRole('status').filter({ hasText: /Created crew/ })).toBeVisible();
  await expect(page.getByText('AI crew').first()).toBeVisible();
});
