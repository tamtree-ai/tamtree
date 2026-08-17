/**
 * B1/B2 — a composer turn proposes, the canvas draws it, the user decides.
 *
 * What only a browser can answer here:
 *
 * - **A ghost is on the canvas and not in the document.** The proposal's steps
 *   are React Flow nodes that never enter `nodes` state, so they have no
 *   position, no size and no existence at all until something lays them out.
 *   That they render, at the position the turn chose, beside the real tiles, is
 *   layout — jsdom has none.
 * - **The document is untouched while they are up.** Asserted against the
 *   server's own copy, not against a callback: the whole claim of B1 is that
 *   nothing was saved, and the only witness that cannot be fooled is `GET`.
 * - **Apply turns the ghost into the step.** The same id, now real, tagged
 *   `✦ Added` — the proof that what was approved is what landed.
 * - **A change row points at the canvas** (B2): hovering dims everything it
 *   does not name, clicking selects the step and opens its inspector. Both are
 *   claims about opacity and about which panel is on screen.
 *
 * ## The turn is stubbed, and it has to be
 *
 * A real turn needs a model profile, a worker on `tamtree-system`, and a model
 * that happens to answer with the graph this spec asserts on. None of those is
 * what B1 is about. So the two endpoints the panel talks to are routed here —
 * the 202 and the SSE stream — and everything downstream of `composer_done` is
 * the real thing: the real derivation, the real overlay, the real canvas.
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const CSRF = { 'X-Tamtree-Client': 'studio' };
const TURN_ID = 'turn-e2e-1';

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

/** Two steps: the one the proposal edits, and the trigger it hangs off. */
const DEFINITION = {
  api_version: 'tamtree.dev/v1',
  flow_type: 'pipeline',
  nodes: [
    step('trigger', 'tamtree.manual_trigger', {}, 40, 160),
    step('shape', 'tamtree.set', { fields: {} }, 280, 160),
  ],
  connections: [{ from_node: 'trigger', from_port: 'main', to_node: 'shape', to_port: 'main' }],
  nodes_in_order: ['trigger', 'shape'],
};

/** What the turn "produces": one new step, one new connection, and one param
 *  changed on a step that is already there — the three marks the canvas has to
 *  draw differently (ghost, dashed edge, outlined tile). */
const COMPOSED = {
  ...DEFINITION,
  nodes: [
    DEFINITION.nodes[0],
    step('shape', 'tamtree.set', { fields: { ok: '1' } }, 280, 160),
    step('notify', 'tamtree.noop', {}, 520, 160),
  ],
  connections: [
    ...DEFINITION.connections,
    { from_node: 'shape', from_port: 'main', to_node: 'notify', to_port: 'main' },
  ],
  nodes_in_order: ['trigger', 'shape', 'notify'],
};

const sse = (events: { event: string; data: unknown }[]) =>
  events.map((e) => `event: ${e.event}\ndata: ${JSON.stringify(e.data)}\n\n`).join('');

const tile = (page: Page, id: string) => page.locator(`.react-flow__node[data-id="${id}"]`);

async function stubComposer(page: Page) {
  // A profile has to exist or the panel refuses to send at all.
  await page.route('**/api/models', async (route) => {
    if (route.request().method() !== 'GET') return route.fallback();
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ items: [{ id: 'p1', name: 'Stub', is_default: true }] }),
    });
  });
  await page.route('**/composer/message', (route) =>
    route.fulfill({
      status: 202,
      contentType: 'application/json',
      body: JSON.stringify({ turn_id: TURN_ID }),
    }),
  );
  await page.route('**/composer/turns/*/stream*', (route) =>
    route.fulfill({
      status: 200,
      headers: { 'content-type': 'text/event-stream', 'cache-control': 'no-cache' },
      body: sse([
        {
          event: 'flow_edit',
          data: {
            event: 'flow_edit',
            op: 'add_node',
            node_id: 'notify',
            summary: 'Added "No Operation" as notify',
            detail: {},
            revision: 1,
          },
        },
        {
          event: 'composer_done',
          data: {
            event: 'composer_done',
            status: 'applied',
            definition: COMPOSED,
            open_items: [],
            revision: 3,
          },
        },
        { event: 'run_complete', data: { event: 'run_complete', status: 'succeeded' } },
      ]),
    }),
  );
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

async function runTurn(page: Page) {
  const input = page.getByPlaceholder('Describe a change…');
  await input.fill('tell the team when this runs');
  await page
    .locator('aside')
    .filter({ has: input })
    .getByRole('button', { name: 'Send' })
    .click();
  await expect(page.getByTestId('propose-bar')).toBeVisible();
}

/** The saved definition, as the server has it.
 *
 *  The editor does not autosave — `FlowEditorPage` keeps the draft in a ref and
 *  the Save button is what writes it. That makes this a *stronger* witness than
 *  it would otherwise be: pressing Save while a proposal is up and getting the
 *  old graph back is the document proving, through the app's own save path,
 *  that the ghosts were never in it. */
