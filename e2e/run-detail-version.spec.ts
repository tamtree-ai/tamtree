/**
 * F2 — `/runs/:id` draws **the workflow that actually ran**.
 *
 * Only a browser can answer this one, because the whole path is unreachable
 * from the editor: `POST /api/flows/{id}/test-run` writes `flow_version = 0`,
 * so every run a developer makes by pressing Run is a draft run and falls down
 * the fallback branch. A run that carries a real version comes from `/v1` — an
 * API key, a trigger, a schedule — which is to say from production, which is
 * the case this page exists to explain after the fact.
 *
 * So this publishes the shipped approval-gate example, activates it, mints a
 * key and runs it through `/v1`, which is the only way to get a run whose
 * `flow_version` is not zero. Two things then follow, and neither was reachable
 * on this page before:
 *
 *   - the detail pane can say **where a step's input came from**, because the
 *     run's own wiring is in hand. Before F2 the page passed no canvas node ids
 *     at all, so every row had an empty `stepId` and `Input`'s first branch —
 *     the one written for a row inside a sub-flow — told the reader that a
 *     top-level step "ran inside another flow".
 *   - the tree draws the step the branch went **around**. B8's synthesised rows
 *     are gated on `versionMatches`, which the editor can only ever hope for
 *     and which is true by construction here.
 *
 * Needs the full stack, worker included (`tamtree worker`).
 */

import { readFileSync } from 'node:fs';
import { expect, type Page, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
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

test('a run of a published version draws that version, branches not taken included', async ({
  page,
}) => {
  await login(page);
  const stamp = Date.now();

  const created = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `version e2e ${stamp}`, definition: DEFINITION },
  });
  expect(created.status(), await created.text()).toBe(201);
  const flowId = (await created.json()).id;

  await page.request.post(`/api/flows/${flowId}/publish`, { headers: STUDIO });
  await page.request.post(`/api/flows/${flowId}/activate`, { headers: STUDIO });

  const key = await page.request.post('/api/keys', {
    headers: STUDIO,
    data: { name: `version-e2e-${stamp}`, scopes: ['run:flow', 'read:runs'] },
  });
  expect(key.ok(), await key.text()).toBeTruthy();
  const auth = { Authorization: `Bearer ${(await key.json()).key}` };

  const started = await page.request.post(`/v1/flows/${flowId}/run`, { headers: auth, data: {} });
  expect(started.ok(), await started.text()).toBeTruthy();
  // `RunDetail` — the run and its steps, not a bare id.
  const runId = (await started.json()).run.id as string;
  expect(runId, 'the /v1 run did not name a run').toBeTruthy();

  // It is the version that makes this run different from every test run.
  const run = await page.request.get(`/api/runs/${runId}`);
  expect((await run.json()).flow_version).toBeGreaterThan(0);

  await page.goto(`/runs/${runId}`);
  const tree = page.getByRole('tree', { name: 'Execution tree' });
  await expect(tree).toBeVisible();

  // The gate parks this run; answer it so one branch is taken and the other is
  // decided against, which is what makes a "never ran" row a true statement.
  await expect(page.getByRole('heading', { name: /^Refund 240/ })).toBeVisible({ timeout: 60_000 });
  await page.getByRole('button', { name: 'Approve', exact: true }).click();
  await expect(page.getByRole('heading', { name: /^Refund 240/ })).toBeHidden({ timeout: 60_000 });

  // The branch that was decided against is drawn, not silently missing — and it
  // is drawn under §4.3's names, in the run's own order, saying why.
  const declined = tree.locator('[data-row-id="decline"]');
  await expect(declined).toBeVisible({ timeout: 30_000 });
  await expect(declined).toContainText('Decline');
  await expect(declined).toContainText('Gate sent nothing this way');

  // The pane's sentence names it the same way, in both halves.
  await declined.click();
  await expect(page.getByText('Decline never ran — Gate sent nothing this way')).toBeVisible();

  // And the pane names where a step's input came from, rather than claiming a
  // top-level step ran inside another flow.
  await tree.locator('[data-row-id="gate"]').click();
  await page.getByRole('button', { name: 'Input' }).click();
  await expect(page.getByText(/ran inside another flow/)).toBeHidden();
  await expect(page.getByText(/received .* from Refund\./)).toBeVisible();
});

test('the run map draws the workflow the author drew, with the run on it', async ({ page }) => {
  await login(page);
  const stamp = Date.now();

  const created = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `map e2e ${stamp}`, definition: DEFINITION },
  });
  expect(created.status(), await created.text()).toBe(201);
  const flowId = (await created.json()).id;
  await page.request.post(`/api/flows/${flowId}/publish`, { headers: STUDIO });
  await page.request.post(`/api/flows/${flowId}/activate`, { headers: STUDIO });

  const key = await page.request.post('/api/keys', {
    headers: STUDIO,
    data: { name: `map-e2e-${stamp}`, scopes: ['run:flow', 'read:runs'] },
  });
  const auth = { Authorization: `Bearer ${(await key.json()).key}` };
  const started = await page.request.post(`/v1/flows/${flowId}/run`, { headers: auth, data: {} });
  const runId = (await started.json()).run.id as string;

  await page.goto(`/runs/${runId}`);
  await expect(page.getByRole('heading', { name: /^Refund 240/ })).toBeVisible({ timeout: 60_000 });
  await page.getByRole('button', { name: 'Approve', exact: true }).click();
  await expect(page.getByRole('heading', { name: /^Refund 240/ })).toBeHidden({ timeout: 60_000 });

  const map = page.getByRole('region', { name: 'The run, start to finish' }).or(
    page.locator('section', { hasText: 'The run, start to finish' }).first(),
  );
  await expect(page.getByRole('heading', { name: 'The run, start to finish' })).toBeVisible();

  // A card per node of the executed definition — including the one the run
  // went around, which is the whole reason the map is worth drawing.
  for (const [name, word] of [
    ['Start', 'Done'],
    ['Refund', 'Done'],
    ['Gate', 'Done'],
    ['Pay', 'Done'],
    ['Decline', 'Skipped'],
  ] as const) {
    await expect(map.getByRole('button', { name: `${name} — ${word}` })).toBeVisible();
  }

  /* §4.2's connectors: the branch that carried, and the one that did not —
     drawn by the **canvas's own `DataEdge`**, which is why they are now two
     chips per edge rather than one concatenated `approved · 1 item` label. A
     port name and a count are two facts and the editor has always drawn them
     as two; the map spelling them as one string was the second half of the
     fork `RunMapNode` closed for tiles. */
  await expect(map.getByText('approved', { exact: true })).toBeVisible();
  await expect(map.getByText('1 item').first()).toBeVisible();
  await expect(map.getByText('rejected', { exact: true })).toBeVisible();
  await expect(map.getByText('0 items')).toBeVisible();

  // Clicking a card selects that step in the workspace below — one selection,
  // two surfaces.
  await map.getByRole('button', { name: 'Pay — Done' }).click();
  await expect(page.locator('[data-pane=detail]')).toContainText('Pay');
  await expect(map.getByRole('button', { name: 'Pay — Done' })).toHaveAttribute('aria-current', 'true');

  // And Timing is still one click away. The heading no longer changes with it
  // (§4.9 — the toggle names the view); the description under it does.
  await page.getByRole('button', { name: 'Timing', exact: true }).click();
  await expect(page.getByText(/Each bar is one step, drawn to scale/)).toBeVisible();
  await expect(page.getByRole('heading', { name: 'The run, start to finish' })).toBeVisible();
});
