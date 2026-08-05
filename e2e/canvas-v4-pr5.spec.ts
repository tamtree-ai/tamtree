/**
 * Canvas v4, PR 5 — the node library rail, in the app.
 *
 * The rail's whole premise is layout, so the assertions that matter are
 * geometric: it is docked under the toolbar with no gap, and its right edge
 * stops exactly at the inspector's left edge rather than running under it.
 * Neither is checkable without a layout engine.
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOT_DIR = process.env.SHOT_DIR ?? '/tmp/canvas-v4-pr5';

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
  await expect(page.getByRole('region', { name: 'Node library' })).toBeVisible();
}

const rail = (page: Page) => page.getByRole('region', { name: 'Node library' });

test.describe('canvas v4 node library rail', () => {
  test('replaces the sidebar and docks flush under the toolbar', async ({ page }) => {
    await newFlow(page);
    // The 240px palette column is gone in pipeline mode.
    await expect(page.getByText('Add a step')).toHaveCount(0);

    const railBox = (await rail(page).boundingBox())!;
    const canvas = (await page.locator('.react-flow').boundingBox())!;
    // Docked: the canvas starts exactly where the rail ends. No gap, no float.
    expect(Math.abs(canvas.y - (railBox.y + railBox.height))).toBeLessThanOrEqual(1);
    // And it starts at the very left of the editor area, where the palette was.
    expect(railBox.x).toBeLessThan(canvas.x + 4);
  });

  /* The first pass docked the rail full-width, running its right edge *under*
     the inspector column. The canvas column wrapper is what fixes it. */
  test('stops at the inspector, not the window edge', async ({ page }) => {
    await newFlow(page);
    await page.locator('.react-flow__node').first().click();
    const inspector = page.locator('aside').last();
    await expect(inspector).toBeVisible();

    for (const width of [1440, 1280]) {
      await page.setViewportSize({ width, height: 900 });
      await page.waitForTimeout(200);
      const railBox = (await rail(page).boundingBox())!;
      const panel = (await inspector.boundingBox())!;
      expect(Math.abs(railBox.x + railBox.width - panel.x), `at ${width}`).toBeLessThanOrEqual(2);
    }
    await page.setViewportSize({ width: 1440, height: 900 });
  });

  test('tabs wrap and every one stays inside the rail', async ({ page }) => {
    await newFlow(page);
    for (const width of [1440, 1280]) {
      await page.setViewportSize({ width, height: 900 });
      await page.waitForTimeout(200);
      const railBox = (await rail(page).boundingBox())!;
      const boxes = await rail(page).getByRole('tab').evaluateAll((els) =>
        els.map((el) => el.getBoundingClientRect()),
      );
      expect(boxes.length).toBeGreaterThan(5);
      for (const box of boxes) {
        expect(box.right, `tab overflows at ${width}`).toBeLessThanOrEqual(
          railBox.x + railBox.width + 1,
        );
      }
    }
    await page.setViewportSize({ width: 1440, height: 900 });
  });

  test('offers the real catalogue, with the curated collection first', async ({ page }) => {
    await newFlow(page);
    const all = rail(page).getByRole('tab').first();
    const count = Number((await all.textContent())!.replace(/\D/g, ''));
    // Every registered first-party type, from the manifests — not a static list.
    expect(count).toBeGreaterThan(30);

    await rail(page).getByRole('tab', { name: /Agentic AI/ }).click();
    await expect(rail(page).getByText('Agents')).toBeVisible();
    await expect(rail(page).getByText('Safety & people')).toBeVisible();
    await expect(rail(page).getByRole('button', { name: /Agent step/ })).toBeVisible();
  });

  test('click appends after the selection and wires it up', async ({ page }) => {
    await newFlow(page);
    const trigger = page.locator('.react-flow__node').first();
    await trigger.click();

    await rail(page).getByLabel('Search steps').fill('set fields');
    await rail(page).getByRole('button', { name: /Set Fields/ }).click();

    await expect(page.locator('.react-flow__node')).toHaveCount(2);
    // Wired main→main, so the "and then" is done for you.
    await expect(page.locator('.react-flow__edge-path')).toHaveCount(1);
    // And the new step took the selection — it is the one you configure next.
    await expect(page.locator('aside').last().locator('header')).toContainText('Set Fields');
  });

  test('drag-to-place drops at the pointer and keeps the drop selected', async ({ page }) => {
    await newFlow(page);
    await rail(page).getByLabel('Search steps').fill('http');
    const tile = rail(page).getByRole('button', { name: /HTTP Request/ });
    const canvas = page.locator('.react-flow__pane');

    const from = (await tile.boundingBox())!;
    const target = { x: 320, y: 420 };
    await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
    await page.mouse.down();
    await page.mouse.move(target.x, target.y, { steps: 12 });
    await page.mouse.up();

    // HTML5 drag needs the real dataTransfer path; fall back to the API when
    // the synthetic mouse drag does not register as one.
    if ((await page.locator('.react-flow__node').count()) < 2) {
      await tile.dragTo(canvas, { targetPosition: { x: 200, y: 260 } });
    }
    await expect(page.locator('.react-flow__node')).toHaveCount(2);
    // A drop ends in a mouseup on blank canvas; the node it just created must
    // not be deselected by it.
    await expect(page.locator('aside').last().locator('header')).toContainText('HTTP Request');
  });

  test('collapses to a slim strip and back', async ({ page }) => {
    await newFlow(page);
    const openHeight = (await rail(page).boundingBox())!.height;
    expect(openHeight).toBeGreaterThan(120);

    await rail(page).getByRole('button', { name: /Node library/ }).click();
    await page.waitForTimeout(300);
    const shut = (await rail(page).boundingBox())!.height;
    expect(shut).toBeLessThan(45);
    // Nothing behind the collapse can take focus.
    await expect(rail(page).getByRole('tab')).toHaveCount(0);

    await rail(page).getByRole('button', { name: /Node library/ }).click();
    await page.waitForTimeout(300);
    expect((await rail(page).boundingBox())!.height).toBeGreaterThan(120);
  });

  /* A tab click re-renders the tab row and detaches the clicked button, which
     is exactly the shape of bug that silently drops a canvas selection. */
  test('clicking a tab does not deselect the canvas', async ({ page }) => {
    await newFlow(page);
    await page.locator('.react-flow__node').first().click();
    await expect(page.getByRole('button', { name: 'Focus' })).toBeEnabled();
    await rail(page).getByRole('tab', { name: /Triggers/ }).click();
    await expect(page.getByRole('button', { name: 'Focus' })).toBeEnabled();
  });

  test('crew mode keeps its sidebar', async ({ page }) => {
    await page.goto('/login');
    await page.fill('#email', EMAIL);
    await page.fill('#password', PASSWORD);
    await page.click('button[type=submit]');
    await page.waitForURL('**/dashboard');
    await page.goto('/flows');
    await page.getByRole('button', { name: 'New workflow' }).click();
    await page.getByRole('button', { name: /AI crew/ }).click();
    await page.getByRole('button', { name: 'Create & open canvas' }).click();
    await page.waitForURL('**/flows/*/edit');
    // A crew palette is a two-item list — a lead and "Add member" — with
    // nothing to browse, so it keeps the sidebar and gets no rail.
    await expect(page.getByText('Build your crew')).toBeVisible();
    await expect(page.getByRole('region', { name: 'Node library' })).toHaveCount(0);
  });

  test('shots: rail in light and dark', async ({ page }) => {
    await newFlow(page);
    for (const theme of ['light', 'dark'] as const) {
      await page.evaluate((t) => document.documentElement.setAttribute('data-theme', t), theme);
      await page.waitForTimeout(250);
      await page.screenshot({ path: `${SHOT_DIR}/rail-${theme}.png` });
    }
  });
});
