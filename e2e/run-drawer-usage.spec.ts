/**
 * Bucket 2 in a browser: **the editor's drawer says what the run spent, what
 * the checks did to it, and keeps its own record where it can be consulted.**
 *
 * Unit tests cover the wiring in jsdom, which has no layout — and layout is the
 * risk here, as it was in Bucket 4. B2 adds a line above a scrolling pane in a
 * ~229px dock; B3 adds two segments and a badge to a header line that was
 * already five facts long and shares its row with a centred control; B4 mounts
 * a six-tile page fold *inside* the expanded drawer, above nothing and below a
 * split that must keep its room. None of that can fail in jsdom.
 *
 * **The usage and the verdict are injected, and this is the honest scope.**
 * Every one of the dev DB's 325 runs reports `total_cost_usd: 0`,
 * `tokens_in: 0` and `trust_status: 'clean'` — nothing here has ever called a
 * model through a workflow step, so the fields the whole bucket is about are
 * uniformly empty. Rather than fabricate a run, the two documented responses
 * are intercepted on the way in: what is under test is the *rendering* of
 * figures a server chose to serve, which is exactly what interception produces.
 * The server populating them is not proven here and is not this bucket's work
 * — `RunDetailPage` has read the same fields off the same endpoints since
 * OB-T5.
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

/** A succeeded run with several rows — enough tree to be crowded out of. */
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
  /* The busiest runs can be crew or chat runs, whose every row sits under a
     `:` node id and which open on a thread instead of the tree, or runs whose
     definition is no longer kept, which open with no canvas and no tree. Take
     the busiest run that draws and has a step of its own flow to inject into. */
  for (const run of busy) {
    if (!(await page.request.get(`/api/runs/${run.id}/definition`)).ok()) continue;
    const steps = await page.request.get(`/api/runs/${run.id}/steps`);
    if (!steps.ok()) continue;
    const { items } = (await steps.json()) as { items: Array<Record<string, unknown>> };
    if (topLevel(items) >= 0) return run;
  }
  throw new Error('the dev DB holds no drawable succeeded run with top-level steps');
}

/**
 * Give this run a bill and a verdict.
 *
 * The run row gets the terminal rollup `runUsage` prefers; the first step row
 * gets the model, tokens and cost the pane's usage line is built from. Both are
 * fields the API has always returned and this deployment has never filled.
 */
/** The first row that is a step of *this* flow — no `.` and no `:` in its
 *  `node_id`. A row inside a loop pass or a sub-flow is collapsed by default,
 *  and a spec that injected there would be asserting about a row the reader
 *  cannot see without expanding first. */
function topLevel(items: Array<Record<string, unknown>>): number {
  return items.findIndex(
    (item) => typeof item.node_id === 'string' && !/[.:]/.test(item.node_id),
  );
}

async function withSpending(page: Page, runId: string): Promise<void> {
  await page.route(`**/api/runs/${runId}`, async (route) => {
    const response = await route.fetch();
    const body = await response.json();
    await route.fulfill({
      response,
      json: {
        ...body,
        tokens_in: 900,
        tokens_out: 120,
        total_cost_usd: 0.0042,
        trust_status: 'blocked',
      },
    });
  });
  await page.route(`**/api/runs/${runId}/steps`, async (route) => {
    const response = await route.fetch();
    const body = await response.json();
    const all = body.items as Array<Record<string, unknown>>;
    const spender = topLevel(all);
    expect(spender, 'this run has no top-level step to spend on').toBeGreaterThanOrEqual(0);
    const items = all.map((item, index) =>
      index === spender
        ? { ...item, tokens_in: 900, tokens_out: 120, cost_usd: 0.0042, model: 'claude-opus-5' }
        : item,
    );
    await route.fulfill({ response, json: { ...body, items } });
  });
}

