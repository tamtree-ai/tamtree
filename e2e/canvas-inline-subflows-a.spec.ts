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

/** A child that declares a variable the parent does not — the silent-failure
 *  case `01-architecture.md` §6 names: a panel fed the parent's list looks
 *  entirely correct. */
const CHILD_VARIABLE = 'ticket_id';

function childDefinition(steps: number = CHILD_STEPS) {
  const nodes = [
    {
      id: 'start',
      type: 'tamtree.subworkflow_trigger',
      type_version: 1,
      params: {},
      position: [0, 0],
    },
    ...Array.from({ length: steps - 1 }, (_, i) => ({
      id: `shape_${i + 1}`,
      /* One Code step, because its variables picker is where a flow's variables
         are *visible* — which is what makes the silent-failure case checkable in
         a browser rather than only in a unit test. */
      type: i === 1 ? 'tamtree.code' : 'tamtree.set',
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
    // A chain through the first few, so the child has a real upstream walk.
    connections: [
      { from_node: 'start', from_port: 'main', to_node: 'shape_1', to_port: 'main' },
      { from_node: 'shape_1', from_port: 'main', to_node: 'shape_2', to_port: 'main' },
    ],
    nodes_in_order: nodes.map((node) => node.id),
    variables: [{ name: CHILD_VARIABLE, type: 'string', default: 'abc' }],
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

/**
 * `steps` is the child's size. The default is the 40 the cap test needs; the
 * structural tests pass a small number instead, because at the zoom auto-fit
 * lands a 40-step child on, a port handle paints at about five pixels and a
 * connect drag is aiming at something the user could not hit either.
 */
async function openFixture(page: Page, steps: number = CHILD_STEPS): Promise<void> {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  const stamp = Date.now();
  const child = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `Enrich (inline subflow e2e ${stamp})`, definition: childDefinition(steps) },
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

/** Frame everything, so a gesture is aimed at something on screen. Selecting a
 *  step opens the panel and re-frames the canvas, which can push the rest of a
 *  wide frame out of the viewport. */
async function fitAll(page: Page) {
  await page.getByRole('button', { name: 'Fit' }).click();
  await page.waitForTimeout(350);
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

/**
 * Phase 5 — a child's steps are selected, configured and moved in the parent's
 * canvas. Step 6 of the subproject's verification script.
 *
 * Its own describe because every test here starts by expanding a frame, and
 * because the pinned-origin check is the one the plan flags as silently
 * regressing: it passes trivially if you assert the wrong thing.
 */
test.describe('editing a child in place', () => {
  test.beforeEach(async ({ page }) => {
    await openFixture(page);
    await tile(page, 'each_ticket').getByTestId('subflow-expand').click();
    await expect(page.getByTestId('subflow-group')).toBeVisible();
  });

  test.afterEach(async ({ page }) => {
    for (const id of created.splice(0).reverse()) {
      await page.request.delete(`/api/flows/${id}`, { headers: STUDIO });
    }
  });

  /** A projected child step, by the child's own node id. */
  const childStep = (page: Page, id: string) =>
    page.locator(`.react-flow__node[data-id="sub:each_ticket:${id}"]`);

  /**
   * A node's position in **flow** coordinates, read from the transform React
   * Flow writes on it.
   *
   * Not `boundingBox()`. Screen coordinates move whenever the viewport does,
   * and selecting a step opens the panel, which re-frames the canvas — so a
   * before/after comparison in screen space reports every node as having moved
   * and the assertion becomes noise. This is the number the document actually
   * holds, one transform away.
   */
  async function flowPos(node: ReturnType<typeof childStep>): Promise<{ x: number; y: number }> {
    const transform = await node.evaluate((el) => (el as HTMLElement).style.transform);
    const match = /translate\(\s*(-?[\d.]+)px,\s*(-?[\d.]+)px\)/.exec(transform);
    if (!match) throw new Error(`no translate in ${JSON.stringify(transform)}`);
    return { x: Number(match[1]), y: Number(match[2]) };
  }

  test('selects a child step and opens its own panel, naming the flow it is in', async ({ page }) => {
    await childStep(page, 'shape_2').click();
    const panel = page.locator('aside').last();
    await expect(panel.getByText('shape_2')).toBeVisible();
    // A panel that looks identical whichever document you are editing is how
    // somebody edits the wrong workflow.
    await expect(panel.getByText(/^in .*Enrich/)).toBeVisible();
  });

  test('offers the child’s variables, not the parent’s', async ({ page }) => {
    /* The silent failure `01-architecture.md` §6 names. The parent declares no
       variables at all, so a panel reading the canvas's own definition would
       show "This flow has no variables" — an answer that looks perfectly normal
       and is about the wrong document. */
    await childStep(page, 'shape_2').click();
    const panel = page.locator('aside').last();
    await expect(panel.getByText('shape_2')).toBeVisible();

    /* Variables surface through the code editor's `@` completion, whose source
       is fed the panel's `variables` prop. That prop is the thing under test:
       fed the parent's list it would offer nothing here, because the parent
       declares none — and an empty completion looks exactly like a flow that
       simply has no variables. */
    await panel.locator('.cm-content').first().click();
    await page.keyboard.press('Control+End');
    await page.keyboard.type('\nx = @');
    const tooltip = page.locator('.cm-tooltip-autocomplete');
    await expect(tooltip).toBeVisible();
    await expect(tooltip).toContainText(CHILD_VARIABLE);
  });

  test('refuses "Run from here" on a child step, and says why', async ({ page }) => {
    await childStep(page, 'shape_2').click();
    const panel = page.locator('aside').last();
    const run = panel.getByRole('button', { name: /Run from here/i });
    await expect(run).toBeDisabled();
    // The reason is a visible warning strip above the button, not a tooltip —
    // which is how an author finds out the rule rather than guessing at it.
    await expect(panel.getByText(/Run the workflow that calls it/i)).toBeVisible();
  });

  test('moves a child step, and holds every other one still', async ({ page }) => {
    /* The pinned-origin check. Dragging left past the frame's original leftmost
       node used to make the derived origin *become* that node's position
       mid-drag, so every other step in the frame lurched sideways by the same
       amount. Asserted on the steps nobody touched. */
    const anchor = childStep(page, 'shape_4');
    const before = await flowPos(anchor);

    /* Dragged left and up, which is the direction that used to move everything
       else. How far past the origin a step can actually get is bounded by
       `extent: 'parent'` — a step cannot leave its frame, so through the UI it
       can only reach the frame's own padding. The *unbounded* version of this,
       where a node goes far past the old minimum, is pinned in
       `subflow-projection.test.ts`; what this covers is that the routing and
       the conversion hold up under a real gesture. */
    const target = childStep(page, 'shape_1');
    const from = (await target.boundingBox())!;
    await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
    await page.mouse.down();
    await page.mouse.move(from.x - 60, from.y - 40, { steps: 12 });
    await page.mouse.up();

    const movedTo = (await target.boundingBox())!;
    expect(movedTo.x, 'the dragged step actually moved').toBeLessThan(from.x - 20);

    const after = await flowPos(anchor);
    expect(after.x, 'an untouched step did not move').toBeCloseTo(before.x, 0);
    expect(after.y, 'an untouched step did not move').toBeCloseTo(before.y, 0);
  });

  test('keeps a child step inside its frame', async ({ page }) => {
    // Leaving would be a move between documents, and there is no such gesture.
    const frame = page.getByTestId('subflow-group');
    const target = childStep(page, 'shape_3');
    const from = (await target.boundingBox())!;
    await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
    await page.mouse.down();
    await page.mouse.move(from.x + 1400, from.y + 900, { steps: 12 });
    await page.mouse.up();

    const frameBox = (await frame.boundingBox())!;
    const after = (await target.boundingBox())!;
    expect(after.x + after.width).toBeLessThanOrEqual(frameBox.x + frameBox.width + 2);
    expect(after.y + after.height).toBeLessThanOrEqual(frameBox.y + frameBox.height + 2);
  });

  test('refuses "Move into a loop" for a selection spanning two workflows', async ({ page }) => {
    await tile(page, 'greet').click();
    await childStep(page, 'shape_2').click({ modifiers: ['Meta'] });
    const move = page.getByRole('button', { name: /Move into a loop/i });
    await expect(move).toBeDisabled();
    await expect(move).toHaveAttribute('title', /spans two workflows/i);
  });
});

/**
 * Phase 6 — connecting, deleting and adding inside a frame, and D3's refusals.
 *
 * Step 7 of the subproject's verification script, plus the structural half of
 * step 6. Everything here writes to a document that is *not* the one on the
 * canvas, which is exactly why it is checked in a browser: a unit test can say
 * the reducer produced the right definition, only the real thing can say the
 * gesture reached it.
 */
test.describe('structural editing inside a frame', () => {
  test.beforeEach(async ({ page }) => {
    await openFixture(page, 5);
    await tile(page, 'each_ticket').getByTestId('subflow-expand').click();
    await expect(page.getByTestId('subflow-group')).toBeVisible();
    await fitAll(page);
  });

  test.afterEach(async ({ page }) => {
    for (const id of created.splice(0).reverse()) {
      await page.request.delete(`/api/flows/${id}`, { headers: STUDIO });
    }
  });

  const childStep = (page: Page, id: string) =>
    page.locator(`.react-flow__node[data-id="sub:each_ticket:${id}"]`);
  const childEdges = (page: Page) =>
    page.locator('.react-flow__edge[data-id^="subedge:each_ticket:"]');
  /** A node's source / target port. By role rather than by side: a step with an
   *  error output has two right-hand handles, and `.first()` on a side class
   *  can pick the wrong one. */
  const sourcePort = (node: ReturnType<typeof childStep>) =>
    node.locator('.react-flow__handle.source').first();
  const targetPort = (node: ReturnType<typeof childStep>) =>
    node.locator('.react-flow__handle.target').first();

  /** Drag a connection between two ports. */
  async function connect(page: Page, from: ReturnType<typeof sourcePort>, to: ReturnType<typeof sourcePort>) {
    const a = (await from.boundingBox())!;
    const b = (await to.boundingBox())!;
    await page.mouse.move(a.x + a.width / 2, a.y + a.height / 2);
    await page.mouse.down();
    await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2, { steps: 12 });
    await page.mouse.up();
  }

  test('connects two of a child’s steps', async ({ page }) => {
    const before = await childEdges(page).count();
    // `shape_3` and `shape_4` are unwired in the fixture — only the first three
    // steps are chained.
    await connect(page, sourcePort(childStep(page, 'shape_3')), targetPort(childStep(page, 'shape_4')));
    await expect.poll(() => childEdges(page).count()).toBe(before + 1);
  });

  test('deletes a child step, taking its wiring with it', async ({ page }) => {
    const stepsBefore = await page.locator('.react-flow__node[data-id^="sub:each_ticket:"]').count();
    const edgesBefore = await childEdges(page).count();
    await childStep(page, 'shape_1').click();
    await page.keyboard.press('Backspace');
    await expect
      .poll(() => page.locator('.react-flow__node[data-id^="sub:each_ticket:"]').count())
      .toBe(stepsBefore - 1);
    // `shape_1` sat between `start` and `shape_2`, so both its edges go.
    await expect.poll(() => childEdges(page).count()).toBe(edgesBefore - 2);
  });

  test('refuses a connection that would cross workflows, and says how to cross', async ({ page }) => {
    /* D3. React Flow gives no rejected-connection callback, so the reason rides
       on connect-end — and it has to teach the model, because a bare refusal
       leaves the author with no next move. */
    const before = await childEdges(page).count();
    await connect(
      page,
      tile(page, 'greet').locator('.react-flow__handle.source').first(),
      targetPort(childStep(page, 'shape_4')),
    );

    await expect(page.getByText(/connect through the sub-workflow step/i)).toBeVisible();
    expect(await childEdges(page).count()).toBe(before);
  });

  test('refuses a delete spanning two workflows', async ({ page }) => {
    // A delete that silently applied to half a selection would be worse than
    // one that does nothing.
    const stepsBefore = await page.locator('.react-flow__node').count();
    await tile(page, 'greet').click();
    /* Selecting opens the panel, which both re-frames the canvas and covers its
       right-hand side. Closing the panel is *not* deselecting (T1.1) — the step
       stays lit — so the selection survives and the second step is reachable. */
    await page.getByRole('button', { name: 'Close the step panel' }).click();
    await fitAll(page);
    await childStep(page, 'shape_4').click({ modifiers: ['Meta'] });
    await page.keyboard.press('Backspace');
    await expect(page.getByText(/spans two workflows/i)).toBeVisible();
    expect(await page.locator('.react-flow__node').count()).toBe(stepsBefore);
  });

  test('adds a new step into the child when a child step is selected', async ({ page }) => {
    /* "Add a step" anchors on the selection's *document*: with a child's step
       selected it means add it to that child, beside what you are looking at.
       (The palette-drag route is crew-only on this canvas — a pipeline adds
       through this dialog since T4.3 deleted the node rail.) */
    const before = await page.locator('.react-flow__node[data-id^="sub:each_ticket:"]').count();
    await childStep(page, 'shape_4').click();
    await page.getByRole('button', { name: 'Add step' }).click();
    const dialog = page.getByRole('dialog', { name: 'Add a step' });
    const card = dialog
      .getByRole('button', { name: /^Set Fields/ })
      .filter({ hasNot: page.locator('nav') })
      .first();
    await card.click();
    await expect
      .poll(() => page.locator('.react-flow__node[data-id^="sub:each_ticket:"]').count())
      .toBe(before + 1);
    // And nothing landed in the parent.
    expect(await tile(page, 'greet').count()).toBe(1);
  });
});

/**
 * Phase 7 — one Save press, many documents. Steps 8 and 9 of the verification
 * script.
 *
 * This is the phase that makes phases 5 and 6 mean anything: until it lands,
 * every edit inside a frame is lost on reload. So the assertion that counts is
 * the reload, and the second one is drilling into the child directly and
 * finding the change there — proving it reached that flow's own record rather
 * than being folded into the parent's (which IC1 forbids).
 */
test.describe('saving a child edited in place', () => {
  test.beforeEach(async ({ page }) => {
    await openFixture(page, 5);
    await tile(page, 'each_ticket').getByTestId('subflow-expand').click();
    await expect(page.getByTestId('subflow-group')).toBeVisible();
    await fitAll(page);
  });

  test.afterEach(async ({ page }) => {
    for (const id of created.splice(0).reverse()) {
      await page.request.delete(`/api/flows/${id}`, { headers: STUDIO });
    }
  });

  const childStep = (page: Page, id: string) =>
    page.locator(`.react-flow__node[data-id="sub:each_ticket:${id}"]`);

  /** Drag a child step somewhere new, and report where it ended up. */
  async function nudge(page: Page, id: string): Promise<{ x: number; y: number }> {
    const target = childStep(page, id);
    const from = (await target.boundingBox())!;
    await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
    await page.mouse.down();
    await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2 + 90, { steps: 10 });
    await page.mouse.up();
    const transform = await target.evaluate((el) => (el as HTMLElement).style.transform);
    const match = /translate\(\s*(-?[\d.]+)px,\s*(-?[\d.]+)px\)/.exec(transform)!;
    return { x: Number(match[1]), y: Number(match[2]) };
  }

  test('marks the child dirty, says how many are waiting, and clears on save', async ({ page }) => {
    await expect(page.getByText(/sub-workflows? to save/)).toHaveCount(0);
    await nudge(page, 'shape_2');

    await expect(page.getByTestId('subflow-dirty')).toBeVisible();
    await expect(page.getByText('1 sub-workflow to save')).toBeVisible();

    await page.getByRole('button', { name: 'Save' }).click();
    await expect(page.getByText(/sub-workflows? to save/)).toHaveCount(0);
    await expect(page.getByTestId('subflow-dirty')).toHaveCount(0);
  });

  test('keeps the edit through a collapse, and marks the collapsed tile', async ({ page }) => {
    /* Collapsing is a *view* action and must never discard edits — and with the
       frame shut there is nowhere else on screen for them to show, which is
       what the tile's dot is for. */
    await nudge(page, 'shape_2');
    /* Dragging selects, which opens the panel over the frame's right-hand
       side — where its collapse control is. Closing the panel is not
       deselecting (T1.1), so nothing about the edit changes. */
    await page.getByRole('button', { name: 'Close the step panel' }).click();
    await page.getByTestId('subflow-group').getByRole('button', { name: /^Collapse/ }).click();
    await expect(page.getByTestId('subflow-group')).toHaveCount(0);

    await expect(tile(page, 'each_ticket').getByTestId('child-dirty')).toBeVisible();
    await expect(page.getByText('1 sub-workflow to save')).toBeVisible();
  });

  test('persists the child through its own record, surviving a reload', async ({ page }) => {
    const moved = await nudge(page, 'shape_2');
    await page.getByRole('button', { name: 'Save' }).click();
    await expect(page.getByText(/sub-workflows? to save/)).toHaveCount(0);

    await page.reload();
    /* No need to expand again: expansion is remembered per flow
       (`subflow-expansion.ts`), so the frame comes back open — which is itself
       the behaviour that module promises. */
    await expect(page.getByTestId('subflow-group')).toBeVisible();
    const after = await childStep(page, 'shape_2').evaluate(
      (el) => (el as HTMLElement).style.transform,
    );
    const match = /translate\(\s*(-?[\d.]+)px,\s*(-?[\d.]+)px\)/.exec(after)!;
    expect(Number(match[2])).toBeCloseTo(moved.y, 0);

    /* And it is in the *child's* own record, not folded into the parent's —
       which IC1 forbids and which a reload of the parent alone could not tell
       apart. Read straight from the API. */
    const childId = created[0];
    const record = await (await page.request.get(`/api/flows/${childId}`)).json();
    const step = record.definition.nodes.find((n: { id: string }) => n.id === 'shape_2');
    expect(step.position[1]).not.toBe(0);
    const parent = await (await page.request.get(`/api/flows/${created[1]}`)).json();
    expect(parent.definition.nodes.map((n: { id: string }) => n.id)).not.toContain('shape_2');
  });
});
