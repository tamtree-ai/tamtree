/**
 * Canvas v4, PR 6 — the step picker, in the app.
 *
 * The unit tests own the behaviour; these check the things that need a real
 * browser: the panel is the one browsing surface, it sits above every other
 * overlay, its bands don't collapse under a fixed height, and Escape gets you
 * out.
 *
 * Phase-4 T4.3 deleted the rail this used to open from, and with it the "More"
 * tile — the dialog is now reached from the canvas's standing "Add step"
 * button, an edge's `+`, `/`, ⌘K and the empty-canvas CTA. The assertions are
 * unchanged: it was always meant to be the single browsing surface, and now it
 * is the only one.
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOT_DIR = process.env.SHOT_DIR ?? '/tmp/canvas-v4-pr6';

async function newFlow(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  await expect(page.getByRole('button', { name: 'Add step' })).toBeVisible();
}

async function openPicker(page: Page) {
  await page.getByRole('button', { name: 'Add step' }).click();
  const panel = page.getByRole('dialog', { name: 'Add a step' });
  await expect(panel).toBeVisible();
  return panel;
}

test.describe('canvas v4 step picker', () => {
  test('opens from the canvas Add step button and shows the whole catalogue', async ({ page }) => {
    await newFlow(page);
    const panel = await openPicker(page);

    const count = Number((await panel.getByText(/\d+ steps/).textContent())!.replace(/\D/g, ''));
    expect(count).toBeGreaterThan(30);
    // The category rail takes any number of categories, all readable.
    const rows = panel.getByRole('navigation', { name: 'Categories' }).getByRole('button');
    expect(await rows.count()).toBeGreaterThan(8);
    await page.screenshot({ path: `${SHOT_DIR}/picker.png` });
  });

  /* Flex children shrink by default, so under `max-height` the fixed bands
     collapse and clip their own content — the mock lost its category chips
     this way. `flex-none` on the bands, `min-h-0` on the scroller. */
  test('the fixed bands keep their height under the panel’s max-height', async ({ page }) => {
    await newFlow(page);
    const panel = await openPicker(page);
    const search = panel.getByLabel('Search all steps');
    const rail = panel.getByRole('navigation', { name: 'Categories' });

    const searchBox = (await search.boundingBox())!;
    const railBox = (await rail.boundingBox())!;
    const panelBox = (await panel.boundingBox())!;
    expect(searchBox.height).toBeGreaterThan(16);
    expect(railBox.width).toBeGreaterThan(150); // not squeezed to nothing
    // The rail fills the panel's height between the bands, and never exceeds it.
    expect(railBox.height).toBeLessThanOrEqual(panelBox.height);
  });

  test('the category rail filters and drops the redundant header', async ({ page }) => {
    await newFlow(page);
    const panel = await openPicker(page);
    await expect(panel.getByRole('heading', { name: 'Triggers' })).toBeVisible();
    await panel.getByRole('navigation', { name: 'Categories' }).getByRole('button', { name: /^Triggers/ }).click();
    await expect(panel.getByRole('heading', { name: 'Triggers' })).toHaveCount(0);
    await expect(panel.getByRole('button', { name: /Manual Trigger/ })).toBeVisible();
    await expect(panel.getByRole('button', { name: /Set Fields/ })).toHaveCount(0);
  });

  test('adds a step and closes', async ({ page }) => {
    await newFlow(page);
    const panel = await openPicker(page);
    await panel.getByLabel('Search all steps').fill('classify');
    await panel.getByRole('button', { name: /Classify/ }).click();
    await expect(page.getByRole('dialog', { name: 'Add a step' })).toHaveCount(0);
    await expect(page.locator('.react-flow__node')).toHaveCount(2);
  });

  test('keyboard: type, arrow, enter — without touching the mouse', async ({ page }) => {
    await newFlow(page);
    await openPicker(page);
    // The search is focused on open, so typing just works. `split out` rather
    // than a shorter word on purpose: search covers descriptions as well as
    // names, so "sort" also matches Classify ("Sorts text into…") and Enter
    // would add whichever the *cursor* is on — which is correct, and makes for
    // a confusing assertion.
    await page.keyboard.type('split out');
    await page.keyboard.press('Enter');
    await expect(page.getByRole('dialog', { name: 'Add a step' })).toHaveCount(0);
    await expect(page.locator('aside').last().locator('header')).toContainText('Split Out');
  });

  test('Escape closes it and leaves the canvas alone', async ({ page }) => {
    await newFlow(page);
    await openPicker(page);
    await page.keyboard.press('Escape');
    await expect(page.getByRole('dialog', { name: 'Add a step' })).toHaveCount(0);
    await expect(page.locator('.react-flow__node')).toHaveCount(1);
  });

  /* The mock's demo switcher got trapped under an overlay this way. Whenever a
     new full-screen layer lands, its stacking has to be checked against the
     ones already there. */
  test('sits above the canvas furniture and the rail', async ({ page }) => {
    await newFlow(page);
    const panel = await openPicker(page);
    const box = (await panel.boundingBox())!;
    // The element at the panel's own centre is inside the panel, not something
    // painted over it.
    const onTop = await page.evaluate(
      ({ x, y }) => {
        const el = document.elementFromPoint(x, y);
        return Boolean(el?.closest('[role="dialog"]'));
      },
      { x: box.x + box.width / 2, y: box.y + 24 },
    );
    expect(onTop).toBe(true);
  });

  test('shots: picker in light and dark', async ({ page }) => {
    await newFlow(page);
    await openPicker(page);
    for (const theme of ['light', 'dark'] as const) {
      await page.evaluate((t) => document.documentElement.setAttribute('data-theme', t), theme);
      await page.waitForTimeout(250);
      await page.screenshot({ path: `${SHOT_DIR}/picker-${theme}.png` });
    }
  });
});
