/**
 * A draft test-run draws its run map, from the snapshot it executed.
 *
 * The gap this closes: `/runs/:id` builds its map from the workflow that ran,
 * and until `GET /api/runs/{id}/definition` existed it could only fetch that
 * for a *published* run. A draft test-run — the commonest kind there is while a
 * workflow is being built — got no map, no `Map | Timing` tray, and a section
 * that silently changed shape with the explanation two screens below it in the
 * details fold.
 *
 * The snapshot was always there (`draft_definition_key`, recorded as
 * `runs.input_ref`, written before the run starts so the worker executes
 * exactly what was tested). Nothing served it.
 *
 * Self-seeding: it publishes nothing and starts a draft test-run of the shipped
 * approval-gate example, which parks on its gate — so the map is asserted on a
 * run that is `flow_version = 0` by construction.
 */

import { readFileSync } from 'node:fs';
import { expect, type Page, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOT_DIR = process.env.SHOT_DIR;
const STUDIO = { 'X-Tamtree-Client': 'studio' };

const DEFINITION = JSON.parse(
  readFileSync(new URL('../examples/approval-gate.flow.json', import.meta.url), 'utf8'),
);

async function login(page: Page): Promise<void> {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

test('a draft test-run draws the map, from the definition it actually ran', async ({ page }) => {
  await login(page);

  const created = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `draft map ${Date.now()}`, definition: DEFINITION },
  });
  expect(created.status(), await created.text()).toBe(201);
  const flowId = (await created.json()).id;

  const started = await page.request.post(`/api/flows/${flowId}/test-run`, {
    headers: STUDIO,
    data: {},
  });
  expect(started.status(), await started.text()).toBe(202);
  const run = await started.json();
  // §6.2: 0 is the sentinel for "no published version — this ran the draft".
  expect(run.flow_version).toBe(0);

  /* Wait for the run to record its steps: the map's whole section is gated on
     `steps.length > 0`, so a run still queued has no tray for reasons that have
     nothing to do with what is under test. The approval example parks on its
     gate, which is a stable state to measure. */
  await expect
    .poll(
      async () => (await (await page.request.get(`/api/runs/${run.id}`)).json()).status,
      { timeout: 60_000 },
    )
    .toBe('awaiting_human');

  const served = await page.request.get(`/api/runs/${run.id}/definition`);
  expect(served.status(), await served.text()).toBe(200);
  const body = await served.json();
  expect(body.source).toBe('snapshot');
  expect(body.flow_version).toBe(0);
  expect(body.definition.nodes.length).toBeGreaterThan(0);

  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto(`/runs/${run.id}`);

  /* The tray is the tell. It renders only where `canMap` is true, so its
     absence was the whole visible symptom — not a disabled control, just
     nothing where a control had been on the run before. */
  const tray = page.getByRole('group', { name: 'View' }).first();
  await expect(tray).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText('The same picture as the flow editor', { exact: false })).toBeVisible();

  /* And the map is drawn from the snapshot's own nodes, including the branches
     the run has not reached — which is `versionMatches` being true for a draft
     run for the first time. */
  await expect(page.getByText('Gate', { exact: true }).first()).toBeVisible();

  if (SHOT_DIR) await page.screenshot({ path: `${SHOT_DIR}/draft-map.png` });
});