async function saveAndRead(page: Page, flowId: string): Promise<string[]> {
  // Awaited on the PUT itself: the button flips back to "Save" the moment the
  // mutation settles, which is a frame the GET can beat.
  await Promise.all([
    page.waitForResponse(
      (response) =>
        response.url().includes(`/api/flows/${flowId}`) && response.request().method() === 'PUT',
    ),
    page.getByRole('button', { name: 'Save' }).click(),
  ]);
  const res = await page.request.get(`/api/flows/${flowId}`, { headers: CSRF });
  const body = (await res.json()) as { definition: { nodes: { id: string }[] } };
  return body.definition.nodes.map((node) => node.id);
}

test('a turn is drawn as ghosts and changes nothing until Apply', async ({ page }) => {
  await stubComposer(page);
  const flowId = await openFlow(page);
  await runTurn(page);

  // -- 1. the bar counts what the card lists -------------------------------
  await expect(page.getByTestId('propose-bar')).toContainText('3 changes proposed');
  await expect(page.getByTestId('change-row')).toHaveCount(3);

  // -- 2. the ghost is on the canvas, laid out beside the real tiles --------
  const ghost = tile(page, 'notify');
  await expect(ghost).toBeVisible();
  await expect(ghost.locator('[data-proposed="added"]')).toBeVisible();
  await expect(ghost.getByText('✦ Proposed')).toBeVisible();
  const ghostBox = (await ghost.boundingBox())!;
  const shapeBox = (await tile(page, 'shape').boundingBox())!;
  expect(ghostBox.x).toBeGreaterThan(shapeBox.x);

  // The edited step is marked without losing its own tile.
  await expect(tile(page, 'shape').locator('[data-proposed="edited"]')).toBeVisible();

  // -- 3. and the document is untouched, through the app's own save path ---
  expect(await saveAndRead(page, flowId)).toEqual(['trigger', 'shape']);

  // -- 4. Apply: the ghost becomes the step, and says so -------------------
  await page.getByRole('button', { name: 'Apply to canvas' }).click();
  await expect(page.getByTestId('propose-bar')).toHaveCount(0);
  await expect(tile(page, 'notify').getByText('✦ Added')).toBeVisible();
  expect(await saveAndRead(page, flowId)).toEqual(['trigger', 'shape', 'notify']);

  // One undo entry for the whole turn — the guarantee B1 had to keep. Pressed
  // on the applied card's own Undo, which is B1's affordance for it and drives
  // the same stack ⌘Z does. (The toolbar has an Undo too; that is why this one
  // is scoped rather than found by name.)
  await page.getByTestId('composer-proposal').getByRole('button', { name: 'Undo' }).click();
  await expect(tile(page, 'notify')).toHaveCount(0);
  expect(await saveAndRead(page, flowId)).toEqual(['trigger', 'shape']);
});

test('Discard leaves the canvas exactly as it was, and stays offerable', async ({ page }) => {
  await stubComposer(page);
  const flowId = await openFlow(page);
  await runTurn(page);

  await page.getByRole('button', { name: 'Discard' }).click();
  await expect(page.getByTestId('propose-bar')).toHaveCount(0);
  await expect(tile(page, 'notify')).toHaveCount(0);
  expect(await saveAndRead(page, flowId)).toEqual(['trigger', 'shape']);

  // Discarding is a decision, not a delete.
  await expect(page.getByTestId('composer-proposal')).toHaveAttribute('data-status', 'discarded');
  await page.getByRole('button', { name: 'Apply after all' }).click();
  await expect(tile(page, 'notify')).toBeVisible();
  expect(await saveAndRead(page, flowId)).toEqual(['trigger', 'shape', 'notify']);
});

test('B2: a change row lights the canvas, and clicking one lands on the step', async ({ page }) => {
  await stubComposer(page);
  await openFlow(page);
  await runTurn(page);

  // `tamtree.set` declares no `name` param, so the row is titled by the
  // manifest's display name — which is the fallback B1 had to add.
  const editRow = page.getByTestId('change-row').filter({ hasText: 'Edit Set Fields' });
  await expect(editRow).toHaveCount(1);

  // -- hover: everything the row does not name recedes ---------------------
  const trigger = tile(page, 'trigger');
  const opacity = () =>
    trigger.locator('> div').first().evaluate((el) => getComputedStyle(el).opacity);
  const restingOpacity = await opacity();
  await editRow.hover();
  await expect.poll(opacity).not.toBe(restingOpacity);
  // The step it *is* about keeps full strength.
  await expect(
    tile(page, 'shape').locator('> div').first(),
  ).toHaveCSS('opacity', '1');

  // -- click: the inspector opens on that step, with the before/after ------
  await editRow.click();
  await expect(page.getByTestId('proposed-edit')).toBeVisible();
  await expect(page.getByText('The Composer would change this step')).toBeVisible();
  await expect(page.getByTestId('proposed-edit')).toContainText('fields');
});
