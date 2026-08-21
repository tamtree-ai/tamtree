/**
 * Batch A of the canvas-inline-subflows subproject, in a real browser.
 *
 * Covers steps 1–5 of the subproject's verification script: the click-hold pan
 * and the three pointer modes (phase 1), double-click opening a panel and the
 * pencil / inline rename (phase 2), and the raised sub-workflow cap with its
 * auto-fit (phase 3).
 *
 * Every one of these is a question only a browser can answer. jsdom computes no
 * styles, so it cannot say the cursor is a hand; it runs no pan, so it cannot
 * say the viewport moved; and it measures nothing, so it cannot say a 40-step
 * child actually fitted into view instead of overflowing it.
 *
 * Builds its own fixture — a parent carrying a loop *and* a sub-workflow step,
 * both pointing at a child of 40 steps, which is well past the old cap of 12.
 * Stamped with `Date.now()` so it stays idempotent against the persistent dev
 * DB. Drives a running dev stack; nothing runs here.
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOT_DIR = process.env.SHOT_DIR;
const STUDIO = { 'X-Tamtree-Client': 'studio' };

/** 40 steps — past the old 12-node cap by a wide margin, and roughly the size
 *  the subproject named as the case that must stop being refused. */
const CHILD_STEPS = 40;

function childDefinition() {
  const nodes = [
    {
      id: 'start',
      type: 'tamtree.subworkflow_trigger',
      type_version: 1,
      params: {},
      position: [0, 0],
    },
    ...Array.from({ length: CHILD_STEPS - 1 }, (_, i) => ({
      id: `shape_${i + 1}`,
      type: 'tamtree.set',
      type_version: 1,
      params: {},
      // A grid, so the child has real span in both axes rather than one long row.
      position: [220 * (1 + (i % 8)), 160 * Math.floor(i / 8)],
    })),
  ];
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes,
    connections: [],
    nodes_in_order: nodes.map((node) => node.id),
  };
}

function parentDefinition(childId: string) {
  const nodes = [
    { id: 'trigger_1', type: 'tamtree.manual_trigger', type_version: 1, params: {}, position: [0, 0] },
    { id: 'greet', type: 'tamtree.set', type_version: 1, params: {}, position: [260, 0] },
    { id: 'each_ticket', type: 'tamtree.loop', type_version: 1, params: { flow_id: childId }, position: [520, 0] },
    { id: 'run_child', type: 'tamtree.subworkflow', type_version: 1, params: { flow_id: childId }, position: [780, 0] },
  ];
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes,
    connections: [
      { from_node: 'trigger_1', from_port: 'main', to_node: 'greet', to_port: 'main' },
    ],
    nodes_in_order: nodes.map((node) => node.id),
  };
}

/* Every flow this file creates, so it can take them away again. The dev DB is
   persistent and shared: a spec that creates two flows per test and leaves them
   behind buries the *seeded* gallery flows other specs open by name off the
   first page of `/flows`, and those specs then fail for a reason that has
   nothing to do with them. Cleaning up is part of writing one. */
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
    data: { name: `Enrich (inline subflow e2e ${stamp})`, definition: childDefinition() },
  });
  expect(child.status(), await child.text()).toBe(201);
  const childId = (await child.json()).id as string;
  created.push(childId);

  const parent = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `Parent (inline subflow e2e ${stamp})`, definition: parentDefinition(childId) },
  });
  expect(parent.status(), await parent.text()).toBe(201);

  const parentId = (await parent.json()).id as string;
  created.push(parentId);

  await page.goto(`/flows/${parentId}/edit`);
  await expect(page.locator('.react-flow__node')).toHaveCount(4);
}

/** The tile for a step. By React Flow's own `data-id` rather than by the name
 *  printed under it: a tile's text runs name + trigger dot + subtitle + tags,
 *  so a text filter is both fragile and — after an inline rename — a moving
 *  target. `data-id` *is* the step id, which is also its name. */
const tile = (page: Page, id: string) => page.locator(`.react-flow__node[data-id="${id}"]`);

const pane = (page: Page) => page.locator('.react-flow__pane');
const viewport = (page: Page) => page.locator('.react-flow__viewport');
const cursor = (page: Page) => pane(page).evaluate((el) => getComputedStyle(el).cursor);
const transform = (page: Page) => viewport(page).evaluate((el) => getComputedStyle(el).transform);

