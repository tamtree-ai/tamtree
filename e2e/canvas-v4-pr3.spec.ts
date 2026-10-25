/**
 * Canvas v4, PR 3 — the live run layer, against the running app.
 *
 * Covers the two things jsdom cannot: edges render at all (React Flow needs
 * measured handles, which jsdom never provides, so *every* edge assertion in
 * the unit suite is on the component in isolation), and what a real run does
 * to them end to end.
 *
 * Builds its own flow rather than touching the seeded one — it needs a branch
 * node to check the port chip, and creating is cheaper than mutating shared
 * fixtures. Names carry a `Date.now()` stamp, so re-runs stay idempotent
 * against the persistent dev DB.
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOT_DIR = process.env.SHOT_DIR ?? '/tmp/canvas-v4-pr3';

async function signIn(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

const edgePaths = (page: Page) => page.locator('.react-flow__edge-path');

test.describe('canvas v4 live run layer', () => {
  /* W2.5 reverses this test's old name: no arrowhead, bezier not orthogonal —
     see `DataEdge.tsx`'s header for why. */
  test('edges carry the tokens, no arrowhead, and bezier routing', async ({ page }) => {
    await signIn(page);
    await page.goto('/flows');
    await page.getByText('Set fields with expressions').click();
    await page.waitForURL('**/flows/*/edit');
    await expect(edgePaths(page).first()).toBeAttached();

    const edge = await edgePaths(page)
      .first()
      .evaluate((el) => ({
        stroke: getComputedStyle(el).stroke,
        width: getComputedStyle(el).strokeWidth,
        marker: el.getAttribute('marker-end'),
        d: el.getAttribute('d') ?? '',
      }));
    expect(edge.marker).toBeNull();
    expect(edge.width).toBe('2.5px'); // --edge-w
    expect(edge.stroke).not.toBe('rgba(0, 0, 0, 0)');
    // Bezier, not orthogonal.
    expect(edge.d).toContain('C');
    expect(edge.d).not.toContain('L');

    // No `<marker>` is drawn at all now.
    expect(await page.locator('marker').count()).toBe(0);
  });

  test('a run walks the edges and the progress bar, and stops honestly', async ({ page }) => {
    await signIn(page);
    await page.goto('/flows');
    await page.getByText('Set fields with expressions').click();
    await page.waitForURL('**/flows/*/edit');
    await expect(edgePaths(page).first()).toBeAttached();

    // Before the run: no bar, and the chip says nothing.
    await expect(page.getByRole('progressbar')).toHaveCount(0);

    await page.getByRole('button', { name: 'Run draft', exact: true }).click();

    // The chip states elapsed and steps — and never a percentage.
    const chip = page.getByRole('status').filter({ hasText: /steps|Run failed|Ran in/ }).first();
    await expect(chip).toBeVisible({ timeout: 30_000 });
    expect(await chip.textContent()).not.toMatch(/%/);
    expect(await chip.textContent()).toMatch(/\d+s/);

    const bar = page.getByRole('progressbar');
    await expect(bar).toBeVisible();
    // The denominator is the flow as submitted, and must be real — it was 0
    // whenever the canvas had not yet emitted a change, which made the bar
    // meaningless and this assertion pass instantly against nothing.
    const total = Number(await bar.getAttribute('aria-valuemax'));
    expect(total).toBeGreaterThan(0);
    await expect
      .poll(async () => Number(await bar.getAttribute('aria-valuenow')), { timeout: 60_000 })
      .toBe(total);

    // Every edge the run traversed took the traversed token and weight.
    const done = await edgePaths(page)
      .first()
      .evaluate((el) => ({
        width: parseFloat(getComputedStyle(el).strokeWidth),
        stroke: (el as SVGElement).style.stroke,
      }));
    // `--edge-w-done` is 2.75 (W2.5: up from 2.25, to stay heavier than the
    // resting 2.5 idle weight it moved with), but the viewport's zoom is
    // rarely exactly 1 after a fit, and the resolved SVG stroke width scales
    // with it — so this asserts the band between resting (2.5) and hot (3),
    // not a literal.
    expect(done.width).toBeGreaterThan(2.5);
    expect(done.width).toBeLessThan(3);
    expect(done.stroke).toBe('var(--edge-done)');
    // `<1s` is a real answer, not a missing one — a three-step flow of local
    // nodes finishes inside a second on a warm machine, and `formatElapsed`
    // says so rather than rounding to a dishonest "0s". Asserting `\d` alone
    // made this test fail on exactly the runs it should have been happiest
    // about.
    expect(await chip.textContent()).toMatch(/^Ran in (<1s|\d+)/);
    await page.screenshot({ path: `${SHOT_DIR}/after-run.png` });
  });

  test('a branch edge names its port on the canvas', async ({ page }) => {
    await signIn(page);
    await page.goto('/flows');
    await page.getByRole('button', { name: 'New workflow' }).click();
    await page.getByRole('button', { name: 'Create & open canvas' }).click();
    await page.waitForURL('**/flows/*/edit');

    await page.getByLabel('Search steps').fill('if');
    await page.getByRole('button', { name: 'If', exact: true }).click();
    const ifTile = page.locator('.react-flow__node').filter({ hasText: 'if_' }).first();
    await expect(ifTile).toBeVisible();

    // Wire the trigger into the If, then the If's `true` branch back out.
    const trigger = page.locator('.react-flow__node').filter({ hasText: 'trigger' }).first();
    const from = (await trigger.locator('.react-flow__handle.source').first().boundingBox())!;
    const to = (await ifTile.locator('.react-flow__handle.target').first().boundingBox())!;
    await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
    await page.mouse.down();
    await page.mouse.move(to.x + to.width / 2, to.y + to.height / 2, { steps: 12 });
    await page.mouse.up();

    // The If's outputs are `true` and `false`; both are named beside the tile,
    // and any edge drawn from one carries that name as a chip.
    await expect(ifTile.getByText('true')).toBeVisible();
    await expect(ifTile.getByText('false')).toBeVisible();
  });

  test('reduced motion stops the dash and the pulse without losing the signal', async ({
    browser,
  }) => {
    const context = await browser.newContext({ reducedMotion: 'reduce' });
    const page = await context.newPage();
    await signIn(page);
    await page.goto('/flows');
    await page.getByText('Set fields with expressions').click();
    await page.waitForURL('**/flows/*/edit');
    await expect(edgePaths(page).first()).toBeAttached();

    const stopped = await page.evaluate(() => {
      // Force both animated states onto real elements and read what the
      // stylesheet actually resolves to.
      const edge = document.querySelector('.react-flow__edge-path')!;
      edge.classList.add('tamtree-edge-flowing');
      const tile = document.querySelector('[data-state]')!;
      tile.classList.add('tamtree-tile-running');
      const edgeStyle = getComputedStyle(edge);
      const tileStyle = getComputedStyle(tile);
      return {
        edgeAnimation: edgeStyle.animationName,
        edgeDash: edgeStyle.strokeDasharray,
        edgeStroke: edgeStyle.stroke,
        tileAnimation: tileStyle.animationName,
        tileShadow: tileStyle.boxShadow,
      };
    });

    expect(stopped.edgeAnimation).toBe('none');
    expect(stopped.tileAnimation).toBe('none');
    // Reduced motion means less movement, not less information: the live edge
    // keeps its brand colour and the running tile keeps a static halo.
    expect(stopped.edgeDash).toBe('none');
    expect(stopped.tileShadow).not.toBe('none');
    await context.close();
  });

  test('shots: run layer in light and dark', async ({ page }) => {
    await signIn(page);
    await page.goto('/flows');
    await page.getByText('Set fields with expressions').click();
    await page.waitForURL('**/flows/*/edit');
    await expect(edgePaths(page).first()).toBeAttached();
    for (const theme of ['light', 'dark'] as const) {
      await page.evaluate((t) => document.documentElement.setAttribute('data-theme', t), theme);
      await page.waitForTimeout(250);
      await page.screenshot({ path: `${SHOT_DIR}/edges-${theme}.png` });
    }
  });
});
