/**
 * P2.8 journey — the P2 exit criterion: build → run → inspect a flow
 * entirely in the browser (WS9 creation journey over the WS5 editor MVP).
 *
 * Register → new workflow (starter Manual Trigger) → add Set Fields from
 * the palette → drag-connect the ports → commit a JSON param → Test run
 * (SSE chip goes green) → View details → per-step timeline + output on
 * /runs/:id → the executions list shows the run.
 *
 * Registration doubles as the fixture until `tamtree seed --dev` (P2.9)
 * provides one seeded path for dev and CI alike.
 */

import { expect, test } from '@playwright/test';

test('builds, runs, and inspects a flow in the browser', async ({ page }) => {
  // -- a fresh user, straight through onboarding ------------------------------
  await page.goto('/register');
  await page.fill('#name', 'Journey Runner');
  await page.fill('#email', `journey-${Date.now()}@example.com`);
  await page.fill('#password', 'correct horse ok');
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  // -- build: New workflow opens the canvas with the starter trigger ----------
  await page.goto('/flows');
  await page.getByRole('button', { name: /New workflow|Create your first workflow/ }).click();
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
  await page.getByRole('button', { name: 'Save' }).click();
  await page.getByRole('button', { name: /Test run/ }).click();
  await expect(page.getByText('Run succeeded')).toBeVisible({ timeout: 60_000 });

  // -- inspect: the run detail tells the story step by step -------------------
  await page.getByRole('link', { name: 'View details' }).click();
  await page.waitForURL('**/runs/*');
  await expect(page.getByText('What happened, step by step')).toBeVisible();
  await expect(page.getByText('1 · Manual Trigger', { exact: true })).toBeVisible();
  await expect(page.getByText('2 · Set Fields', { exact: true })).toBeVisible();
  // the failing-free run auto-selects the last step and shows its items
  await expect(page.getByText('"greeting": "hello from the journey"')).toBeVisible();
  await expect(page.getByText('all steps finished')).toBeVisible();

  // -- and the executions list carries the run --------------------------------
  await page.goto('/runs');
  await expect(page.getByText('Succeeded').first()).toBeVisible();
  await expect(page.getByText('Manual test').first()).toBeVisible();
  await expect(page.getByText('Untitled workflow').first()).toBeVisible();
});
