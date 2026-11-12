/**
 * E3–E5 — the furniture a run brings with it.
 *
 * What only a browser can answer here:
 *
 * - **Follow run switches itself off when you pan.** The rule is written
 *   against React Flow's `onMoveStart`, which reports a source event for a user
 *   gesture and `null` for its own `fitView` transitions. Nothing in jsdom can
 *   tell those two apart — a d3-zoom transition is the thing under test.
 * - **⚑ appears on a run that really failed**, and the step it names is the
 *   step the engine actually blamed rather than one a fixture asserted.
 * - **The chip names that step** (E5), from the same live run.
 *
 * The flow holds still for five seconds before it fails, which is the point:
 * the pan has to happen *while* a step is running, because that is the only
 * time Follow run is doing anything to switch off.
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
 * `trigger → hold → boom → after`, and `boom` cannot succeed.
 *
 * The call goes to the discard port on loopback: refused instantly, and refused
 * without depending on the internet, a code sandbox, or a credential. `after`
 * never runs, which is what gives the tree an ancestor chain to walk.
 */
const DEFINITION = {
  api_version: 'tamtree.dev/v1',
  flow_type: 'pipeline',
  nodes: [
    step('trigger', 'tamtree.manual_trigger', {}, 40, 160),
    step('hold', 'tamtree.wait', { mode: 'duration', seconds: 5, until: '' }, 240, 160),
    step('boom', 'tamtree.http_request', { method: 'GET', url: 'http://127.0.0.1:9/' }, 440, 160),
    step('after', 'tamtree.set', { fields: { done: true } }, 640, 160),
  ],
  connections: [
    { from_node: 'trigger', from_port: 'main', to_node: 'hold', to_port: 'main' },
    { from_node: 'hold', from_port: 'main', to_node: 'boom', to_port: 'main' },
    { from_node: 'boom', from_port: 'main', to_node: 'after', to_port: 'main' },
  ],
  nodes_in_order: ['trigger', 'hold', 'boom', 'after'],
};

const tile = (page: Page, id: string) => page.locator(`.react-flow__node[data-id="${id}"]`);

test('the run cluster arrives with the run, and points at what failed', async ({ page }) => {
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
  await expect(tile(page, 'boom')).toBeVisible();

  const follow = page.getByRole('button', { name: 'Follow run' });
  const jump = page.getByRole('button', { name: 'Jump to failure' });

  // -- 1. none of it exists before there is a run to talk about ---------------
  await expect(follow).toBeHidden();
  await expect(jump).toBeHidden();
  /* E3's run-state legend used to arrive with this cluster. It is gone — five
     swatches naming colours the tiles already label in words, holding the top
     of the busiest corner on the canvas. Asserted here as well as in the unit
     test because "removed" is a claim about the running app. */
  await expect(page.getByLabel('Run state legend')).toHaveCount(0);

  // -- 2. run it -------------------------------------------------------------
  await runDraft(page);

  /* The cluster arrives while the run is still in flight — controls that
     turned up after the run was over would be about something nobody could
     still see change. */
  await expect(follow).toBeVisible({ timeout: 30_000 });
  await expect(follow).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByLabel('Run state legend')).toHaveCount(0);
  // ⚑ stays away until there is a failure to jump to.
  await expect(jump).toBeHidden();

  // -- 3. panning during the run switches Follow off -------------------------
  /* The rule E3 is really about: a canvas that yanks itself back under the
     cursor is worse than one that never moved. `hold` gives us five seconds of
     a step actually running to do it in. */
  /* Panning happens during `hold`'s five seconds — a run in flight with no step
     row open, which is deliberately still a moment when follow switches off: a
     run spends real time between steps and a pan in that gap means the same
     thing a pan mid-step means.

     (`tamtree.wait` writes no `run_steps` row at all, so this window is
     invisible to the tree — worth knowing, and why the wait is not asserted
     on.) */
  const pane = page.locator('.react-flow__pane');
  const viewport = page.locator('.react-flow__viewport');
  const before = await viewport.getAttribute('style');
  const box = (await pane.boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  // Middle button: this canvas pans on button 1 (`panOnDrag={[1]}`), because
  // left-drag draws a selection box.
  await page.mouse.down({ button: 'middle' });
  await page.mouse.move(box.x + box.width / 2 - 120, box.y + box.height / 2, { steps: 8 });
  await page.mouse.up({ button: 'middle' });
  // The pan really happened — otherwise the assertion below would pass for the
  // wrong reason on a gesture React Flow ignored.
  await expect(viewport).not.toHaveAttribute('style', before ?? '');
  await expect(follow).toHaveAttribute('aria-pressed', 'false');

  // -- 4. the failure names itself (E5) --------------------------------------
  await expect(page.getByRole('status').filter({ hasText: 'Failed at "boom"' }).first()).toBeVisible({ timeout: 60_000 });

  // -- 5. ⚑ appears, and lands on the step that threw ------------------------
  await expect(jump).toBeVisible();
  // Nothing is selected yet — the jump is the thing that selects.
  await expect(tile(page, 'boom')).not.toHaveClass(/selected/);
  await jump.click();
  await expect(tile(page, 'boom')).toHaveClass(/selected/);

  /* And the drawer is answering about the same step. `after` never ran, so the
     tree cannot have jumped one row too far down. */
  const drawer = page.getByRole('region', { name: /Run/ });
  await expect(drawer.getByText('boom', { exact: true }).first()).toBeVisible();

  // -- 6. it survives a reload, off the run's own rows ------------------------
  await page.reload();
  await expect(page.getByRole('button', { name: 'Follow run' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Jump to failure' })).toBeVisible();
});
