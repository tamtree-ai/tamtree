/**
 * E1–E2 (+ A6, D4) — what a run does to the canvas.
 *
 * What only a browser can answer here: whether the states `run-graph.ts` derives
 * from fixtures are the states a *real* run produces. The whole thing rests on
 * S2's `ports` reaching the client with a measured zero on the branch the flow
 * did not take — and "a measured zero" is precisely the kind of claim a unit
 * test cannot check, because the fixture is the thing under test.
 *
 * The flow is built through the API rather than the picker: five steps and four
 * connections through the step dialog is a hundred lines of UI driving to reach
 * the point where the actual subject starts.
 */

import { expect, test, type Page } from '@playwright/test';
import { runDraft } from './run-draft';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const CSRF = { 'X-Tamtree-Client': 'studio' };

/** `DEFAULT_NODE_SETTINGS`, verbatim — the server rejects extra keys. */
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

/**
 * `trigger → seed → gate`, and the gate always routes true.
 *
 *      seed ─▶ gate ─true──▶ taken ──▶ after
 *                  └─false─▶ dropped
 *
 * `dropped` never runs, and `after` does — which is what makes this graph worth
 * driving: `dropped` must come out `skipped` while `after` (fed by the branch
 * that *was* taken) must not, and a join is the case a naive "any dead feed
 * kills the node" rule gets wrong.
 */
const DEFINITION = {
  api_version: 'tamtree.dev/v1',
  flow_type: 'pipeline',
  nodes: [
    step('trigger', 'tamtree.manual_trigger', {}, 40, 160),
    step('seed', 'tamtree.set', { fields: { n: 1 } }, 240, 160),
    step('gate', 'tamtree.if', { condition: 'true' }, 440, 160),
    step('taken', 'tamtree.set', { fields: { branch: 'yes' } }, 640, 80),
    step('dropped', 'tamtree.set', { fields: { branch: 'no' } }, 640, 260),
    step('after', 'tamtree.set', { fields: { done: true } }, 840, 80),
  ],
  connections: [
    { from_node: 'trigger', from_port: 'main', to_node: 'seed', to_port: 'main' },
    { from_node: 'seed', from_port: 'main', to_node: 'gate', to_port: 'main' },
    { from_node: 'gate', from_port: 'true', to_node: 'taken', to_port: 'main' },
    { from_node: 'gate', from_port: 'false', to_node: 'dropped', to_port: 'main' },
    { from_node: 'taken', from_port: 'main', to_node: 'after', to_port: 'main' },
  ],
  nodes_in_order: ['trigger', 'seed', 'gate', 'taken', 'dropped', 'after'],
};

const tile = (page: Page, id: string) => page.locator(`.react-flow__node[data-id="${id}"]`);
const tileBox = (page: Page, id: string) => tile(page, id).locator('[data-state]').first();

test('a run’s shape reaches the tiles and the edges', async ({ page }) => {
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
  await expect(tile(page, 'gate')).toBeVisible();

  // -- 1. before a run, every tile is idle and says "Ready" -------------------
  for (const id of ['trigger', 'seed', 'gate', 'taken', 'dropped', 'after']) {
    await expect(tileBox(page, id), id).toHaveAttribute('data-state', 'idle');
  }

  // -- 2. selection is brand, and it is the *only* thing that is -------------
  await tile(page, 'seed').click();
  await expect(tileBox(page, 'seed')).toHaveAttribute('data-state', 'selected');
  await expect(tileBox(page, 'seed')).toHaveClass(/border-brand/);

  // -- 3. run it ------------------------------------------------------------
  await runDraft(page);
  await expect(page.getByRole('status').filter({ hasText: 'Run finished' }).first()).toBeVisible({ timeout: 60_000 });

  /* The measured branch. `dropped` has no `run_steps` row at all — the engine
     pruned it — so the *only* thing that can call it skipped rather than
     never-run is `gate`'s `ports` saying nothing left `false`. This assertion
     is the one that proves S2 is carrying its weight. */
  await expect(tileBox(page, 'dropped')).toHaveAttribute('data-state', 'skipped');
  await expect(page.getByLabel(/^Skipped/)).toBeVisible();

  // The taken branch, and the join beyond it, are untouched by that verdict.
  await expect(tileBox(page, 'taken')).toHaveAttribute('data-state', 'succeeded');
  await expect(tileBox(page, 'after')).toHaveAttribute('data-state', 'succeeded');

  /* D2: a finished run keeps brand for selection alone.

     Matched on the token rather than a `border-good` utility: the hairline
     border restyle (`1e8fa89e`, which this branch is cut from) moved every
     outcome onto arbitrary `[border-color:color-mix(… var(--good) …)]`
     classes, so the utility name this used to look for no longer exists on
     any tile. The claim is unchanged — succeeded is painted `--good`, and
     `--brand` is still reserved for the selection. */
  await expect(tileBox(page, 'taken')).toHaveClass(/var\(--good\)/);
  await expect(tileBox(page, 'taken')).not.toHaveClass(/var\(--brand\)/);

  // E1: the outcome is a glyph, not only a colour.
  await expect(page.getByLabel('Done').first()).toHaveText('✓');

  // -- 4. the edges carry the counts, and `0 items` is the useful one --------
  await expect(page.getByText('0 items')).toBeVisible();
  await expect(page.getByText(/^1 item$/).first()).toBeVisible();

  // -- 5. A6: the expanded drawer's fourth column ----------------------------
  /* Expanded from the keyboard, *from a selected step* — which is D4's whole
     point. A bare `f` used to be swallowed by the inspector textarea that
     selection autofocuses, so this exact sequence was the one that did not
     work. */
  await tile(page, 'gate').click();
  await page.keyboard.press('ControlOrMeta+Shift+f');
  await expect(page.getByRole('button', { name: 'Restore run drawer' })).toBeVisible();

  const drawer = page.getByRole('region', { name: /Run/ });
  for (const header of ['Step', 'Status', 'Items in → out', 'Duration', 'Started']) {
    await expect(drawer.getByText(header, { exact: true }), header).toBeVisible();
  }
  // A real start time, to the second, off the run's own rows.
  await expect(drawer.getByText(/^\d{2}:\d{2}:\d{2}$/).first()).toBeVisible();

  await page.keyboard.press('Escape');

  // -- 6. it all survives a reload ------------------------------------------
  /* The half that was broken before this batch: tile state came from the SSE
     stream, which does not exist for a run you did not start in this session.
     Refreshing left a fully idle canvas underneath a drawer showing the run. */
  await page.reload();
  await expect(tileBox(page, 'taken')).toHaveAttribute('data-state', 'succeeded');
  await expect(tileBox(page, 'dropped')).toHaveAttribute('data-state', 'skipped');
  await expect(page.getByText('0 items')).toBeVisible();
});
