/**
 * run-detail-usefulness W2: a step row's second line says what the step
 * produced (`output_preview`), not the node type's catalog blurb. Needs a run
 * recorded after the worker picked up the change, so it starts a fresh one.
 */
import { expect, test } from '@playwright/test';

import { runDraft } from './run-draft';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const FLOW = process.env.W2_FLOW ?? '01a1d9e4-7587-7452-8986-447f85991bf9';
const SHOTS = process.env.SHOT_DIR ?? 'test-results';

test('a step row previews its output', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  await page.goto(`/flows/${FLOW}/edit`);
  await runDraft(page);
  await expect(page).toHaveURL(/run=/, { timeout: 30_000 });
  const runId = new URL(page.url()).searchParams.get('run');
  expect(runId).toBeTruthy();

  await page.goto(`/runs/${runId}`);
  const tree = page.getByRole('tree').first();
  const refund = tree.getByRole('treeitem', { name: /refund/i });
  await expect(refund).toBeVisible({ timeout: 60_000 });
  // `name: value · …`, not the Set node's "Sets or edits fields…" blurb.
  await expect(refund).toContainText(/\w+: /, { timeout: 60_000 });
  await expect(refund).not.toContainText('Sets or edits fields');
  await refund.scrollIntoViewIfNeeded();
  await page.mouse.wheel(0, 300);
  await page.screenshot({ path: `${SHOTS}/27-w2-step-preview.png` });
  console.log('run', runId, '|', await refund.innerText());
});
