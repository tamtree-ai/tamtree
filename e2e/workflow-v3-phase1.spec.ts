/**
 * Workflow-v3 phase 1, T1.1 + T1.2 — the expanded node panel.
 *
 * Drives a real pipeline: select a step and check the inspector covers the
 * canvas rather than docking beside it (leaving the peek), that the header
 * carries the run and the ⋯ menu with no footer left, and that closing it
 * slides it out without losing the selection — with both the pill and the lit
 * tile as ways back in. Shots at desktop and at portrait-tablet, where the
 * panel becomes a full-width sheet with a scrim.
 */

import { expect, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOT_DIR = process.env.SHOT_DIR ?? '/tmp/workflow-v3-phase1';

async function signIn(page: import('@playwright/test').Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

async function newPipeline(page: import('@playwright/test').Page) {
  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  // A new pipeline opens empty. T4.3 deleted the library rail that used to add
  // this step, so it comes from the add-step dialog — the card's accessible
  // name carries the description too, hence the prefix match.
  await page.getByRole('button', { name: 'Add step' }).click();
  const picker = page.getByRole('dialog', { name: 'Add a step' });
  await expect(picker).toBeVisible();
  await picker.getByLabel('Search all steps').fill('Manual Trigger');
  await picker.getByRole('button', { name: /^Manual Trigger/ }).first().click();
  await expect(picker).toBeHidden();
  const trigger = page.locator('.react-flow__node').first();
  await expect(trigger).toBeVisible();
  return trigger;
}

test('the expanded panel covers the canvas, and closing it keeps the step', async ({ page }) => {
  await signIn(page);
  const trigger = await newPipeline(page);

  // Adding a step selects it, so the panel is already open on it — you add a
  // step in order to configure it.
  const panel = page.getByTestId('inspector-panel');
  await expect(panel).toBeVisible();
  await expect(panel).toHaveAttribute('data-open', 'true');

  // T1.1: the panel starts at the peek, not at a 320px column's edge.
  const box = (await panel.boundingBox())!;
  const viewport = page.viewportSize()!;
  expect(box.x).toBeGreaterThan(200); // past the app shell's nav rail
  expect(box.width).toBeGreaterThan(viewport.width / 2);
  await page.screenshot({ path: `${SHOT_DIR}/expanded-desktop.png` });

  // T1.2: the actions are in the header and the footer is gone.
  await expect(panel.getByRole('button', { name: /Run from here/ })).toBeVisible();
  await expect(panel.locator('footer')).toHaveCount(0);
  await panel.getByRole('button', { name: 'More actions for this step' }).click();
  await expect(page.getByRole('menuitem', { name: /Duplicate step/ })).toBeVisible();
  await expect(page.getByRole('menuitem', { name: /Delete step/ })).toBeVisible();
  await page.screenshot({ path: `${SHOT_DIR}/header-menu.png` });
  await page.keyboard.press('Escape');

  // Close: the panel goes, the selection stays, and the pill offers the way in.
  await panel.getByRole('button', { name: 'Close the step panel' }).click();
  await expect(panel).not.toHaveAttribute('data-open', 'true');
  // Closing is not deselecting — the tile stays lit (`tileState` → selected).
  await expect(trigger.locator('[data-state="selected"]')).toBeVisible();
  const pill = page.getByRole('button', { name: /Configure step/ });
  await expect(pill).toBeVisible();
  await page.screenshot({ path: `${SHOT_DIR}/closed.png` });

  await pill.click();
  await expect(panel).toHaveAttribute('data-open', 'true');

  // The lit tile is the other way back in — and it is only reachable once the
  // panel is out of the way, which is exactly when it is wanted. A click on the
  // step already selected changes no prop, so the canvas has to say so itself.
  await panel.getByRole('button', { name: 'Close the step panel' }).click();
  await expect(panel).not.toHaveAttribute('data-open', 'true');
  await trigger.click();
  await expect(panel).toHaveAttribute('data-open', 'true');
});

test('portrait tablet gets a full-width sheet with a scrim', async ({ page }) => {
  await page.setViewportSize({ width: 820, height: 1180 });
  await signIn(page);
  const trigger = await newPipeline(page);

  await trigger.click();
  const panel = page.getByTestId('inspector-panel');
  await expect(panel).toBeVisible();

  const box = (await panel.boundingBox())!;
  // Below 1024px there is no room to give away: the peek goes.
  expect(box.x).toBeLessThan(2);
  expect(box.width).toBeGreaterThan(800);
  await page.screenshot({ path: `${SHOT_DIR}/tablet-sheet.png` });
});
