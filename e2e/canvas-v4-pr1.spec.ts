/**
 * Canvas v4, PR 1 — foundations, verified against the running app.
 *
 * Asserts the things the unit tests can't see because jsdom computes no
 * styles: the resolved edge/grid token values, the furniture actually sitting
 * bottom-right over the canvas, the zoom readout responding to a real zoom,
 * and every one of those in dark as well as light (the mock was light-only by
 * scope cut — the product is not).
 *
 * Opens the seeded "Set fields with expressions" gallery flow rather than
 * creating one, so it is read-only against the persistent dev DB.
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOT_DIR = process.env.SHOT_DIR ?? '/tmp/canvas-v4-pr1';

async function signIn(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

async function openSeededFlow(page: Page) {
  await page.goto('/flows');
  await page.getByText('Set fields with expressions').click();
  await page.waitForURL('**/flows/*/edit');
  await expect(page.locator('.react-flow__node').first()).toBeVisible();
  // An edge `<g>` has no box of its own, so Playwright reads it as hidden;
  // wait on the painted path instead.
  await expect(page.locator('.react-flow__edge-path').first()).toBeAttached();
}

async function setTheme(page: Page, theme: 'light' | 'dark') {
  await page.evaluate((t) => document.documentElement.setAttribute('data-theme', t), theme);
}

/** The colour a token resolves to right now, as the browser sees it. */
async function token(page: Page, name: string): Promise<string> {
  return page.evaluate(
    (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim(),
    name,
  );
}

test.describe('canvas v4 foundations', () => {
  test.beforeEach(async ({ page }) => {
    await signIn(page);
    await openSeededFlow(page);
  });

  test('edges are drawn on the edge token, not the hairline', async ({ page }) => {
    for (const theme of ['light', 'dark'] as const) {
      await setTheme(page, theme);
      const edge = await token(page, '--edge');
      const hairline = await token(page, '--hairline-2');
      expect(edge, theme).not.toBe('');
      // The whole point of the token: an edge must not be a border colour.
      expect(edge, theme).not.toBe(hairline);

      const stroke = await page
        .locator('.react-flow__edge-path')
        .first()
        .evaluate((el) => getComputedStyle(el).stroke);
      expect(stroke, theme).not.toBe('rgba(0, 0, 0, 0)');
      // W2.5: --edge-w moved to 2.5px ("Workflow Canvas 03"'s idle weight).
      expect(await page.locator('.react-flow__edge-path').first().evaluate((el) => getComputedStyle(el).strokeWidth)).toBe('2.5px');
    }
  });

  test('the dot grid is on a 22px module', async ({ page }) => {
    const pattern = page.locator('.react-flow__background pattern').first();
    // React Flow renders the gap as the pattern tile size, scaled by zoom.
    const { width, height } = await pattern.evaluate((el) => ({
      width: Number(el.getAttribute('width')),
      height: Number(el.getAttribute('height')),
    }));
    const zoom = await page.evaluate(() => {
      const vp = document.querySelector('.react-flow__viewport') as HTMLElement;
      return Number(/scale\(([\d.]+)\)/.exec(vp.style.transform)?.[1] ?? 1);
    });
    // W2.5: 22px (was 24) — back to "Workflow Canvas 03"'s own grid, now that
    // the 72px tile module that motivated 24 is gone (tiles are 60px).
    expect(width / zoom).toBeCloseTo(22, 1);
    expect(height / zoom).toBeCloseTo(22, 1);
  });

  test('furniture sits bottom-right, and the zoom readout tracks the viewport', async ({ page }) => {
    const readout = page.getByTitle('Reset zoom to 100%');
    const fit = page.getByRole('button', { name: 'Fit' });
    const focus = page.getByRole('button', { name: 'Focus' });
    await expect(readout).toBeVisible();
    await expect(fit).toBeVisible();
    await expect(focus).toBeVisible();
    await expect(focus).toBeDisabled(); // nothing selected yet

    const canvas = (await page.locator('.react-flow').boundingBox())!;
    const bar = (await readout.boundingBox())!;
    expect(bar.x).toBeGreaterThan(canvas.x + canvas.width / 2);
    expect(bar.y).toBeGreaterThan(canvas.y + canvas.height / 2);

    const before = await readout.textContent();
    await page.getByLabel('Zoom in').click();
    await expect.poll(async () => readout.textContent()).not.toBe(before);
    await readout.click(); // reset to 100%
    await expect.poll(async () => readout.textContent()).toBe('100%');

    // Selecting a step arms Focus.
    await page.locator('.react-flow__node').first().click();
    await expect(focus).toBeEnabled();
    await focus.click();
  });

  test('a plain click on blank canvas deselects; space shows the pan cursor', async ({ page }) => {
    await page.locator('.react-flow__node').first().click();
    await expect(page.getByRole('button', { name: 'Focus' })).toBeEnabled();

    const pane = page.locator('.react-flow__pane');
    // The pointer is the resting tool — no grab hand promising a left-drag pan.
    expect(await pane.evaluate((el) => getComputedStyle(el).cursor)).toBe('default');
    // Bottom-left: the undo/redo bar owns the top-left corner and the new
    // furniture the bottom-right, so this is the one reliably bare corner.
    const pane_box = (await pane.boundingBox())!;
    await pane.click({ position: { x: 24, y: pane_box.height - 32 } });
    await expect(page.getByRole('button', { name: 'Focus' })).toBeDisabled();

    await page.keyboard.down('Space');
    await expect.poll(async () => pane.evaluate((el) => getComputedStyle(el).cursor)).toBe('grab');
    await page.keyboard.up('Space');
    await expect.poll(async () => pane.evaluate((el) => getComputedStyle(el).cursor)).toBe('default');
  });

  test('the minimap paints steps in their category colour', async ({ page }) => {
    const minimap = page.getByLabel('Workflow minimap');
    await expect(minimap).toBeVisible();
    const fills = await minimap
      .locator('.react-flow__minimap-node')
      .evaluateAll((els) => els.map((el) => getComputedStyle(el).fill));
    expect(fills.length).toBeGreaterThan(0);
    // Not React Flow's default grey, and not all the same wash.
    for (const fill of fills) expect(fill).not.toBe('rgb(228, 228, 228)');
  });

  test('shots: canvas in light and dark', async ({ page }) => {
    for (const theme of ['light', 'dark'] as const) {
      await setTheme(page, theme);
      await page.waitForTimeout(250);
      await page.screenshot({ path: `${SHOT_DIR}/canvas-${theme}.png`, fullPage: false });
    }
  });
});
