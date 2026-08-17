/**
 * B3/B4/B5 — what the Composer says a turn is about, what it offers to do, and
 * what is left of it when the dock is collapsed.
 *
 * What only a browser can answer here:
 *
 * - **The chips follow a real canvas selection.** The mirroring rule is stated
 *   over `selectedId`, and the only honest source of that is a click on a tile
 *   that React Flow laid out. jsdom can be told a step is selected; it cannot
 *   be made to select one.
 * - **What the request actually carries.** The claim of B3 is about the wire,
 *   so the assertion is on the posted body — captured from the route, not from
 *   a callback the panel happens to call.
 * - **The starters are read off the flow that is open.** `starterGroups` is
 *   unit-tested against definitions; that the panel feeds it the *canvas draft*
 *   rather than a stale copy is a claim about the running editor.
 * - **The collapsed rail is a track, and its label is rotated.** Both are
 *   geometry: 52px of grid column and a `writing-mode` that makes the label
 *   taller than it is wide.
 *
 * The composer endpoints are stubbed for the same reason as
 * `composer-propose.spec.ts` — a real turn needs a profile, a worker and a
 * model that answers with the graph the spec asserts on, none of which is what
 * these tasks are about.
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const CSRF = { 'X-Tamtree-Client': 'studio' };
const TURN_ID = 'turn-e2e-ctx';

const SETTINGS = {
  retry_on_fail: false,
  max_retries: 3,
  on_error: 'stop',
  timeout_s: null,
};

function step(id: string, type: string, params: Record<string, unknown>, x: number, y: number) {
  return {
    id,
    type,
    type_version: 1,
    params,
    position: [x, y],
    settings: SETTINGS,
    credentials: {},
  };
}

/** Three steps with ids worth reading: a step's name in this editor *is* its
 *  id, which is what the chips say. */
const DEFINITION = {
  api_version: 'tamtree.dev/v1',
  flow_type: 'pipeline',
  nodes: [
    step('trigger', 'tamtree.manual_trigger', {}, 40, 160),
    step('shape', 'tamtree.set', { fields: {} }, 280, 160),
    step('after', 'tamtree.noop', {}, 520, 160),
  ],
  connections: [
    { from_node: 'trigger', from_port: 'main', to_node: 'shape', to_port: 'main' },
    { from_node: 'shape', from_port: 'main', to_node: 'after', to_port: 'main' },
  ],
  nodes_in_order: ['trigger', 'shape', 'after'],
};

const tile = (page: Page, id: string) => page.locator(`.react-flow__node[data-id="${id}"]`);
const chip = (page: Page, id: string) => page.locator(`[data-testid="context-chip"][data-node-id="${id}"]`);

interface Posted {
  content: string;
  context_node_ids?: string[];
}

/** Routes the two composer endpoints and hands back the last posted body.
 *
 *  `holdStream` keeps the turn in flight: the panel treats an open stream as a
 *  running turn, which is the state B5's pulsing dot exists for and the only
 *  way to see it without a worker. */
async function stubComposer(page: Page, options: { holdStream?: boolean } = {}) {
  const posted: { last: Posted | null } = { last: null };

  await page.route('**/api/models', async (route) => {
    if (route.request().method() !== 'GET') return route.fallback();
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ items: [{ id: 'p1', name: 'Stub', is_default: true }] }),
    });
  });
  await page.route('**/composer/message', (route) => {
    posted.last = route.request().postDataJSON() as Posted;
    return route.fulfill({
      status: 202,
      contentType: 'application/json',
      body: JSON.stringify({ turn_id: TURN_ID }),
    });
  });
  await page.route('**/composer/turns/*/stream*', async (route) => {
    if (options.holdStream) {
      // Never terminates within the test: the turn stays in flight.
      await new Promise((resolve) => setTimeout(resolve, 20_000));
    }
    await route.fulfill({
      status: 200,
      headers: { 'content-type': 'text/event-stream', 'cache-control': 'no-cache' },
      body:
        'event: run_complete\ndata: {"event":"run_complete","status":"succeeded"}\n\n',
    });
  });
  return posted;
}

async function openFlow(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  const flowId = page.url().match(/flows\/([^/]+)\/edit/)![1];

  const put = await page.request.put(`/api/flows/${flowId}`, {
    headers: CSRF,
    data: { definition: DEFINITION },
  });
  expect(put.ok(), await put.text()).toBeTruthy();
  await page.reload();
  await expect(tile(page, 'shape')).toBeVisible();
  return flowId;
}

/** Deselect by clicking the canvas background.
 *
 *  This used to be load-bearing: selecting a step handed the dock's cell to the
 *  step inspector, so *not selecting* was the only way to see the Composer at
 *  all. E7 gave the Composer its own column and that is no longer true — the
 *  call stays because these tests are about what a turn carries and a known
 *  starting state is worth the two lines, not because the panel needs it.
 *  `the Composer stays open while a step is configured` pins the new rule. */
async function deselect(page: Page) {
  await page.locator('.react-flow__pane').click({ position: { x: 30, y: 340 } });
  await expect(page.getByPlaceholder('Describe a change…')).toBeVisible();
}

async function send(page: Page, text = 'retry this twice') {
  await deselect(page);
  const input = page.getByPlaceholder('Describe a change…');
  await input.fill(text);
  await page.locator('aside').filter({ has: input }).getByRole('button', { name: 'Send' }).click();
}

