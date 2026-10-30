/**
 * Phase A + B — the editor shows the run you asked for, and every run of this
 * workflow is one click away.
 *
 * What only a browser can answer here. The unit and component tests all hold
 * the URL still and hand the drawer a fixture; the two defects this subproject
 * exists to fix are both about the URL *moving* — or failing to — against a
 * real backend that keeps producing runs:
 *
 * - **A run that starts while you are reading another one must not take the
 *   screen.** `latestRunId` was a moving target, so a schedule firing (here, a
 *   `test-run` posted out of band, which is the same thing from the client's
 *   point of view) silently repainted the canvas from a different execution.
 *   No fixture can reproduce that: it needs a second run to actually arrive.
 * - **`?run=` has to survive the round trip** — a reload, a Back, a link
 *   pasted from `/runs/:id`. That is router and server behaviour end to end.
 *
 * The flow is built through the API rather than the step dialog, as
 * `canvas-run-state.spec.ts` does and for the same reason: the subject starts
 * after the graph exists.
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

function step(
  id: string,
  type: string,
  params: Record<string, unknown>,
  x: number,
  y: number,
  settings: Record<string, unknown> = SETTINGS,
) {
  return {
    id,
    type,
    type_version: 1,
    params,
    position: [x, y],
    settings,
    credentials: {},
  };
}

/**
 * `trigger → boom → after`, and `boom` cannot succeed: the call goes to the
 * discard port on loopback, refused instantly and without depending on the
 * internet, a code sandbox or a credential (`canvas-run-furniture.spec.ts`
 * uses the same trick).
 *
 * `on_error` is what decides how the run *ends*, and it is the whole reason
 * this graph is worth running twice. Left at `stop` the run fails at `boom`;
 * flipped to `continue` the node still errors — same refused connection, same
 * failed step row — but the run carries on to `after` and finishes succeeded.
 * So one definition, barely edited, gives this list a failed run and a
 * succeeded one to tell apart, and neither of them depends on anything out
 * there answering.
 */
const definition = (onError: 'stop' | 'continue') => ({
  api_version: 'tamtree.dev/v1',
  flow_type: 'pipeline',
  nodes: [
    step('trigger', 'tamtree.manual_trigger', {}, 40, 160),
    step('boom', 'tamtree.http_request', { method: 'GET', url: 'http://127.0.0.1:9/' }, 240, 160, {
      ...SETTINGS,
      on_error: onError,
    }),
    step('after', 'tamtree.set', { fields: { done: true } }, 440, 160),
  ],
  connections: [
    { from_node: 'trigger', from_port: 'main', to_node: 'boom', to_port: 'main' },
    { from_node: 'boom', from_port: 'main', to_node: 'after', to_port: 'main' },
  ],
  nodes_in_order: ['trigger', 'boom', 'after'],
});

/** `shortRunId`, as the screen prints it — the *tail* of the id. Run ids are
 *  UUIDv7, so the leading digits are a millisecond timestamp and every run of
 *  an afternoon shares them; the trailing digits are the random ones. This
 *  journey is what caught that: two runs a second apart, both labelled the
 *  same. */
const short = (runId: string) => runId.replace(/-/g, '').slice(-6);

/** The run id in `?run=`, or `null` in build mode. */
const pinnedRun = (page: Page) => new URL(page.url()).searchParams.get('run');

/** A run fired from somewhere that is not this tab — a schedule, a teammate,
 *  the CLI. `test-run` is the same POST the Run button makes, which is exactly
 *  the point: the client cannot tell the difference, and must not care. */
async function fireRunOutOfBand(page: Page, flowId: string): Promise<string> {
  const started = await page.request.post(`/api/flows/${flowId}/test-run`, { headers: CSRF });
  expect(started.ok(), await started.text()).toBeTruthy();
  return (await started.json()).id as string;
}

/** Poll the API rather than the screen: these are runs the editor is
 *  deliberately *not* showing, so there is nothing on screen to wait for. */
async function waitForRunToFinish(page: Page, runId: string) {
  await expect
    .poll(
      async () => {
        const response = await page.request.get(`/api/runs/${runId}`);
        return response.ok() ? ((await response.json()).status as string) : 'unknown';
      },
      { timeout: 60_000, intervals: [500, 1_000] },
    )
    .toMatch(/^(succeeded|failed|cancelled)$/);
}

