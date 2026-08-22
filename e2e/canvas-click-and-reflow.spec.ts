/**
 * The 2026-08-22 canvas fixes, in a real browser.
 *
 * Every one of these is a question jsdom cannot answer. It computes no styles,
 * so it cannot say React Flow's multi-selection box is invisible; it lays
 * nothing out, so it cannot say an expanded frame stopped covering the steps
 * after it or that a tile's name sits inside the frame; and it cannot deliver
 * the click batches React Flow turns into a selection change.
 *
 * Reuses `canvas-inline-subflows-a.spec.ts`'s fixture shape — a parent with a
 * loop step and a sub-workflow step, both pointing at one child — stamped with
 * `Date.now()` so it stays idempotent against the persistent dev DB.
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const STUDIO = { 'X-Tamtree-Client': 'studio' };

/** Small, so the auto-fit lands on a zoom where a tile is a real target. */
const CHILD_STEPS = 4;

function childDefinition() {
  const nodes = [
    { id: 'start', type: 'tamtree.subworkflow_trigger', type_version: 1, params: {}, position: [0, 0] },
    ...Array.from({ length: CHILD_STEPS - 1 }, (_, i) => ({
      id: `shape_${i + 1}`,
      type: 'tamtree.set',
      type_version: 1,
      params: {},
      position: [220 * (i + 1), 0],
    })),
  ];
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes,
    connections: [{ from_node: 'start', from_port: 'main', to_node: 'shape_1', to_port: 'main' }],
    nodes_in_order: nodes.map((node) => node.id),
  };
}

/* A row, so "the steps after the sub-workflow" is a thing that exists: the
   loop sits between `greet` and `store`, and expanding it used to paint over
   `store` completely. */
function parentDefinition(childId: string) {
  const nodes = [
    { id: 'trigger_1', type: 'tamtree.manual_trigger', type_version: 1, params: {}, position: [0, 0] },
    { id: 'greet', type: 'tamtree.set', type_version: 1, params: {}, position: [260, 0] },
    { id: 'each_ticket', type: 'tamtree.loop', type_version: 1, params: { flow_id: childId }, position: [520, 0] },
    { id: 'store', type: 'tamtree.set', type_version: 1, params: {}, position: [780, 0] },
  ];
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes,
    connections: [
      { from_node: 'trigger_1', from_port: 'main', to_node: 'greet', to_port: 'main' },
      { from_node: 'greet', from_port: 'main', to_node: 'each_ticket', to_port: 'main' },
    ],
    nodes_in_order: nodes.map((node) => node.id),
  };
}

const created: string[] = [];

async function openFixture(page: Page): Promise<void> {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  const stamp = Date.now();
  const child = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `Child (canvas fixes e2e ${stamp})`, definition: childDefinition() },
  });
  expect(child.status(), await child.text()).toBe(201);
  const childId = (await child.json()).id as string;
  created.push(childId);

  const parent = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `Parent (canvas fixes e2e ${stamp})`, definition: parentDefinition(childId) },
  });
  expect(parent.status(), await parent.text()).toBe(201);
  const parentId = (await parent.json()).id as string;
  created.push(parentId);

  await page.goto(`/flows/${parentId}/edit`);
  await expect(page.locator('.react-flow__node')).toHaveCount(4);
}

const tile = (page: Page, id: string) => page.locator(`.react-flow__node[data-id="${id}"]`);
const pane = (page: Page) => page.locator('.react-flow__pane');
const panel = (page: Page) => page.getByTestId('inspector-panel');

async function fitAll(page: Page) {
  await page.getByRole('button', { name: 'Fit' }).click();
  await page.waitForTimeout(350);
}

/** Blank pane, clear of every floating cluster. */
async function blank(page: Page): Promise<{ x: number; y: number }> {
  const box = (await pane(page).boundingBox())!;
  return { x: box.x + box.width / 2, y: box.y + 80 };
}

/** Expand `each_ticket` into its frame and wait for the child to be drawn. */
async function expandLoop(page: Page) {
  await tile(page, 'each_ticket').getByRole('button', { name: /expand/i }).click();
  await expect(page.locator('.react-flow__node[data-id^="sub:each_ticket:"]')).toHaveCount(
    CHILD_STEPS,
  );
  await page.waitForTimeout(400); // the auto-fit
}

