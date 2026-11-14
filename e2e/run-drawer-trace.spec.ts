/**
 * B5 in a browser: **the editor's drawer can say what the agent did.**
 *
 * `01-gap-analysis.md` §2.4 — the largest of its twelve gaps, and the one that
 * matters most for an agent-first product: until now the editor could tell you
 * a `tamtree.agent` step took 4.2 s and produced 3 items, and nothing whatsoever
 * about how. The **Logs** view is not this and never claimed to be — it derives
 * four lines from the row's own timestamps, because the engine sends no stdout.
 *
 * **This spec is the test of D-B1.** §2.4 concluded that a docked drawer could
 * not hold the trace and that expanded mode should own it; the decision taken
 * instead was that the trace is a *step* fact and therefore a fifth tab of the
 * pane, present at both scales — on the argument that a trace reachable only by
 * a second gesture leaves an agent step opened in a docked drawer with four
 * tabs that say a little and no route to the one that says what happened. That
 * argument is only worth anything if the trace is *readable* in a ~229px dock,
 * and jsdom cannot answer that. This can.
 *
 * **The agent step and its events are injected.** No run in the dev DB has a
 * `crew.*` or `tamtree.agent` row — nothing here has ever executed an agent
 * step — so a step's `node_type` and the run's event list are rewritten on the
 * way in. What is proven is the rendering of a trace a server chose to serve,
 * which is the same scope Bucket 4's `error_details` test has, and for the same
 * reason.
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';

/* The run's queries keep refetching while the drawer is open, so a route
   callback can still be in flight when a test ends — which Playwright reports
   as a failure of the test that was tearing down rather than of anything the
   app did. Its own remedy. */
test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: 'ignoreErrors' });
});

async function login(page: Page): Promise<void> {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

async function busyRun(page: Page): Promise<{ id: string; flow_id: string }> {
  const runs: Array<{ id: string; flow_id: string; status: string; step_count: number }> = [];
  for (let cursor: string | null = null, n = 0; n < 12; n += 1) {
    const listed = await page.request.get(`/api/runs?limit=100${cursor ? `&cursor=${cursor}` : ''}`);
    expect(listed.ok(), await listed.text()).toBeTruthy();
    const body = (await listed.json()) as { items: typeof runs; next_cursor: string | null };
    runs.push(...body.items);
    cursor = body.next_cursor;
    if (!cursor) break;
  }
  const busy = runs
    .filter((r) => r.status === 'succeeded' && (r.step_count ?? 0) > 2)
    .sort((a, b) => (b.step_count ?? 0) - (a.step_count ?? 0));
  /* The busiest run the editor can draw whose steps include a **top-level**
     row, which `withAgentStep` needs. The busiest of all can be one whose every row sits
     inside a loop pass or a sub-flow, and which run that is depends on whatever
     the dev DB has collected. */
  for (const run of busy.slice(0, 40)) {
    const steps = await page.request.get(`/api/runs/${run.id}/steps`);
    if (!steps.ok()) continue;
    const items = ((await steps.json()) as { items: Array<{ node_id?: unknown }> }).items;
    if (!items.some((item) => typeof item.node_id === 'string' && !/[.:]/.test(item.node_id))) {
      continue;
    }
    // And one the editor can draw: a run whose workflow is no longer kept opens
    // on "This run can't be drawn", with no tree.
    const definition = await page.request.get(`/api/runs/${run.id}/definition`);
    if (definition.ok()) return run;
  }
  throw new Error('the dev DB holds no succeeded run with a top-level step');
}

/**
 * Turn one **top-level** row into an agent step and give the run a trace.
 *
 * Top-level because a row inside a loop pass or a sub-flow is collapsed by
 * default, and a spec asserting there would be asserting about a row the reader
 * cannot see. Returns the node id so the test can find its row.
 */
async function withAgentStep(page: Page, runId: string): Promise<string> {
  const steps = await page.request.get(`/api/runs/${runId}/steps`);
  const items = ((await steps.json()) as { items: Array<Record<string, unknown>> }).items;
  const agent = items.find(
    (item) => typeof item.node_id === 'string' && !/[.:]/.test(item.node_id),
  );
  expect(agent, 'this run has no top-level step to make an agent of').toBeTruthy();
  const nodeId = agent!.node_id as string;

  await page.route(`**/api/runs/${runId}/steps`, async (route) => {
    const response = await route.fetch();
    const body = await response.json();
    const rewritten = (body.items as Array<Record<string, unknown>>).map((item) =>
      item.node_id === nodeId ? { ...item, node_type: 'tamtree.agent' } : item,
    );
    await route.fulfill({ response, json: { ...body, items: rewritten } });
  });

  await page.route(`**/api/runs/${runId}/events*`, async (route) => {
    await route.fulfill({
      json: {
        items: [
          {
            seq: 1,
            event: 'think',
            step_id: nodeId,
            created_at: '2026-08-21T09:00:00.000Z',
            payload: { summary: 'The order looks like a refund request, not a new order.' },
          },
          {
            seq: 2,
            event: 'act',
            step_id: nodeId,
            created_at: '2026-08-21T09:00:01.000Z',
            /* An `act` row names what was reached for through `target` and
               `act_type`, not through `summary` — a tool call is a fact, not a
               sentence somebody wrote about one. */
            payload: { act_type: 'tool', target: 'lookup_customer' },
          },
          {
            seq: 3,
            event: 'observe',
            step_id: nodeId,
            created_at: '2026-08-21T09:00:02.000Z',
            payload: { summary: 'Customer is on the annual plan, 14 months in.' },
          },
        ],
        next_cursor: null,
      },
    });
  });

  return nodeId;
}

test('a docked drawer can read what the agent did', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await login(page);
  const run = await busyRun(page);
  const nodeId = await withAgentStep(page, run.id);

  /* `?node=` as well as `?run=`, and that is the *narrow* case on purpose.
     Selecting a row no longer opens the step panel — since 2026-08-22 the panel
     mounts shut, so a click really does only select — but a deep link still
     mounts it open, deliberately: "something put you there ... landing on that
     step with its panel shut hides the thing you followed the link to read".
     A run's failure banner is one such link, so this is a real way to arrive,
     and it is the one that leaves this pane at its narrowest. */
  await page.goto(`/flows/${run.flow_id}/edit?run=${run.id}&node=${nodeId}`);
  const tree = page.locator('[role=tree]');
  await expect(tree).toBeVisible();

  await tree.getByRole('treeitem').filter({ hasText: nodeId }).first().click();

  const tab = page.getByRole('tab', { name: 'Agent' });
  await expect(tab, 'the trace is reachable without leaving the dock').toBeVisible();

  /* Step workbench UX round 2: the step panel no longer mounts open from the
     link, and when it is opened (**Configure step**) it is a full-width tray
     over the drawer rather than a column that narrows it — so the "panel
     takes the drawer's right inset" case this spec once measured no longer
     exists. What stays true, and is checked below, is that the trace is
     reachable and readable in the docked drawer. */

  /* The assertion that earned this spec. The fifth tab joins a row that already
     holds four tabs, an item-shape group and a pin control, in a pane the step
     panel narrows further by taking the drawer's right inset — and the first
     label tried here, *What the agent did*, clipped against that edge. A tab
     you cannot read is a view you cannot reach. */
  const clipped = await tab.evaluate((el) => {
    /* Measured against the **pane**, not the row. The row is `overflow-hidden`,
       so a control that does not fit is cut rather than scrolled — the row's own
       bounding box stays as wide as its content and reports nothing wrong,
       which is exactly how the first version of this check passed over a tab
       that was visibly sliced in half. */
    const pane = el.closest('.flex.h-full') as HTMLElement;
    return el.getBoundingClientRect().right > pane.getBoundingClientRect().right + 1;
  });
  expect(clipped, 'the view tabs fit the pane they sit in').toBeFalsy();

  await tab.click();

  const trace = page.getByTestId('agent-trace');
  await expect(trace).toBeVisible();
  await expect(trace).toContainText('not a new order');
  await expect(trace).toContainText('lookup_customer');

  /* D-B1's claim, measured. The trace shares a ~229px dock with the tree, and a
     panel that overflowed sideways or evicted the tree would mean §2.4's
     original "expanded mode owns this" was right after all. */
  const overflow = await trace.evaluate((el) => {
    const pane = el.closest('.overflow-auto') as HTMLElement;
    return pane.scrollWidth - pane.clientWidth;
  });
  expect(overflow, 'the trace does not widen the detail pane').toBeLessThanOrEqual(1);

  const treeBox = await tree.evaluate((el) => el.getBoundingClientRect().width);
  expect(treeBox, 'the tree keeps its own column beside the trace').toBeGreaterThan(300);
});

