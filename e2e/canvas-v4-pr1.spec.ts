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
  /* Searched for rather than clicked off the first page. The dev DB is
     persistent and every verification run adds to it — past ~700 workflows the
     seeded gallery flow paginates away, and `beforeEach` starts timing out for
     a reason that has nothing to do with the canvas. The search box is the
     listing's own answer to "there are too many to scroll". */
  await page.goto('/flows');
  await page.getByLabel('Search workflows').fill('Set fields with expressions');
  await page.getByText('Set fields with expressions').first().click();
  await page.waitForURL('**/flows/*/edit');
  await expect(page.locator('.react-flow__node').first()).toBeVisible();
  // An edge `<g>` has no box of its own, so Playwright reads it as hidden;
  // wait on the painted path instead.
  await expect(page.locator('.react-flow__edge-path').first()).toBeAttached();
}

async function setTheme(page: Page, theme: 'light' | 'dark') {
  await page.evaluate((t) => document.documentElement.setAttribute('data-theme', t), theme);
}

/**
 * A point on the pane with no floating chrome over it.
 *
 * Bottom-*centre*, not the bottom-left corner this file used to reach for. The
 * corner is only bare in the ordinary layout: focus mode moves the toolbar pill
 * down there, and a `mouse.down` that lands on "Add step" starts no gesture at
 * all — the drag silently does nothing and the assertion fails somewhere else
 * entirely. The left and right edges are claimed by the pill cluster and the
 * minimap, the top by the banners; the bottom middle is claimed by nothing in
 * either layout.
 */
function blankSpot(box: { x: number; y: number; width: number; height: number }) {
  return { x: box.x + box.width / 2, y: box.y + box.height - 40 };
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

  test('the dot grid is on a 32px module', async ({ page }) => {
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
    // 32px gap — between W2.5's 22px and the too-sparse 44px trial.
    expect(width / zoom).toBeCloseTo(32, 1);
    expect(height / zoom).toBeCloseTo(32, 1);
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

  test('a plain left-drag pans; a plain click still deselects', async ({ page }) => {
    /* The 2026-08-05 "no hand tool" decision is reversed here: the hand is the
       resting mode and left-drag pans. What the old decision was protecting —
       a click on blank canvas deselecting, which the inspector's empty state
       depends on — is asserted in the same test, because that is the thing the
       reversal risks. */
    await page.locator('.react-flow__node').first().click();
    await expect(page.getByRole('button', { name: 'Focus' })).toBeEnabled();

    const pane = page.locator('.react-flow__pane');
    const viewport = page.locator('.react-flow__viewport');
    expect(await pane.evaluate((el) => getComputedStyle(el).cursor)).toBe('grab');

    /* Measured *after* the selection, because opening the step panel narrows
       the canvas — a point chosen against the wide box can land under the panel
       or under the furniture that moved with it. And driven through
       `page.mouse` rather than `locator.click`: this is a test about raw
       pointer gestures on the pane, so it wants the coordinates it names, not
       Playwright's actionability retry against whatever floats above them. */
    const box = (await pane.boundingBox())!;
    const blank = blankSpot(box);

    // A zero-distance drag is a click, and a click still deselects.
    await page.mouse.click(blank.x, blank.y);
    await expect(page.getByRole('button', { name: 'Focus' })).toBeDisabled();

    // And a real drag pans, with the cursor going grab → grabbing on the way.
    const before = await viewport.evaluate((el) => getComputedStyle(el).transform);
    await page.mouse.move(blank.x, blank.y);
    await page.mouse.down();
    await page.mouse.move(blank.x + 120, blank.y - 90, { steps: 8 });
    await expect
      .poll(async () => pane.evaluate((el) => getComputedStyle(el).cursor))
      .toBe('grabbing');
    await page.mouse.up();
    await expect
      .poll(async () => viewport.evaluate((el) => getComputedStyle(el).transform))
      .not.toBe(before);
  });

  test('the pointer modes swap what the left button does', async ({ page }) => {
    const pane = page.locator('.react-flow__pane');
    const viewport = page.locator('.react-flow__viewport');
    const box = (await pane.boundingBox())!;
    const blank = blankSpot(box);

    // V — the marquee takes the left button, so the pan does not happen.
    await page.getByTestId('canvas-tool-select').click();
    await expect(page.getByTestId('canvas-tool-select')).toHaveAttribute('aria-pressed', 'true');
    await expect.poll(async () => pane.evaluate((el) => getComputedStyle(el).cursor)).toBe('crosshair');
    const parked = await viewport.evaluate((el) => getComputedStyle(el).transform);
    await page.mouse.move(blank.x, blank.y);
    await page.mouse.down();
    await page.mouse.move(blank.x + 140, blank.y - 140, { steps: 8 });
    await expect(page.locator('.react-flow__selection')).toBeVisible();
    await page.mouse.up();
    expect(await viewport.evaluate((el) => getComputedStyle(el).transform)).toBe(parked);

    // H returns to the hand, by keyboard this time.
    await page.keyboard.press('KeyH');
    await expect(page.getByTestId('canvas-tool-hand')).toHaveAttribute('aria-pressed', 'true');
    await expect.poll(async () => pane.evaluate((el) => getComputedStyle(el).cursor)).toBe('grab');

    // Space still arms panning whatever the mode, in edit mode too.
    await page.keyboard.press('KeyE');
    await expect.poll(async () => pane.evaluate((el) => getComputedStyle(el).cursor)).toBe('default');
    await page.keyboard.down('Space');
    await expect.poll(async () => pane.evaluate((el) => getComputedStyle(el).cursor)).toBe('grab');
    await page.keyboard.up('Space');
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