test.describe('canvas click, selection and reflow fixes (2026-08-22)', () => {
  test.beforeEach(async ({ page }) => {
    await openFixture(page);
  });

  test.afterEach(async ({ page }) => {
    for (const id of created.splice(0).reverse()) {
      await page.request.delete(`/api/flows/${id}`, { headers: STUDIO });
    }
  });

  test('a single click selects a step and does not open its panel', async ({ page }) => {
    await fitAll(page);
    await tile(page, 'greet').click();

    await expect(tile(page, 'greet')).toHaveClass(/selected/);
    // Selected, and the drawer stayed shut.
    await expect(panel(page)).not.toHaveAttribute('data-open', 'true');
  });

  test('double-click opens the panel, and so does the tile’s pencil', async ({ page }) => {
    await fitAll(page);
    await tile(page, 'greet').dblclick();
    await expect(panel(page)).toHaveAttribute('data-open', 'true');

    await page.getByRole('button', { name: 'Close the step panel' }).click();
    await expect(panel(page)).not.toHaveAttribute('data-open', 'true');

    // The pencil, which is the other way in and has to survive the single-click
    // change — it is on a tile that is already selected.
    await tile(page, 'greet').getByTestId('node-edit').click();
    await expect(panel(page)).toHaveAttribute('data-open', 'true');
  });

  test('a multi-selection draws no bounding square of its own', async ({ page }) => {
    await fitAll(page);
    /* Through the marquee, which is where React Flow draws the box at all —
       and the gesture the report came from. Select mode gives the left button
       to the marquee (`gesturesFor`). */
    await page.getByTestId('canvas-tool-select').click();
    const box = (await pane(page).boundingBox())!;
    await page.mouse.move(box.x + 12, box.y + 12);
    await page.mouse.down();
    await page.mouse.move(box.x + box.width - 12, box.y + box.height - 12, { steps: 14 });
    await page.mouse.up();

    const rect = page.locator('.react-flow__nodesselection-rect');
    await expect(rect).toHaveCount(1); // still there — it is the group drag handle
    // ...but it paints nothing. The per-node ring is the whole affordance.
    const painted = await rect.evaluate((el) => {
      const style = getComputedStyle(el);
      return { border: style.borderStyle, background: style.backgroundColor };
    });
    expect(painted.border).toBe('none');
    expect(['rgba(0, 0, 0, 0)', 'transparent']).toContain(painted.background);
  });

  test('expanding a sub-workflow pushes the steps after it aside', async ({ page }) => {
    await fitAll(page);
    const before = (await tile(page, 'store').boundingBox())!;
    const loopBefore = (await tile(page, 'each_ticket').boundingBox())!;
    // Collapsed, `store` sits just past the loop's tile.
    expect(before.x).toBeGreaterThan(loopBefore.x);

    await expandLoop(page);
    await fitAll(page);

    const frame = (await tile(page, 'each_ticket').boundingBox())!;
    const after = (await tile(page, 'store').boundingBox())!;
    // The whole point: `store` is clear of the frame rather than under it.
    expect(after.x).toBeGreaterThanOrEqual(frame.x + frame.width - 1);
  });

  test('the frame holds its child’s tiles, names and add-after buttons', async ({ page }) => {
    await expandLoop(page);
    await fitAll(page);

    const frame = (await tile(page, 'each_ticket').boundingBox())!;
    const children = page.locator('.react-flow__node[data-id^="sub:each_ticket:"]');
    for (let i = 0; i < (await children.count()); i += 1) {
      const child = children.nth(i);
      // The tile's whole rendered footprint — the name below it and the `+`
      // beside it included, which is what `TILE_BLEED` sizes the frame for.
      const box = (await child.evaluate((el) => {
        const rect = el.getBoundingClientRect();
        let { left, right, bottom } = rect;
        for (const node of el.querySelectorAll('*')) {
          const r = node.getBoundingClientRect();
          if (r.width === 0 && r.height === 0) continue;
          left = Math.min(left, r.left);
          right = Math.max(right, r.right);
          bottom = Math.max(bottom, r.bottom);
        }
        return { left, right, bottom };
      })) as { left: number; right: number; bottom: number };

      expect(box.left, `child ${i} spills left`).toBeGreaterThanOrEqual(frame.x - 1);
      expect(box.right, `child ${i} spills right`).toBeLessThanOrEqual(frame.x + frame.width + 1);
      expect(box.bottom, `child ${i} spills below`).toBeLessThanOrEqual(frame.y + frame.height + 1);
    }
  });

  test('collapsing puts the layout back, and expanding never dirtied it', async ({ page }) => {
    await fitAll(page);
    const before = (await tile(page, 'store').boundingBox())!;
    const save = page.getByRole('button', { name: /^Save/ });
    /* The baseline, not "clean": the editor already has its own reasons to hold
       a draft on load. What this test owns is that *expanding* adds none. */
    const dirtyBefore = await save.isEnabled();

    await expandLoop(page);
    await tile(page, 'each_ticket').getByRole('button', { name: /collapse/i }).click();
    await expect(page.locator('.react-flow__node[data-id^="sub:each_ticket:"]')).toHaveCount(0);
    await fitAll(page);

    const after = (await tile(page, 'store').boundingBox())!;
    expect(Math.abs(after.x - before.x)).toBeLessThan(2);
    expect(Math.abs(after.y - before.y)).toBeLessThan(2);
    // The reflow is display-only, so looking at a child changes nothing saveable.
    expect(await save.isEnabled()).toBe(dirtyBefore);
  });

  test('clicking a child’s steps moves the selection instead of piling it up', async ({ page }) => {
    await expandLoop(page);
    await fitAll(page);

    const first = page.locator('.react-flow__node[data-id="sub:each_ticket:start"]');
    const second = page.locator('.react-flow__node[data-id="sub:each_ticket:shape_1"]');

    await first.click();
    await expect(first).toHaveClass(/selected/);

    await second.click();
    await expect(second).toHaveClass(/selected/);
    // The reported defect: the first one stayed lit and the selection grew.
    await expect(first).not.toHaveClass(/selected/);

    // And a click on bare canvas lets go of everything.
    const at = await blank(page);
    await page.mouse.click(at.x, at.y);
    await expect(page.locator('.react-flow__node.selected')).toHaveCount(0);
  });

  test('hand and select ride the zoom bar, and edit mode is gone', async ({ page }) => {
    await expect(page.getByTestId('canvas-tool-hand')).toHaveAttribute('aria-pressed', 'true');
    await expect(page.getByTestId('canvas-tool-select')).toBeVisible();
    await expect(page.getByTestId('canvas-tool-edit')).toHaveCount(0);

    // In the same cluster as Fit and Focus, not a floating strip of their own.
    const bar = page.getByRole('button', { name: 'Fit' }).locator('xpath=..');
    await expect(bar.getByTestId('canvas-tool-hand')).toHaveCount(1);

    await page.getByTestId('canvas-tool-select').click();
    await expect(page.locator('[data-tool="select"]')).toHaveCount(1);
  });
});
