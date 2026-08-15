/**
 * Workflow-v3 phase 1, T1.1 + T1.2 — the docked node panel.
 *
 * Drives a real pipeline: select a step and check the inspector docks beside
 * the canvas as a column about two fifths of the screen wide — pushing the
 * editor over rather than covering it — that the header carries the run and the
 * ⋯ menu with no footer left, and that closing it collapses the column without
 * losing the selection, with both the pill and the lit tile as ways back in.
 * Shots at desktop and at portrait-tablet.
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

test('the step panel docks beside the canvas, and closing it keeps the step', async ({ page }) => {
  await signIn(page);
  const trigger = await newPipeline(page);

  // Adding a step selects it, so the panel is already open on it — you add a
  // step in order to configure it.
  const panel = page.getByTestId('inspector-panel');
  await expect(panel).toBeVisible();
  await expect(panel).toHaveAttribute('data-open', 'true');

  // A column at ~30vw, clamped to 408–608px, and comfortably the minority of
  // the editor — the canvas keeps the larger share. Polled rather than read
  // once: the panel opens as a drawer, so the first measurement is of a width
  // still sliding.
  const viewport = page.viewportSize()!;
  const settled = Math.min(608, Math.max(408, viewport.width * 0.3));
  await expect
    .poll(async () => (await panel.boundingBox())!.width)
    .toBeCloseTo(settled, 0);
  const box = (await panel.boundingBox())!;
  expect(box.width).toBeLessThan(viewport.width / 2);
  // It pushes rather than overlays: the canvas ends where the panel begins.
  const canvas = (await page.locator('.react-flow').boundingBox())!;
  expect(canvas.x + canvas.width).toBeLessThanOrEqual(box.x + 1);
  await page.screenshot({ path: `${SHOT_DIR}/docked-desktop.png` });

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

test('portrait tablet keeps the panel a column, at its floor width', async ({ page }) => {
  await page.setViewportSize({ width: 820, height: 1180 });
  await signIn(page);
  const trigger = await newPipeline(page);

  await trigger.click();
  const panel = page.getByTestId('inspector-panel');
  await expect(panel).toBeVisible();

  // 30vw of 820px is under the floor, so the panel sits at its minimum — the
  // form's own 360px plus the card's 24px inset on each side — and it is still
  // a column, not a sheet: the canvas keeps the rest of the width.
  await expect.poll(async () => (await panel.boundingBox())!.width).toBe(408);
  const box = (await panel.boundingBox())!;
  expect(box.x).toBeGreaterThan(400);
  await page.screenshot({ path: `${SHOT_DIR}/tablet-docked.png` });
});

/* T1.3 — the step's name is its id, so renaming it is a refactor: the tile's
   caption, the edges and every `$node("id")` reference move together. Driven
   live because the rewrite is only *proved* by a save and a reload — a rename
   that looked right in React state and wrote the old id to the server is
   exactly the failure this guards against. */
test('renaming a step survives a save and a reload', async ({ page }) => {
  await signIn(page);
  await newPipeline(page);

  const panel = page.getByTestId('inspector-panel');
  await panel.getByRole('button', { name: /Rename this step/ }).click();
  const box = panel.getByLabel('Step name');
  await box.fill('kick off');
  await box.press('Enter');
  await expect(panel.getByRole('button', { name: /Rename this step/ })).toHaveText('kick off');
  await expect(page.locator('.react-flow__node', { hasText: 'kick off' })).toBeVisible();

  // A name another step already has is refused in the box, with the reason.
  await page.getByRole('button', { name: 'Add step' }).click();
  const picker = page.getByRole('dialog', { name: 'Add a step' });
  await picker.getByLabel('Search all steps').fill('Set Fields');
  await picker.getByRole('button', { name: /^Set Fields/ }).first().click();
  await expect(picker).toBeHidden();
  await panel.getByRole('button', { name: /Rename this step/ }).click();
  const clash = panel.getByLabel('Step name');
  await clash.fill('kick off');
  await expect(panel.getByText(/already has this name/)).toBeVisible();
  await clash.press('Escape');

  await page.getByRole('button', { name: /^Save/ }).click();
  await page.reload();
  await expect(page.locator('.react-flow__node', { hasText: 'kick off' })).toBeVisible();
});

/* T1.5/T1.6 — the tabbed body, and the panel under a finger. `hasTouch` is what
   puts Chromium into `pointer: coarse`, which is the media query the 44px floor
   is written against (the rule T3.11 established). */
test.describe('the panel on a tablet', () => {
  test.use({ viewport: { width: 1024, height: 768 }, hasTouch: true, isMobile: true });

  test('is tabbed, and its controls clear the touch floor', async ({ page }) => {
    await signIn(page);
    await newPipeline(page);

    const panel = page.getByTestId('inspector-panel');
    // Configure is where you land — the fields are why the panel opened.
    await expect(panel.getByRole('tab', { name: 'Configure' })).toHaveAttribute(
      'aria-selected',
      'true',
    );

    await panel.getByRole('tab', { name: 'Test' }).tap();
    await expect(panel.getByText('What this step produced')).toBeVisible();
    await expect(panel.getByText(/Run this step to see what it produces/)).toBeVisible();

    for (const name of ['Configure', 'Test']) {
      const tab = panel.getByRole('tab', { name });
      const size = (await tab.boundingBox())!;
      expect(
        Math.round(size.height),
        `${name} tab is ${size.height}px tall`,
      ).toBeGreaterThanOrEqual(44);
    }

    // The header's controls too: rename, copy-id and the ⋯ menu.
    for (const label of [/Rename this step/, /Copy this step/, 'More actions for this step']) {
      const control = panel.getByRole('button', { name: label });
      const size = (await control.boundingBox())!;
      expect(Math.round(size.height), `${label} is ${size.height}px tall`).toBeGreaterThanOrEqual(
        44,
      );
    }
  });
});
