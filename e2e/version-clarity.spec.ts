/**
 * Version clarity, batch A — the editor says what is on screen and what ran.
 *
 * The canvas is always the draft; no editor path ever writes a published
 * version. What was missing was the screen saying so: a chip reading `v1` over
 * an editable canvas, a bare **Run** that ran the draft, and run lists that
 * never said which definition each row executed. So this publishes v1, moves
 * the draft one step on, and checks each surface names both halves:
 *
 *   - the chip: `Draft · 1 change · v1 live`;
 *   - the run control: **Run draft**;
 *   - the drawer's list and `/runs`: a `Version` column — `v1` for the `/v1`
 *     run, `Draft` for the test run;
 *   - the draft on the v1 run's data: `Editing the draft · run used v1`.
 *
 * A run with a real `flow_version` only comes from `/v1` (a key, a trigger, a
 * schedule), so this mints a key, as `run-detail-version.spec.ts` does.
 *
 * Needs the full stack, worker included (`tamtree worker`).
 */

import { expect, type APIRequestContext, type Page, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const STUDIO = { 'X-Tamtree-Client': 'studio' };

const step = (id: string, type: string, params: Record<string, unknown>, x: number) => ({
  id,
  type,
  position: [x, 0],
  params,
});

function definition(greeting: string) {
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes: [
      step('start', 'tamtree.manual_trigger', {}, 0),
      step('greet', 'tamtree.set', { fields: { greeting } }, 240),
    ],
    connections: [{ from_node: 'start', to_node: 'greet' }],
    nodes_in_order: ['start', 'greet'],
  };
}

async function login(page: Page): Promise<void> {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

async function settled(request: APIRequestContext, runId: string): Promise<void> {
  await expect
    .poll(async () => (await (await request.get(`/api/runs/${runId}`)).json()).status, {
      timeout: 60_000,
    })
    .toMatch(/succeeded|failed/);
}

test('the editor names the draft, the live version, and what each run executed', async ({
  page,
}) => {
  await login(page);
  const stamp = Date.now();
  const name = `version clarity e2e ${stamp}`;

  const created = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name, definition: definition('hello') },
  });
  expect(created.status(), await created.text()).toBe(201);
  const flowId = (await created.json()).id as string;
  expect((await page.request.post(`/api/flows/${flowId}/publish`, { headers: STUDIO })).ok()).toBeTruthy();
  await page.request.post(`/api/flows/${flowId}/activate`, { headers: STUDIO });

  // A run of v1, through the public API — the only kind with a version number.
  const key = await page.request.post('/api/keys', {
    headers: STUDIO,
    data: { name: `version-clarity-${stamp}`, scopes: ['run:flow', 'read:runs'] },
  });
  expect(key.ok(), await key.text()).toBeTruthy();
  const auth = { Authorization: `Bearer ${(await key.json()).key}` };
  const started = await page.request.post(`/v1/flows/${flowId}/run`, { headers: auth, data: {} });
  expect(started.ok(), await started.text()).toBeTruthy();
  const v1Run = (await started.json()).run.id as string;
  await settled(page.request, v1Run);

  // One edit to the draft after publishing.
  const edited = await page.request.put(`/api/flows/${flowId}`, {
    headers: STUDIO,
    data: { definition: definition('hi') },
  });
  expect(edited.ok(), await edited.text()).toBeTruthy();

  // -- A1/A2: the toolbar says the canvas is the draft ----------------------
  await page.goto(`/flows/${flowId}/edit`);
  await expect(page.locator('.react-flow')).toBeVisible();
  await expect(
    page.getByRole('button', { name: /Workflow state: Draft · 1 change · v1 live/ }),
  ).toBeVisible();
  const runDraft = page.getByRole('button', { name: 'Run draft', exact: true });
  await expect(runDraft).toBeVisible();
  await runDraft.click();
  await expect(page.getByText('Run finished', { exact: true })).toBeVisible({ timeout: 60_000 });

  // -- A3: the drawer's list names what each run executed --------------------
  await page.goto(`/flows/${flowId}/edit`);
  await page.getByRole('button', { name: 'Show run drawer' }).click();
  const list = page.getByRole('table', { name: 'Runs of this workflow' });
  await expect(list.getByRole('columnheader', { name: 'Version' })).toBeVisible();
  await expect(list.getByRole('row').filter({ hasText: 'Draft' })).toHaveCount(1);
  await expect(list.getByRole('row').filter({ hasText: /\bv1\b/ })).toHaveCount(1);

  // -- A4: the draft on v1's data says it is the draft -----------------------
  await page.goto(`/flows/${flowId}/edit?run=${v1Run}&mode=edit`);
  const strip = page.getByTestId('canvas-mode-strip');
  await expect(strip).toHaveAttribute('data-mode', 'run-data');
  await expect(strip).toContainText('Editing the draft · run used v1');

  // -- A3: and so does `/runs` ----------------------------------------------
  await page.goto('/runs');
  const rows = page.getByRole('row').filter({ hasText: name });
  await expect(rows.filter({ hasText: /\bv1\b/ })).toHaveCount(1);
  await expect(rows.filter({ hasText: 'Draft' })).toHaveCount(1);
});
