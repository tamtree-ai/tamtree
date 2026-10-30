/**
 * A1 — the run drawer is a row of the canvas column, not a sheet over it.
 *
 * Three things this has to show, and they are the three the plan asks for:
 *
 * 1. After a run, the drawer is **docked** at the foot of the canvas column —
 *    below the canvas, not overlapping it. That is checked geometrically, by
 *    comparing bounding boxes, because "is it an overlay" is a question about
 *    pixels and a class name can lie about it.
 * 2. `F` gives it the **whole editor**, side panel included.
 * 3. `Esc` restores it **with the selection intact** — which is the reason it
 *    is `Esc` and not a second `F`.
 */

import { expect, test } from '@playwright/test';

import { saveFlow } from './editor-save';
import { runDraft } from './run-draft';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';

test('the run drawer docks under the canvas, expands on F, and restores on Esc', async ({
  page,
}) => {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  const trigger = page.locator('.react-flow__node', { hasText: 'manual_trigger_1' });
  await expect(trigger).toBeVisible();

  /* B1 changed what an editor with no run looks like: the drawer used to be
     absent until you ran something; it is now this flow's run list from the
     moment the editor opens, which is where a run you did not start in this
     tab is waiting for you. What is absent is the *run* — `?run=` is empty,
     so nothing on screen claims to be showing an execution.

     Named exactly, because `name` matches as a substring: `'Run'` alone finds
     the list region too, and the difference between the two is the subject of
     this assertion. */
  const runsRegion = page.getByRole('region', { name: 'Runs', exact: true });
  await expect(runsRegion).toBeVisible();
  await expect(page.getByRole('region', { name: 'Run', exact: true })).toHaveCount(0);

  // It opens collapsed, though — a header bar, not the list itself. Both flow
  // types start on the canvas rather than on run history; showing the list
  // is a click away, not the first thing on screen.
  await expect(page.getByRole('button', { name: 'Show run drawer' })).toBeVisible();
  await expect(page.getByText('No runs yet.')).toHaveCount(0);

  await page.getByRole('button', { name: 'Show run drawer' }).click();
  await expect(page.getByText('No runs yet.')).toBeVisible();

  await saveFlow(page);
  await runDraft(page);
  await expect(page.getByRole('status').filter({ hasText: 'Run finished' }).first()).toBeVisible({ timeout: 60_000 });

  // -- 1. docked: a row under the canvas, not a sheet over it ----------------
  const drawer = page.getByRole('region', { name: 'Run', exact: true });
  await expect(drawer).toBeVisible();
  const canvas = page.locator('.react-flow').first();
  const canvasBox = await canvas.boundingBox();
  const dockedBox = await drawer.boundingBox();
  if (!canvasBox || !dockedBox) throw new Error('canvas or drawer not laid out');
  // The canvas ends where the drawer begins, give or take the border. An
  // overlay would start *inside* the canvas box instead.
  expect(dockedBox.y).toBeGreaterThanOrEqual(canvasBox.y + canvasBox.height - 2);
  expect(Math.round(dockedBox.height)).toBeGreaterThan(200);

  // The side panel is beside it, untouched.
  const sidePanel = page.locator('[data-testid="editor-side-panel"]');
  const hasSidePanel = (await sidePanel.count()) > 0;

  // -- 2. ⌘⇧F takes the whole editor ----------------------------------------
  await page.keyboard.press('ControlOrMeta+Shift+f');
  const expandedBox = await drawer.boundingBox();
  if (!expandedBox) throw new Error('drawer vanished on expand');
  expect(expandedBox.height).toBeGreaterThan(dockedBox.height * 1.5);
  // It covers the canvas rather than sitting under it…
  expect(expandedBox.y).toBeLessThanOrEqual(canvasBox.y + 2);
  // …and the side panel with it, which is why it is mounted on the editor grid
  // rather than in the canvas column.
  if (hasSidePanel) {
    const panelBox = await sidePanel.boundingBox();
    if (panelBox) expect(expandedBox.x + expandedBox.width).toBeGreaterThanOrEqual(panelBox.x);
  }
  await expect(page.getByRole('button', { name: 'Restore run drawer' })).toBeVisible();

  await page.keyboard.press('Escape');
  expect(Math.round((await drawer.boundingBox())!.height)).toBe(Math.round(dockedBox.height));

  // -- 3. Esc restores with the selection intact -----------------------------
  /* And the shortcut works *from a selected step*, which is D4's whole point.
     It used to be a bare `f`, which stood aside for text input — correctly, an
     `f` typed into a param field is an `f` — but selecting a step autofocuses
     the inspector's first textarea, so the keyboard route to expand was dead
     in exactly the state you most want it. A modifier survives the guard. */
  await trigger.click();
  await expect(trigger).toHaveClass(/selected/);
  await page.keyboard.press('ControlOrMeta+Shift+f');
  await expect(page.getByRole('button', { name: 'Restore run drawer' })).toBeVisible();
  await page.keyboard.press('Escape');
  // Polled, not read once: the drawer transitions its height like the inspector
  // does, so a bare read catches it mid-animation.
  await expect
    .poll(async () => Math.round((await drawer.boundingBox())!.height))
    .toBe(Math.round(dockedBox.height));
  // The whole reason it is `Esc` and not a second `F`: you come back to what
  // you were looking at.
  await expect(trigger).toHaveClass(/selected/);

  // -- and the collapse control leaves a header bar --------------------------
  // Named "Collapse run drawer", not "Run": the toolbar's primary action is
  // already called Run, and two buttons with one accessible name — one that
  // starts a workflow, one that folds a panel — is a trap for anyone picking
  // from a list of them.
  await page.getByRole('button', { name: 'Collapse run drawer' }).click();
  await expect.poll(async () => Math.round((await drawer.boundingBox())!.height)).toBeLessThan(60);
  // …and the canvas takes the room back, which is the point of a row.
  await expect
    .poll(async () => Math.round((await canvas.boundingBox())!.height))
    .toBeGreaterThan(Math.round(canvasBox.height));
});