test('the chips say what the turn is about, and that is what is sent', async ({ page }) => {
  const posted = await stubComposer(page);
  await openFlow(page);

  // -- 1. the default is the whole flow, said out loud --------------------
  await expect(page.getByTestId('composer-context')).toHaveText(/Whole flow/);

  // -- 2. selecting a step on the canvas names it, and the chip outlives the
  //        selection — which is the only way it can ever be seen -----------
  await tile(page, 'shape').click();
  await deselect(page);
  await expect(chip(page, 'shape')).toHaveText(/shape/);

  // -- 3. and it is what the request carries ------------------------------
  await send(page);
  await expect.poll(() => posted.last?.context_node_ids).toEqual(['shape']);
});

test('removing the chip takes the selected step off the turn', async ({ page }) => {
  const posted = await stubComposer(page);
  await openFlow(page);

  await tile(page, 'shape').click();
  await deselect(page);
  await page.getByRole('button', { name: 'Remove shape from context' }).click();
  await expect(page.getByTestId('composer-context')).toHaveText(/Whole flow/);

  await send(page);
  // The whole point of B3: the step is still the selected one on the canvas and
  // it is no longer steering the turn.
  await expect.poll(() => posted.last?.context_node_ids).toEqual([]);
});

test('the picker adds a second step, in execution order', async ({ page }) => {
  const posted = await stubComposer(page);
  await openFlow(page);

  await tile(page, 'after').click();
  await deselect(page);
  await page.getByRole('button', { name: /Add context/ }).click();
  await page.getByRole('option', { name: /shape/ }).click();

  const row = page.getByTestId('composer-context');
  await expect(row.getByTestId('context-chip')).toHaveCount(2);
  await send(page);
  // Execution order, not the order they were picked — a row that reorders
  // itself as you add to it is a row you have to re-read.
  await expect.poll(() => posted.last?.context_node_ids).toEqual(['shape', 'after']);
});

test('the starters are about the flow that is open', async ({ page }) => {
  await stubComposer(page);
  await openFlow(page);

  // A flow with real steps: generation is not offered over it, and the two
  // groups that can say something true about it are.
  await expect(page.getByText('Change this flow')).toBeVisible();
  await expect(page.getByText('Understand it')).toBeVisible();
  await expect(page.getByText('Start something')).toHaveCount(0);

  // Nothing in this flow handles failure, so that is the first thing offered.
  await expect(
    page.getByRole('button', { name: /Add error handling/ }),
  ).toBeVisible();
});

test('the Composer stays open while a step is configured, on the left (E7)', async ({ page }) => {
  await stubComposer(page);
  const flowId = await openFlow(page);
  expect(flowId).toBeTruthy();

  const dock = page.getByTestId('editor-dock');
  await expect(dock).toBeVisible();

  // The move itself: selecting a step used to close this panel, which is what
  // made "aim a chip at a step, then read that step's fields while you describe
  // the change" unreachable. Both are on screen now.
  await tile(page, 'shape').click();
  const panel = page.getByTestId('inspector-panel');
  await expect(panel).toHaveAttribute('data-open', 'true');
  await expect(dock).toBeVisible();
  await expect(page.getByPlaceholder('Describe a change…')).toBeVisible();

  // ...and the chip still names the step whose fields are open beside it,
  // which is the pairing B3 could only ever half-deliver before.
  await expect(chip(page, 'shape')).toHaveText(/shape/);

  // Left of everything, and not overlapping the panel it now coexists with.
  // Geometry is the whole claim, so it is asserted here and nowhere else —
  // jsdom computes no layout and would pass on a dock stacked on the canvas.
  const dockBox = (await dock.boundingBox())!;
  const canvasBox = (await page.locator('.react-flow__pane').boundingBox())!;
  const panelBox = (await panel.boundingBox())!;
  expect(dockBox.x).toBeLessThan(canvasBox.x);
  expect(dockBox.x + dockBox.width).toBeLessThanOrEqual(Math.round(canvasBox.x) + 1);
  expect(dockBox.x + dockBox.width).toBeLessThan(panelBox.x);
});

test('the collapsed rail keeps its column and says a turn is running', async ({ page }) => {
  await stubComposer(page, { holdStream: true });
  await openFlow(page);

  await send(page, 'take your time');
  await expect(page.getByTestId('composer-context')).toBeVisible();

  // ⌘\ — bound at the document, and the reason B5 folds into this dock rather
  // than adding a second collapse.
  await page.keyboard.press('ControlOrMeta+\\');
  const rail = page.getByTestId('editor-dock-rail');
  await expect(rail).toBeVisible();

  // A track, not zero: the canvas must not jump when the panel comes back.
  const box = (await rail.boundingBox())!;
  expect(Math.round(box.width)).toBe(52);

  // The label is rotated — taller than it is wide is the whole of what
  // `writing-mode: vertical-rl` buys, and it is not a thing jsdom computes.
  const label = rail.getByText('Working…');
  const labelBox = (await label.boundingBox())!;
  expect(labelBox.height).toBeGreaterThan(labelBox.width);

  // The state the rail exists for: collapsed for room, turn still in flight.
  await expect(page.getByTestId('rail-turn-dot')).not.toHaveClass(/invisible/);
});