test('the tab belongs to the rows that have internals, and leaving one falls back', async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await login(page);
  const run = await busyRun(page);
  const nodeId = await withAgentStep(page, run.id);

  await page.goto(`/flows/${run.flow_id}/edit?run=${run.id}`);
  const tree = page.locator('[role=tree]');
  await expect(tree).toBeVisible();

  await tree.getByRole('treeitem').filter({ hasText: nodeId }).first().click();
  await page.getByRole('tab', { name: 'Agent' }).click();
  await expect(page.getByTestId('agent-trace')).toBeVisible();

  /* Walk to a row with nothing to trace. The view is the *surface's* state and
     outlives the row, so without the fallback the pane would sit on a view that
     no longer exists — showing nothing, with no tab to leave by. */
  const rows = tree.getByRole('treeitem');
  const count = await rows.count();
  let moved = false;
  for (let i = 1; i < count; i += 1) {
    const text = (await rows.nth(i).textContent()) ?? '';
    if (text.includes(nodeId)) continue;
    await rows.nth(i).click();
    moved = true;
    break;
  }
  expect(moved, 'this run has a second row to walk to').toBeTruthy();

  await expect(page.getByRole('tab', { name: 'Agent' })).toHaveCount(0);
  await expect(page.getByTestId('agent-trace')).toHaveCount(0);
  // Not a blank pane: the fallback is the view every other row opens on.
  const output = page.getByRole('tab', { name: 'Output', exact: true });
  await expect(output).toBeVisible();
  await expect(output, 'the fallback is selected, not merely available').toHaveAttribute(
    'aria-selected',
    'true',
  );

  /* Walking *back* offers the tab again but does not re-open it, and that is
     the existing rule rather than a gap: `useRunTree.select` resets to Output
     on every row change, because carrying one row's chosen view onto the next
     answers a question nobody asked. The trace is one click away, where every
     other view is too. */
  await tree.getByRole('treeitem').filter({ hasText: nodeId }).first().click();
  await expect(page.getByRole('tab', { name: 'Agent' })).toBeVisible();
  await expect(page.getByTestId('agent-trace')).toHaveCount(0);
});
