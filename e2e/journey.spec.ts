/**
 * P2.8 journey — the P2 exit criterion: build → run → inspect a flow
 * entirely in the browser (WS9 creation journey over the WS5 editor MVP).
 *
 * Sign in as the seeded dev user → new workflow (starter Manual Trigger) →
 * add Set Fields from the palette → drag-connect the ports → commit a JSON
 * param → Test run (SSE chip goes green) → View details → per-step
 * timeline + output on /runs/:id → the executions list shows the run.
 *
 * The fixture is `tamtree seed --dev` (P2.9), run by `make bootstrap` — so
 * dev, CI, and this suite share one seed path (credentials overridable via
 * TAMTREE_E2E_EMAIL / TAMTREE_E2E_PASSWORD).
 */

import { expect, test } from '@playwright/test';

import { saveFlow } from './editor-save';
import { runDraft } from './run-draft';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';

test('builds, runs, and inspects a flow in the browser', async ({ page }) => {
  // -- the seeded dev user signs in --------------------------------------------
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  // -- build: the seeded gallery is there; New workflow opens the canvas ------
  await page.goto('/flows');
  await expect(page.getByText('Set fields with expressions')).toBeVisible();
  await page.getByRole('button', { name: 'New workflow' }).click();
  // WS9 type-picker dialog: pipeline is the default kind
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  const triggerNode = page.locator('.react-flow__node', { hasText: 'Manual Trigger' });
  await expect(triggerNode).toBeVisible();

  // add Set Fields via palette search + click-to-add
  await page.getByLabel('Search steps').fill('set fields');
  await page.getByRole('button', { name: 'Set Fields' }).click();
  const setNode = page.locator('.react-flow__node', { hasText: 'Set Fields' });
  await expect(setNode).toBeVisible();

  // drag-connect trigger out-main → set in-main (typed ports, §17.2)
  const source = triggerNode.locator('.react-flow__handle.source').first();
  const target = setNode.locator('.react-flow__handle.target').first();
  const from = await source.boundingBox();
  const to = await target.boundingBox();
  if (!from || !to) throw new Error('port handles not visible');
  await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
  await page.mouse.down();
  await page.mouse.move(to.x + to.width / 2, to.y + to.height / 2, { steps: 12 });
  await page.mouse.up();
  await expect(page.locator('.react-flow__edge')).toHaveCount(1);

  // configure: select the node; the JSON param commits on blur (§17.10)
  await setNode.click();
  const fields = page.locator('textarea').first();
  await expect(fields).toBeVisible();
  await fields.fill('{"greeting": "hello from the journey"}');
  await fields.blur();

  // -- run: save the draft, test-run it, watch the SSE-driven chip ------------
  await saveFlow(page);
  await runDraft(page);
  await expect(page.getByRole('status').filter({ hasText: 'Run finished' }).first()).toBeVisible({ timeout: 60_000 });

  // -- inspect: the run detail tells the story step by step -------------------
  await page.getByRole('button', { name: 'Run details' }).click();
  await page.getByRole('menuitem', { name: 'Open run page' }).click();
  await page.waitForURL('**/runs/*');
  await expect(page.getByText('Step by step')).toBeVisible();
  await expect(page.getByText('1 · Manual Trigger', { exact: true })).toBeVisible();
  await expect(page.getByText('2 · Set Fields', { exact: true })).toBeVisible();
  // the failing-free run auto-selects the last step and shows its items
  await expect(page.getByText('"greeting": "hello from the journey"')).toBeVisible();
  await expect(page.getByText('all steps finished')).toBeVisible();

  // -- and the executions list carries the run --------------------------------
  await page.goto('/runs');
  await expect(page.getByText('Done').first()).toBeVisible();
  await expect(page.getByText('Manual test').first()).toBeVisible();
  await expect(page.getByText('Untitled workflow').first()).toBeVisible();
});