test('the drawer headline prints the bill and the verdict beside the outcome', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await login(page);
  const run = await busyRun(page);
  await withSpending(page, run.id);

  await page.goto(`/flows/${run.flow_id}/edit?run=${run.id}`);
  const drawer = page.getByRole('region', { name: 'Run' });
  await expect(drawer).toBeVisible();

  const header = drawer.locator('header').first();
  await expect(header.getByText('$0.0042')).toBeVisible();
  /* Independent of the status beside it, which is the whole reason it is worth
     a badge: this run was blocked *and* succeeded. */
  await expect(header.getByText('Blocked')).toBeVisible();
  await expect(header.getByText('Done')).toBeVisible();

  /* The header's centred collapse control must stay centred. Five facts, a
     cost, a badge and possibly a version chip share the left half with a
     truncating subtitle, and a header that pushed its own control off centre
     would be the first thing anyone noticed. */
  const overflow = await header.evaluate((el) => el.scrollWidth - el.clientWidth);
  expect(overflow, 'the headline does not overflow the drawer header').toBeLessThanOrEqual(1);
});

test('the detail pane says what the run and the focused step spent', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await login(page);
  const run = await busyRun(page);
  await withSpending(page, run.id);

  await page.goto(`/flows/${run.flow_id}/edit?run=${run.id}`);
  const tree = page.locator('[role=tree]');
  await expect(tree).toBeVisible();

  // The run's own row is focused first, and it carries the rollup — §2.3 seen
  // from inside the pane rather than from the header.
  const usage = page.getByTestId('step-usage');
  await expect(usage).toBeVisible();
  await expect(usage).toContainText('$0.0042');

  /* Then the row that actually spent it. Found by its label rather than by
     index: the tree's rows are the run's *shape*, so row 1 is whatever the run
     happened to do first, and a loop collapses its passes behind one row. */
  const spender = tree.getByRole('treeitem').filter({ hasText: /\S/ });
  const count = await spender.count();
  let clicked = false;
  for (let i = 1; i < count; i += 1) {
    await spender.nth(i).click();
    if ((await page.getByTestId('step-usage').count()) > 0) {
      clicked = true;
      break;
    }
  }
  expect(clicked, 'one visible row carries the injected spend').toBeTruthy();
  await expect(page.getByTestId('step-usage')).toContainText('claude-opus-5');

  /* The line sits above a scrolling pane in a ~229px dock, and a model id plus
     two figures is a long thing to put in a narrow column. It must wrap rather
     than push the pane sideways — nothing in this drawer scrolls horizontally.
     (The tree beside it cannot be affected: the two are flex siblings of a
     split, so the line can only ever cost the pane.) */
  const line = page.getByTestId('step-usage');
  const overflow = await line.evaluate((el) => {
    const pane = el.parentElement as HTMLElement;
    return pane.scrollWidth - pane.clientWidth;
  });
  expect(overflow, 'the usage line does not widen the detail pane').toBeLessThanOrEqual(1);
});

