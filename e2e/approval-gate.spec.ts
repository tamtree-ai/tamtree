/**
 * Phase 4 — `tamtree.approval`, the pipeline human gate, browser-verified.
 *
 * Closes the caveat every phase of the workflow-nodes branch carried: the gate
 * had unit tests, server tests and a golden, and nobody had ever watched a run
 * park on one. `crew-hil.spec.ts` covers the *crew's* §6.8 tool-call gate, which
 * is a different surface — this is the pipeline node.
 *
 * The two things only a browser can show:
 *   - the banner's title and message are **expression-resolved** ("Refund 240 to
 *     ada@example.com?"), which is the Phase 4 deviation that moved title/message
 *     off `PlanNode` precisely so they would resolve against the step's items
 *   - a decision taken in the UI routes the run down the matching port, and the
 *     downstream node can read `_approval.decided_by`
 *
 * Publishes the shipped `examples/approval-gate.flow.json` so the example and the
 * product cannot drift apart. Drives a running dev stack (`make infra`, API +
 * Vite, `tamtree worker`) — the worker must poll the pipeline task queue.
 */

import { readFileSync } from 'node:fs';
import { expect, type Page, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOT_DIR = process.env.SHOT_DIR;

const DEFINITION = JSON.parse(
  readFileSync(new URL('../examples/approval-gate.flow.json', import.meta.url), 'utf8'),
);

/** The API is same-origin behind the Vite proxy, so `page.request` carries the
 *  session cookie the UI login just set. `X-Tamtree-Client` is the csrf_guard
 *  header every mutating studio call needs (`app.py`). */
const STUDIO = { 'X-Tamtree-Client': 'studio' };

async function login(page: Page): Promise<void> {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

/** Publish the shipped example under a unique name and start a run on it.
 *  Returns the flow and the run, parked (or about to park) on the gate. */
async function parkedRun(page: Page): Promise<{ flowId: string; runId: string }> {
  const created = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `approval gate e2e ${Date.now()}`, definition: DEFINITION },
  });
  expect(created.status(), await created.text()).toBe(201);
  const flowId = (await created.json()).id;

  const run = await page.request.post(`/api/flows/${flowId}/test-run`, {
    headers: STUDIO,
    data: {},
  });
  expect(run.status(), await run.text()).toBe(202);
  return { flowId, runId: (await run.json()).id };
}

/** The banner is derived from the persisted trace, not only the live stream, so
 *  it survives a reload of a run parked since yesterday — which is why a plain
 *  navigation is enough to find it. */
async function openBanner(page: Page, runId: string) {
  await page.goto(`/runs/${runId}`);
  const banner = page.getByRole('heading', { name: /^Refund 240 to ada@example\.com\?$/ });
  await expect(banner).toBeVisible({ timeout: 30_000 });
  return banner;
}

test('a parked run shows an expression-resolved banner, and approving runs the paid branch', async ({
  page,
}) => {
  await login(page);
  const { runId } = await parkedRun(page);

  // The title resolved against the step's item — "Refund {{ $json['amount'] }} to
  // {{ $json['customer'] }}?" is what the flow stores. Same for the message.
  await openBanner(page, runId);
  await expect(page.getByText(/Reason given: duplicate charge\./)).toBeVisible();

  // the progress tile used to read "all steps finished" here, because only
  // running/queued/failed were special-cased and a parked run is none of them
  await expect(page.getByText('waiting on your decision')).toBeVisible();

  if (SHOT_DIR) await page.screenshot({ path: `${SHOT_DIR}/approval-banner.png` });

  await page.getByPlaceholder(/Add a note/).fill('cleared by e2e');
  await page.getByRole('button', { name: 'Yes, approve', exact: true }).click();

  // the gate releases, the run finishes down the `approved` port
  await expect(page.getByRole('heading', { name: /^Refund 240/ })).toBeHidden({ timeout: 30_000 });
  await expect(page.getByText(/Done|succeeded/).first()).toBeVisible({ timeout: 30_000 });

  // `_approval.decided_by` reached the downstream node: set from the
  // authenticated caller, never the request body. Its form is the opaque
  // `user:<uuid>` — stable and right for an audit trail, but note that the
  // shipped example interpolates it straight into a human-facing sentence, so an
  // author following that example renders a UUID where a name would read better.
  const paid = await page.request.get(`/api/runs/${runId}/nodes/pay/output`);
  expect(paid.ok(), await paid.text()).toBeTruthy();
  const body = await paid.text();
  expect(body).toContain('refunded 240, cleared by user:');
  expect(body).toContain('"decision":"approve"');
  expect(body).toContain('"message":"cleared by e2e"');

  if (SHOT_DIR) await page.screenshot({ path: `${SHOT_DIR}/approval-approved.png` });
});

