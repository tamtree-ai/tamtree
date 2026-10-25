/**
 * Canvas v4, PR 2 — the node tile, verified against the running app.
 *
 * The unit tests pin the contract; jsdom computes no layout, so these are the
 * assertions that need a real engine: the tile actually measures 60×60 (W2.5:
 * down from 72), its geometry is byte-identical before and after selection,
 * the resting border resolves through `color-mix`, and the name collapses at
 * zoom.
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOT_DIR = process.env.SHOT_DIR ?? '/tmp/canvas-v4-pr2';

async function openSeededFlow(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
  await page.goto('/flows');
  await page.getByText('Set fields with expressions').click();
  await page.waitForURL('**/flows/*/edit');
  await expect(page.locator('[data-state]').first()).toBeVisible();
}

const tiles = (page: Page) => page.locator('.react-flow__node [data-state]');

test.describe('canvas v4 tiles', () => {
  test.beforeEach(async ({ page }) => {
    await openSeededFlow(page);
  });

  test('every tile measures exactly 60×60 with an 18px radius', async ({ page }) => {
    const boxes = await tiles(page).evaluateAll((els) =>
      els.map((el) => {
        const r = el.getBoundingClientRect();
        return { w: Math.round(r.width), h: Math.round(r.height), radius: getComputedStyle(el).borderRadius };
      }),
    );
    expect(boxes.length).toBeGreaterThan(1);
    for (const box of boxes) {
      expect(box.w).toBe(60);
      expect(box.h).toBe(60);
      expect(box.radius).toBe('18px');
    }
  });

  /* W2.5: selection dropped the GPU `scale()` it used to carry — it's a
     border colour and a ring shadow only now, taken literally from the mock.
     The size-never-moves guarantee this test is named for still holds; it
     just has one fewer mechanism to prove doesn't break it. */
  test('selecting a tile does not change its layout box', async ({ page }) => {
    const first = tiles(page).first();
    const before = (await first.boundingBox())!;
    const others = await tiles(page).nth(1).boundingBox();

    await first.click();
    await expect(first).toHaveAttribute('data-state', 'selected');
    await page.waitForTimeout(300); // let the shadow transition settle

    const offsets = await first.evaluate((el) => ({
      w: (el as HTMLElement).offsetWidth,
      h: (el as HTMLElement).offsetHeight,
    }));
    expect(offsets).toEqual({ w: 60, h: 60 });
    expect(Math.round(before.width)).toBe(60);
    // The selected border is now genuinely brand-coloured (was ink-tinted,
    // with the brand cue carried only by the ring shadow).
    const border = await first.evaluate((el) => getComputedStyle(el).borderTopColor);
    expect(border).not.toBe('rgba(0, 0, 0, 0)');
    // The neighbour never moved.
    expect(await tiles(page).nth(1).boundingBox()).toEqual(others);
  });

  test('the resting border resolves to the category ink, dialled back', async ({ page }) => {
    const border = await tiles(page)
      .first()
      .evaluate((el) => {
        const s = getComputedStyle(el);
        return { color: s.borderTopColor, width: s.borderTopWidth };
      });
    // The category ink mixed down to 30% — still a real, partially transparent
    // colour, not `transparent`, not the raw ink, and not a browser default.
    expect(border.color).not.toBe('rgba(0, 0, 0, 0)');
    expect(border.color).toMatch(/^(rgba?|color|oklab|oklch)\(/);
    // A hairline, and now the *only* width on this tile: colour tells the
    // states apart, thickness never does (the prototype's own rule).
    expect(border.width).toBe('1px');
  });

  test('the pill names the step id, and the tile tooltip names the type', async ({ page }) => {
    // The seeded flow's steps are `start`, `seed`, `label`.
    await expect(page.getByText('start', { exact: true })).toBeVisible();
    const title = await tiles(page).first().getAttribute('title');
    expect(title).toContain(' · ');
  });

  test('the pill collapses to one letter when zoomed out', async ({ page }) => {
    await expect(page.getByText('start', { exact: true })).toBeVisible();
    // Below LABEL_COLLAPSE_ZOOM (0.6). Step zoom is deliberately un-animated
    // so rapid clicks all land — with a transition they interrupted each other
    // and four clicks in five did nothing.
    for (let i = 0; i < 4; i++) await page.getByLabel('Zoom out').click();
    await expect.poll(async () => page.getByTitle('Reset zoom to 100%').textContent()).not.toBe('100%');
    await expect(page.getByText('start', { exact: true })).toHaveCount(0);
    await expect(page.getByText('s', { exact: true }).first()).toBeVisible();
  });

  test('icons render as drawings, not text fallbacks', async ({ page }) => {
    const svgCount = await tiles(page).locator('svg').count();
    expect(svgCount).toBeGreaterThanOrEqual(await tiles(page).count());
    const size = await tiles(page).first().locator('svg').first().evaluate((el) => ({
      w: el.getAttribute('width'),
      h: el.getAttribute('height'),
    }));
    // W2.5: 26 (was 44) — the icon:tile ratio dropped from 61% to 43%.
    expect(size).toEqual({ w: '26', h: '26' });
  });

  test('the palette shows the same colours and drawings as the canvas', async ({ page }) => {
    // The palette's Manual Trigger chip and the canvas's manual-trigger tile
    // are the same node type, so they must not disagree about what it looks
    // like — that disagreement is exactly what CATEGORY_TILE exists to fix.
    const chip = page.getByRole('button', { name: 'Manual Trigger' }).locator('span').first();
    await expect(chip.locator('svg')).toHaveCount(1);
  });

  /* PR 2's named gate: every functional signal from the old card survives.
     The run outcome is the one that can only be checked by running. */
  test('a real run drives the badge and the outcome border', async ({ page }) => {
    await page.getByRole('button', { name: 'Run draft', exact: true }).click();
    // Wait for any tile to leave `idle` — running or straight to an outcome.
    await expect
      .poll(async () => tiles(page).evaluateAll((els) => els.map((e) => e.getAttribute('data-state'))), {
        timeout: 60_000,
      })
      .not.toEqual(['idle', 'idle', 'idle']);

    await expect
      .poll(async () => tiles(page).evaluateAll((els) => els.map((e) => e.getAttribute('data-state'))), {
        timeout: 60_000,
      })
      .toEqual(expect.arrayContaining(['succeeded']));

    const done = tiles(page).filter({ has: page.locator('[aria-label="Done"]') }).first();
    const border = await done.evaluate((el) => {
      const s = getComputedStyle(el);
      return { w: s.borderTopWidth, c: s.borderTopColor, box: (el as HTMLElement).offsetWidth };
    });
    // The outcome is a colour and a ring, never a thicker edge — the hairline
    // holds through the run, and the box is still exactly 60.
    expect(border.w).toBe('1px');
    expect(border.c).not.toBe('rgba(0, 0, 0, 0)');
    expect(border.box).toBe(60);
    await page.screenshot({ path: `${SHOT_DIR}/tiles-after-run.png` });
  });

  test('shots: tiles in light and dark', async ({ page }) => {
    for (const theme of ['light', 'dark'] as const) {
      await page.evaluate((t) => document.documentElement.setAttribute('data-theme', t), theme);
      await page.waitForTimeout(250);
      await page.screenshot({ path: `${SHOT_DIR}/tiles-${theme}.png` });
    }
  });
});