test('Run details is expanded mode’s, and docked mode does not pay for it', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await login(page);
  const run = await busyRun(page);
  await withSpending(page, run.id);

  await page.goto(`/flows/${run.flow_id}/edit?run=${run.id}`);
  await expect(page.locator('[role=tree]')).toBeVisible();

  // Docked: the fold is not there.
  await expect(page.getByText('Run details')).toHaveCount(0);

  // Expanded: both arrive.
  await page.getByRole('button', { name: 'Expand run drawer' }).click();
  const fold = page.getByText('Run details');
  await expect(fold).toBeVisible();
  await expect(page.getByText('What it cost')).toBeVisible();
  await expect(page.getByText(/blocked content on this run/i)).toBeVisible();

  /* The layout promise, as a proportion for the same reason Bucket 4's is: the
     drawer is resizable and expanded mode is the whole window. The record is
     what you consult *after* the answer, so it may never be the larger half. */
  const strip = await fold.evaluate((el) => {
    const box = el.closest('.overflow-auto') as HTMLElement;
    const frame = box.parentElement as HTMLElement;
    return {
      share: box.getBoundingClientRect().height / frame.getBoundingClientRect().height,
      scrolls: box.scrollHeight - box.clientHeight,
    };
  });
  expect(strip.share, 'the record is never the larger half of the drawer').toBeLessThan(0.5);
  /* And the cap must not *bind* on an ordinary run: a record clipped into a
     scroller is worse than the crowding the cap exists to prevent — Bucket 4
     learned that with a banner at 45%, and this is the same lesson pointing the
     other way. It also guards the defect the browser found here: the fold's
     grid queries a named container the drawer was not declaring, so it silently
     laid itself out one tile per row and needed 80px it should never have
     wanted. */
  expect(strip.scrolls, 'the fold fits without scrolling on a 1440x900 window').toBe(0);

  // Three columns, not six stacked rows — the container query is answered.
  const columns = await fold.evaluate((el) => {
    const grid = (el.closest('.overflow-auto') as HTMLElement).querySelector(
      '[class*=grid-cols]',
    ) as HTMLElement;
    return getComputedStyle(grid).gridTemplateColumns.split(' ').length;
  });
  expect(columns, 'the fold’s grid found a container to query').toBeGreaterThan(1);
});

/* §2.8 — the timeline, and D-B1's other half: a **run** fact goes in the frame.
   The tree is ordered and indented by structure, which is what makes it the
   right way to find a step and the wrong way to see what overlapped. */
test('expanded mode can swap the tree for where the time went', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await login(page);
  const run = await busyRun(page);

  await page.goto(`/flows/${run.flow_id}/edit?run=${run.id}`);
  await expect(page.locator('[role=tree]')).toBeVisible();

  // Docked offers no choice: the tree owns 366px of a 229px-tall body, and
  // there is no room to be looking at a second thing.
  await expect(page.getByRole('button', { name: 'Timing' })).toHaveCount(0);

  await page.getByRole('button', { name: 'Expand run drawer' }).click();
  const timing = page.getByRole('button', { name: 'Timing' });
  await expect(timing).toBeVisible();
  await timing.click();

  const timeline = page.getByTestId('run-timeline');
  await expect(timeline).toBeVisible();
  // It *replaces* the tree — two regions, not three.
  await expect(page.locator('[role=tree]')).toHaveCount(0);
  // And the pane goes on answering while the left side changes.
  await expect(page.getByText(/Pick any row in the tree/)).toBeVisible();

  // Bars are laid out to scale inside the column, not spilling out of it.
  const overflow = await timeline.evaluate((el) => {
    const box = el.parentElement as HTMLElement;
    return box.scrollWidth - box.clientWidth;
  });
  expect(overflow, 'the bars fit the column they are drawn in').toBeLessThanOrEqual(1);

  /* A loop's passes must be tellable apart. The tree does it by nesting them
     under `Pass 1`…`Pass 4`; a flat time axis cannot, and without the pass in
     the label a four-pass run draws four bars all called `start`. Skipped on a
     run with no loop, which has nothing to disambiguate. */
  const bars = timeline.getByRole('button');
  const labels = await bars.evaluateAll((els) =>
    els.map((el) => el.querySelector('span')?.textContent ?? ''),
  );
  const passes = labels.filter((label) => / · pass \d+$/.test(label));
  if (passes.length > 0) {
    expect(new Set(passes).size, 'each pass is named once, not four times over').toBe(
      passes.length,
    );
  }

  // Picking a bar moves the pane, which is what makes it a view of the run
  // rather than a picture of one.
  await timeline.getByRole('button').first().click();
  await expect(page.getByText(/Pick any row in the tree/)).toHaveCount(0);

  /* Not remembered, deliberately — `drawer-layout.ts`'s rule for expanded
     itself. Leaving and coming back shows the tree, because that is what a
     drawer is for. */
  await page.getByRole('button', { name: 'Restore run drawer' }).click();
  await expect(page.locator('[role=tree]')).toBeVisible();
});