test('rejecting a parked run takes the rejected port and carries the note', async ({ page }) => {
  await login(page);
  const { runId } = await parkedRun(page);
  await openBanner(page, runId);

  await page.getByPlaceholder(/Add a note/).fill('not a duplicate after all');
  await page.getByRole('button', { name: 'No, reject', exact: true }).click();

  await expect(page.getByRole('heading', { name: /^Refund 240/ })).toBeHidden({ timeout: 30_000 });

  // the `rejected` port's node interpolates `_approval.message`, so the note a
  // human typed in the banner is what the branch reports
  const declined = await page.request.get(`/api/runs/${runId}/nodes/decline/output`);
  expect(declined.ok(), await declined.text()).toBeTruthy();
  expect(await declined.text()).toContain('not refunded — not a duplicate after all');
});

/**
 * Bucket 1 (`changes/2026-08-19-run-detail-parity/02-bucket1-plan.md`) — the
 * same gate, answered from the **workflow editor**.
 *
 * The loop this closes: pressing Run on a workflow containing `tamtree.approval`
 * used to dead-end. The frame arrived, `AwaitingHumanPayload` was typed for the
 * crew's tool approval so the pipeline gate's `node_id` died at the type
 * boundary, and nothing rendered it anyway — a parked pipeline run showed a
 * spinning "Running" ticker for as long as the tab stayed open.
 *
 * Extended here rather than forked into its own file on purpose: it is the same
 * gate, the same shipped example and the same resolved copy, and two specs over
 * one behaviour is how the two surfaces would drift.
 */
test('the same gate can be answered from the editor, without leaving it', async ({ page }) => {
  await login(page);
  const { flowId, runId } = await parkedRun(page);

  // Arriving cold, on a run this browser session never streamed — the banner is
  // read from the persisted trace, which is the case the editor has to handle
  // and the drawer's own state cannot.
  await page.goto(`/flows/${flowId}/edit?run=${runId}`);

  const banner = page.getByRole('heading', { name: /^Refund 240 to ada@example\.com\?$/ });
  await expect(banner).toBeVisible({ timeout: 30_000 });
  // Expression-resolved by the engine, printed as sent: the editor must not
  // re-template what `park_for_approval` already resolved against the items.
  await expect(page.getByText(/Reason given: duplicate charge\./)).toBeVisible();
  // A5/D4: the run says it is waiting, not that it is running.
  await expect(page.getByText(/Waiting for you/).first()).toBeVisible();

  if (SHOT_DIR) await page.screenshot({ path: `${SHOT_DIR}/approval-editor-banner.png` });

  await page.getByPlaceholder(/Add a note/).fill('approved from the editor');
  await page.getByRole('button', { name: 'Yes, approve', exact: true }).click();

  // The gate releases and the run finishes — without the reader ever leaving
  // the canvas they started it from.
  await expect(banner).toBeHidden({ timeout: 30_000 });

  // The banner goes as the decision lands; the resumed run reaches `pay` a
  // moment later, so wait for its output rather than reading it once.
  await expect
    .poll(async () => (await page.request.get(`/api/runs/${runId}/nodes/pay/output`)).text(), {
      timeout: 30_000,
    })
    .toContain('"message":"approved from the editor"');
});