test('the editor shows the run you asked for, and every run of this flow is one click away', async ({
  page,
}) => {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  // A name of its own: the default one is taken after the first run against a
  // long-lived dev database (409), and the dialog then never navigates.
  await page.getByLabel('Name').fill(`run history ${Date.now()}`);
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  const flowId = page.url().match(/flows\/([^/]+)\/edit/)![1];

  const put = await page.request.put(`/api/flows/${flowId}`, {
    headers: CSRF,
    data: { definition: definition('stop') },
  });
  expect(put.ok(), await put.text()).toBeTruthy();
  await page.reload();

  const listRegion = page.getByRole('region', { name: 'Runs', exact: true });
  const detailRegion = page.getByRole('region', { name: 'Run', exact: true });

  // -- 1. build mode: no run, and the drawer says so ------------------------
  /* B1's resting state, folded by the live pass that followed it: the drawer
     is the flow's run list from the moment you open the editor, same as
     before, but it opens collapsed to a one-line summary rather than the list
     itself — a plain visit starts on the canvas, not the run history. One
     click reveals what B1 always showed. Absent `?run=` is still a real state
     (D4) — the editor is showing no run and nothing claims otherwise. */
  expect(pinnedRun(page)).toBeNull();
  await page.getByRole('button', { name: 'Show run drawer' }).click();
  await expect(listRegion).toBeVisible();
  await expect(detailRegion).toHaveCount(0);
  await expect(listRegion.getByText('No runs yet.')).toBeVisible();
  await expect(listRegion.getByText('Press Run draft — every execution of this workflow lands here.')).toBeVisible();

  // -- 2. press Run: the drawer lands on that run, and the URL names it -----
  await runDraft(page);
  await expect(page.getByRole('status').filter({ hasText: 'Failed at "boom"' }).first()).toBeVisible({ timeout: 60_000 });

  const runA = pinnedRun(page);
  expect(runA, 'pressing Run writes the run into ?run=').toBeTruthy();
  await expect(detailRegion).toBeVisible();
  await expect(listRegion).toHaveCount(0);
  // A3: the header names the execution, not just the surface.
  await expect(detailRegion.getByText(`#${short(runA!)}`)).toBeVisible();
  // A4: and so does the toolbar chip, which survives the drawer being folded.
  await expect(page.getByRole('status').filter({ hasText: `#${short(runA!)}` }).first()).toBeVisible();

  // -- 3. a second run fires elsewhere, and the screen does not change owner -
  /* Defect 1, the one this whole subproject starts from. `?run=` is written
     by the user and nothing else, so a run arriving from outside this tab —
     a schedule, a teammate, the CLI — leaves the screen exactly where it is.
     Before this, the drawer, the tree and the canvas paint all followed
     `latestRunId` and swapped to it on the next refetch, silently. */
  const swap = await page.request.put(`/api/flows/${flowId}`, {
    headers: CSRF,
    data: { definition: definition('continue') },
  });
  expect(swap.ok(), await swap.text()).toBeTruthy();
  const runB = await fireRunOutOfBand(page, flowId);
  await waitForRunToFinish(page, runB);

  /* Long enough for the run list's 2s poll and the run query to have come back
     more than once — the substitution this is guarding against was a refetch,
     so the assertion has to outlive at least one. */
  await expect
    .poll(() => pinnedRun(page), { timeout: 10_000, intervals: [1_000] })
    .toBe(runA);
  await expect(detailRegion.getByText(`#${short(runA!)}`)).toBeVisible();
  await expect(detailRegion.getByText(`#${short(runB)}`)).toHaveCount(0);

  // -- 4. `← Runs` goes back to the list, newest first ----------------------
  await detailRegion.getByRole('button', { name: 'Runs', exact: true }).click();
  expect(pinnedRun(page)).toBeNull();
  await expect(listRegion).toBeVisible();

  const table = listRegion.getByRole('table', { name: 'Runs of this workflow' });
  const rows = table.locator('tbody tr');
  await expect(rows).toHaveCount(2);
  // Newest first (D6): B ran second, so B is the top row.
  await expect(rows.nth(0)).toContainText(`#${short(runB)}`);
  await expect(rows.nth(1)).toContainText(`#${short(runA!)}`);
  // The two runs of one graph, ending differently — which is what `on_error`
  // bought, and what makes the status filter below a real question.
  await expect(rows.nth(0)).toContainText('Done');
  await expect(rows.nth(1)).toContainText('Failed');

  // -- 5. B6: a run that starts while you are reading is offered, not inserted
  const runC = await fireRunOutOfBand(page, flowId);
  const newerBanner = listRegion.getByRole('status').filter({ hasText: /new run/ });
  await expect(newerBanner).toBeVisible({ timeout: 30_000 });
  await expect(newerBanner).toContainText(`#${short(runC)}`);
  /* The point of the banner: until it is clicked the list has not moved. A
     list that reflows under the cursor is the same silent substitution as
     defect 1, one surface down. */
  await expect(rows.nth(0)).toContainText(`#${short(runB)}`);
  await expect(rows).toHaveCount(2);
  await newerBanner.click();
  await expect(rows.nth(0)).toContainText(`#${short(runC)}`);
  await expect(newerBanner).toHaveCount(0);

  // -- 6. filter to failed, and open the one that failed --------------------
  await listRegion.getByRole('button', { name: /^Filters/ }).click();
  await listRegion.getByRole('button', { name: 'Status' }).click();
  await page.getByRole('menuitem', { name: 'Failed' }).click();
  // B3: a filtered drawer is still a link.
  await expect(page).toHaveURL(/runStatus=failed/);
  await expect(rows).toHaveCount(1);
  await expect(rows.nth(0)).toContainText(`#${short(runA!)}`);

  await rows.nth(0).click();
  expect(pinnedRun(page)).toBe(runA);
  await expect(detailRegion).toBeVisible();

  // -- 7. A9: a failed run opens *on* the failure ---------------------------
  /* Not merely scrolled to it. The tree used to expand to the step that threw
     and leave the detail pane answering about the run root, so "open the step
     that failed" delivered the reader to their answer with the pane showing
     something else. */
  const boomRow = detailRegion.locator('[role=treeitem][data-row-id="boom"]');
  await expect(boomRow).toHaveAttribute('aria-selected', 'true');
  await expect(boomRow).toHaveAttribute('data-status', 'failed');

  // -- 8. Back returns to the list, with the filters intact -----------------
  /* Pinning a run is navigation, so Back is the way out of it — and the
     filters are in the same URL, so they come back with it. */
  await page.goBack();
  expect(pinnedRun(page)).toBeNull();
  await expect(page).toHaveURL(/runStatus=failed/);
  await expect(listRegion).toBeVisible();
  await expect(rows).toHaveCount(1);
  await expect(rows.nth(0)).toContainText(`#${short(runA!)}`);

  // -- 9. the deep link is a link: reload it and get the same run -----------
  await page.goto(`/flows/${flowId}/edit?run=${runA}`);
  await expect(detailRegion).toBeVisible();
  await expect(detailRegion.getByText(`#${short(runA!)}`)).toBeVisible();
  expect(pinnedRun(page)).toBe(runA);
  /* And the canvas is painted from *that* run rather than the flow's latest —
     the deliberate behaviour change. `runC` succeeded at `boom`; `runA` is the
     only run in which it failed. */
  await expect(
    page.locator('.react-flow__node[data-id="boom"] [data-state]').first(),
  ).toHaveAttribute('data-state', 'errored');

  // -- 10. A5: "Open workflow" on a run page carries the run ----------------
  /* Defect 2. This link went to `/flows/:id/edit` bare, so the editor fell
     through to the flow's latest run and the reader who arrived from *this*
     run was shown another one, with nothing saying so. `runA` is not the
     latest — `runB` and `runC` came after it — which is what gives this
     assertion teeth. */
  await page.goto(`/runs/${runA}`);
  await page.getByRole('link', { name: 'Open workflow' }).click();
  await page.waitForURL('**/flows/*/edit*');
  expect(pinnedRun(page)).toBe(runA);
  await expect(detailRegion.getByText(`#${short(runA!)}`)).toBeVisible();
});