/** A blank spot on the pane: bottom-centre, clear of every floating cluster
 *  (undo/redo and the mode toolbar top-left, the minimap bottom-right, the
 *  attribution bottom-left). */
async function blank(page: Page): Promise<{ x: number; y: number }> {
  const box = (await pane(page).boundingBox())!;
  return { x: box.x + box.width / 2, y: box.y + box.height - 60 };
}

test.describe('canvas-inline-subflows batch A', () => {
  test.beforeEach(async ({ page }) => {
    await openFixture(page);
  });

  test.afterEach(async ({ page }) => {
    // The parent first: it references the child, and the two are only
    // independently deletable in that order.
    for (const id of created.splice(0).reverse()) {
      await page.request.delete(`/api/flows/${id}`, { headers: STUDIO });
    }
  });

  /* Step 1. The 2026-08-05 "no hand tool" decision, reversed and confirmed. */
  test('a plain left-drag pans, and the cursor says so before you try', async ({ page }) => {
    expect(await cursor(page)).toBe('grab');

    const at = await blank(page);
    const before = await transform(page);
    await page.mouse.move(at.x, at.y);
    await page.mouse.down();
    await page.mouse.move(at.x + 140, at.y - 110, { steps: 10 });
    await expect.poll(() => cursor(page)).toBe('grabbing');
    await page.mouse.up();
    await expect.poll(() => transform(page)).not.toBe(before);
    await expect.poll(() => cursor(page)).toBe('grab');
  });

  /* Step 1's other half — the deselect the old decision was protecting. */
  test('a plain click on blank canvas still deselects', async ({ page }) => {
    await tile(page, 'greet').click();
    await expect(page.getByRole('button', { name: 'Focus' })).toBeEnabled();
    const at = await blank(page);
    await page.mouse.click(at.x, at.y);
    await expect(page.getByRole('button', { name: 'Focus' })).toBeDisabled();
  });

  /* Step 2. The modes, by key and by button. */
  test('V draws a marquee, H pans again, and space overrides both', async ({ page }) => {
    await expect(page.getByTestId('canvas-tool-hand')).toHaveAttribute('aria-pressed', 'true');

    await page.keyboard.press('KeyV');
    await expect(page.getByTestId('canvas-tool-select')).toHaveAttribute('aria-pressed', 'true');
    await expect.poll(() => cursor(page)).toBe('crosshair');

    // Select buys the marquee with the pan: the same drag that panned above now
    // draws a box and leaves the viewport where it was.
    const at = await blank(page);
    const parked = await transform(page);
    await page.mouse.move(at.x, at.y);
    await page.mouse.down();
    await page.mouse.move(at.x - 260, at.y - 220, { steps: 10 });
    await expect(page.locator('.react-flow__selection')).toBeVisible();
    await page.mouse.up();
    expect(await transform(page)).toBe(parked);

    await page.keyboard.press('KeyH');
    await expect(page.getByTestId('canvas-tool-hand')).toHaveAttribute('aria-pressed', 'true');
    await expect.poll(() => cursor(page)).toBe('grab');

    // Edit rests on the pointer, and space-hold still arms panning inside it.
    await page.getByTestId('canvas-tool-edit').click();
    await expect.poll(() => cursor(page)).toBe('default');
    await page.keyboard.down('Space');
    await expect.poll(() => cursor(page)).toBe('grab');
    await page.keyboard.up('Space');
    await expect.poll(() => cursor(page)).toBe('default');
  });

  /* Step 3. The cap, and the auto-fit that makes raising it usable. */
  test('a 40-step child expands with no refusal, and fits into view', async ({ page }) => {
    // The old cap refused this at 12 with "too big to preview".
    await expect(page.getByText(/too big to/)).toHaveCount(0);

    await tile(page, 'each_ticket').getByTestId('subflow-expand').click();
    const frame = page.getByTestId('subflow-group');
    await expect(frame).toBeVisible();
    await expect(page.getByText(/too big to/)).toHaveCount(0);
    // Every one of the child's steps is projected, not a truncated preview.
    await expect
      .poll(() => page.locator('.react-flow__node[data-id^="sub:each_ticket:"]').count())
      .toBe(CHILD_STEPS);

    /* Auto-fit. This is the assertion that caught the fit racing React Flow's
       measurement: the frame was fitted while the store still held the
       collapsed tile's 60×60, so it opened at zoom ~0.98 and hung 500px off
       the canvas — intermittently, which is why "the frame appeared" is not
       enough of a check. Both axes, and inside the pane rather than merely
       overlapping it. */
    const paneBox = (await pane(page).boundingBox())!;
    const frameBox = (await frame.boundingBox())!;
    expect(frameBox.width, 'the frame is not wider than the canvas').toBeLessThanOrEqual(paneBox.width);
    expect(frameBox.height, 'the frame is not taller than the canvas').toBeLessThanOrEqual(paneBox.height);
    expect(frameBox.x, 'the frame does not start left of the canvas').toBeGreaterThanOrEqual(paneBox.x - 1);
    expect(frameBox.y, 'the frame does not start above the canvas').toBeGreaterThanOrEqual(paneBox.y - 1);
    expect(frameBox.x + frameBox.width, 'the frame ends inside the canvas').toBeLessThanOrEqual(
      paneBox.x + paneBox.width + 1,
    );
    expect(frameBox.y + frameBox.height, 'the frame ends inside the canvas').toBeLessThanOrEqual(
      paneBox.y + paneBox.height + 1,
    );

    if (SHOT_DIR) await page.screenshot({ path: `${SHOT_DIR}/expanded-40-step-child.png` });
  });

  /* Step 4. D6 — double-click opens a panel everywhere, the loop included. */
  test('double-click opens the step’s own panel, on a loop step too', async ({ page }) => {
    await tile(page, 'greet').dblclick();
    const panel = page.locator('aside').last();
    await expect(panel.getByText('greet')).toBeVisible();

    // The case D6 called out: it used to expand instead.
    await tile(page, 'each_ticket').dblclick();
    await expect(panel.getByText('each_ticket')).toBeVisible();
    await expect(page.getByTestId('subflow-group')).toHaveCount(0);

    // And the pill still expands, so nothing was hidden by the change.
    await tile(page, 'each_ticket').getByTestId('subflow-expand').click();
    await expect(page.getByTestId('subflow-group')).toBeVisible();
  });

  /* Step 5. The pencil, and edit mode's inline rename. */
  test('the pencil opens the panel; edit mode renames in place', async ({ page }) => {
    const greet = tile(page, 'greet');
    await greet.hover();
    const pencil = greet.getByTestId('node-edit');
    await expect(pencil).toBeVisible();
    await pencil.click();
    await expect(page.locator('aside').last().getByText('greet')).toBeVisible();

    await page.getByTestId('canvas-tool-edit').click();
    await greet.getByText('greet', { exact: true }).click();
    const field = page.getByLabel('Rename greet');
    await expect(field).toBeFocused();
    await field.fill('say_hello');
    await field.press('Enter');
    await expect(tile(page, 'say_hello')).toBeVisible();

    // Escape cancels without clearing the selection — the thing that would make
    // cancelling cost more than the rename it cancels.
    const renamed = tile(page, 'say_hello');
    await renamed.click();
    await expect(page.getByRole('button', { name: 'Focus' })).toBeEnabled();
    await renamed.getByText('say_hello', { exact: true }).click();
    const second = page.getByLabel('Rename say_hello');
    await second.fill('discard_me');
    await second.press('Escape');
    await expect(page.getByLabel('Rename say_hello')).toHaveCount(0);
    await expect(tile(page, 'say_hello')).toBeVisible();
    await expect(page.getByRole('button', { name: 'Focus' })).toBeEnabled();
  });

  /* D7 by eye is a human's job, but "it is drawn at all" is not. */
  test('a child-flow step wears the layered frame; a plain step does not', async ({ page }) => {
    await expect(tile(page, 'each_ticket').getByTestId('child-flow-stack')).toBeVisible();
    await expect(tile(page, 'run_child').getByTestId('child-flow-stack')).toBeVisible();
    await expect(tile(page, 'greet').getByTestId('child-flow-stack')).toHaveCount(0);

    await tile(page, 'each_ticket').getByTestId('subflow-expand').click();
    await expect(page.getByTestId('subflow-frame-stack')).toBeAttached();
  });
});
