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
 *   - the run control: **Plan run** (it was Run draft; toolbar-modes TB4);
 *   - the drawer's list and `/runs`: a `Version` column — `v1` for the `/v1`
 *     run, `Draft` for the test run;
 *   - the draft on the v1 run's data: `Editing the draft · with data from Run #… (which ran v1)`.
 *
 * A run with a real `flow_version` only comes from `/v1` (a key, a trigger, a
 * schedule), so this mints a key, as `run-detail-version.spec.ts` does.
 *
 * Needs the full stack, worker included (`tamtree worker`).
 */

import { expect, type APIRequestContext, type Page, test } from '@playwright/test';
import { runDraft, runDraftButton } from './run-draft';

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
  await expect(page.getByRole('button', { name: /v1 live.*Open live status/ })).toBeVisible();
  await expect(page.getByTestId('publish-change-count')).toHaveText('1');
  await expect(runDraftButton(page)).toBeVisible();
  await runDraft(page);
  await expect(page.getByRole('status').filter({ hasText: 'Run finished' }).first()).toBeVisible({ timeout: 60_000 });

  // -- A3: the drawer's list names what each run executed --------------------
  await page.goto(`/flows/${flowId}/edit`);
  await page.getByRole('button', { name: 'Show run drawer' }).click();
  const list = page.getByRole('table', { name: 'Runs of this workflow' });
  await expect(list.getByRole('columnheader', { name: 'Version' })).toBeVisible();
  // Cells, not row text: a row's text runs its cells together ("#c375fev1Today").
  await expect(list.getByRole('cell', { name: 'Draft', exact: true })).toHaveCount(1);
  await expect(list.getByRole('cell', { name: 'v1', exact: true })).toHaveCount(1);

  // -- A4: the draft on v1's data says it is the draft -----------------------
  await page.goto(`/flows/${flowId}/edit?run=${v1Run}&mode=edit`);
  const strip = page.getByTestId('canvas-mode-strip');
  await expect(strip).toHaveAttribute('data-mode', 'run-data');
  await expect(strip).toContainText('Editing the draft');
  await expect(strip).toContainText('(which ran v1)');

  // -- A3: and so does `/runs` ----------------------------------------------
  await page.goto('/runs');
  const rows = page.getByRole('row').filter({ hasText: name });
  await expect(rows.getByRole('cell', { name: 'v1', exact: true })).toHaveCount(1);
  await expect(rows.getByRole('cell', { name: 'Draft', exact: true })).toHaveCount(1);
});

/* Batch B: act on a chosen version without publishing it. Restore to draft and
   Discard draft both write only the draft — v2 stays live throughout. (B4's
   "Start from vN" needs a /v1 run; its strip is covered in vitest.) */
test('a version goes back into the draft without being published', async ({ page }) => {
  await login(page);
  const stamp = Date.now();

  const created = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `version restore e2e ${stamp}`, definition: definition('hello') },
  });
  expect(created.status(), await created.text()).toBe(201);
  const flowId = (await created.json()).id as string;
  await page.request.post(`/api/flows/${flowId}/publish`, { headers: STUDIO }); // v1 = hello
  await page.request.put(`/api/flows/${flowId}`, { headers: STUDIO, data: { definition: definition('bye') } });
  await page.request.post(`/api/flows/${flowId}/publish`, { headers: STUDIO }); // v2 = bye, live
  await page.request.put(`/api/flows/${flowId}`, { headers: STUDIO, data: { definition: definition('wip') } });

  const chip = (text: RegExp) => page.getByRole('button', { name: text });
  const changes = page.getByTestId('publish-change-count');
  const greeting = async () =>
    ((await (await page.request.get(`/api/flows/${flowId}`)).json()).definition.nodes as {
      id: string;
      params: { fields: { greeting: string } };
    }[]).find((n) => n.id === 'greet')?.params.fields.greeting;

  // -- B2: Version history → Restore to draft (v1), v2 stays live ------------
  await page.goto(`/flows/${flowId}/edit`);
  await expect(chip(/v2 live.*Open live status/)).toBeVisible();
  await expect(changes).toHaveText('1');
  await chip(/Open live status/).click();
  await page.getByRole('menuitem', { name: 'Version history…' }).click();
  const dialog = page.getByRole('dialog', { name: 'Version history' });
  await dialog.getByRole('button', { name: /^v1/ }).click();
  const v1Detail = dialog.getByTestId('version-detail');
  await v1Detail.getByRole('button', { name: 'Restore to draft' }).click();
  await expect(v1Detail).toContainText('Your current draft is kept in Draft history');
  await v1Detail.getByRole('button', { name: 'Restore to draft' }).click();
  await expect(dialog).toBeHidden();
  await expect.poll(greeting).toBe('hello');
  await expect(changes).toHaveText('1');
  const flow = await (await page.request.get(`/api/flows/${flowId}`)).json();
  expect(flow.published_version).toBe(2);

  // -- B3: chip menu → Discard draft resets to v2 ----------------------------
  await chip(/Open live status/).click();
  await page.getByRole('menuitem', { name: 'Discard draft (reset to v2)…' }).click();
  await page.getByRole('button', { name: 'Discard changes' }).click();
  await expect.poll(greeting).toBe('bye');
  // TB2: nothing to publish, so no Publish at all.
  await expect(page.getByRole('button', { name: 'Publish' })).toHaveCount(0);
  await expect(chip(/v2 live.*Open live status/)).toBeVisible();
  const versions = (await (await page.request.get(`/api/flows/${flowId}/versions`)).json()).items;
  expect(versions.map((v: { version: number }) => v.version)).toEqual([2, 1]);
});

/* B6–B8: a flow's own test cases run on a chosen version, and each result says
   what it ran on. */
test('test cases run on a chosen version, and each result names it', async ({ page }) => {
  await login(page);
  const stamp = Date.now();
  const created = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `version tests e2e ${stamp}`, definition: definition('hello') },
  });
  expect(created.status(), await created.text()).toBe(201);
  const flowId = (await created.json()).id as string;
  await page.request.post(`/api/flows/${flowId}/publish`, { headers: STUDIO }); // v1
  const saved = await page.request.post(`/api/flows/${flowId}/test-cases`, {
    headers: STUDIO,
    data: {
      name: 'greets',
      fixture: { scope: { kind: 'flow' }, trigger: { items: [{ json: {} }] } },
      assertions: [{ type: 'step_status', step: 'greet', status: 'succeeded' }],
    },
  });
  expect(saved.status(), await saved.text()).toBe(201);
  const suiteId = (await saved.json()).suite_id as string;
  await page.request.put(`/api/flows/${flowId}`, { headers: STUDIO, data: { definition: definition('hi') } });

  await page.goto(`/evals/${suiteId}`);
  const target = page.getByRole('combobox', { name: 'Run against' });
  await expect(target).toHaveText(/Draft/); // a flow's own cases default to the draft

  await target.click();
  await page.getByRole('option', { name: 'Live v1' }).click();
  await page.getByRole('button', { name: 'Run all tests' }).click();
  await expect(page.getByText(/· v1$/)).toBeVisible({ timeout: 90_000 });

  await target.click();
  await page.getByRole('option', { name: 'Draft' }).click();
  await page.getByRole('button', { name: 'Run all tests' }).click();
  await expect(page.getByText(/· Draft$/)).toBeVisible({ timeout: 90_000 });
});

/* Batch C: one editor at a time (C2), and the stale-save backstop (C3). Two
   browser contexts are two tabs — two edit sessions, even for one person. */
test('a second tab is read-only while the first edits, and takes over when it leaves', async ({
  browser,
}) => {
  const a = await browser.newContext();
  const b = await browser.newContext();
  const pageA = await a.newPage();
  const pageB = await b.newPage();
  await login(pageA);
  await login(pageB);
  const stamp = Date.now();
  const created = await pageA.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `edit lock e2e ${stamp}`, definition: definition('hello') },
  });
  expect(created.status(), await created.text()).toBe(201);
  const flowId = (await created.json()).id as string;
  await pageA.request.post(`/api/flows/${flowId}/publish`, { headers: STUDIO }); // v1

  await pageA.goto(`/flows/${flowId}/edit`);
  await expect(pageA.locator('.react-flow')).toBeVisible();
  await expect(pageA.getByTestId('edit-lock-band')).toHaveCount(0);

  await pageB.goto(`/flows/${flowId}/edit`);
  const band = pageB.getByTestId('edit-lock-band');
  await expect(band).toContainText('is editing · read-only');
  // TB2: the draft matches v1, so there is no Publish to disable; the run is.
  await expect(pageB.getByRole('button', { name: 'Publish', exact: true })).toHaveCount(0);
  await expect(pageB.getByTestId('toolbar-run')).toBeDisabled();

  // A's last change lands (over the API here), then A leaves.
  await pageA.request.put(`/api/flows/${flowId}`, {
    headers: STUDIO,
    data: { definition: definition('changed by a') },
  });
  await pageA.close();

  // B frees up by itself within a renewal, on the latest draft.
  await expect(band).toBeHidden({ timeout: 45_000 });
  await expect(pageB.getByTestId('publish-change-count')).toHaveText('1');
  await a.close();
  await b.close();
});

test('a save over a draft someone else changed asks first, then overwrites', async ({ page }) => {
  await login(page);
  const created = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `stale draft e2e ${Date.now()}`, definition: definition('mine') },
  });
  const flowId = (await created.json()).id as string;
  // A first save, so the draft has a revision the editor can name as its base.
  await page.request.put(`/api/flows/${flowId}`, {
    headers: STUDIO,
    data: { definition: definition('mine') },
  });

  await page.goto(`/flows/${flowId}/edit`);
  await expect(page.locator('.react-flow')).toBeVisible();
  // Someone without an editor tab writes the draft: an API save with a key,
  // which records its own `api` revision.
  const key = await page.request.post('/api/keys', {
    headers: STUDIO,
    data: { name: `stale-draft-${Date.now()}`, scopes: ['write:flows'] },
  });
  expect(key.ok(), await key.text()).toBeTruthy();
  const sneaked = await page.request.put(`/v1/flows/${flowId}`, {
    headers: { Authorization: `Bearer ${(await key.json()).key}` },
    data: { definition: definition('theirs') },
  });
  expect(sneaked.ok(), await sneaked.text()).toBeTruthy();

  await page.keyboard.press('ControlOrMeta+s');
  const band = page.getByTestId('stale-draft-band');
  await expect(band).toContainText('your changes aren’t saved yet');
  await band.getByRole('button', { name: 'Overwrite' }).click();
  await expect(band).toBeHidden();
  const greeting = async () =>
    ((await (await page.request.get(`/api/flows/${flowId}`)).json()).definition.nodes as {
      id: string;
      params: { fields: { greeting: string } };
    }[]).find((n) => n.id === 'greet')?.params.fields.greeting;
  await expect.poll(greeting).toBe('mine');
});

/* D2b: View vN puts a published version on the canvas, read-only. It never
   writes the draft and takes no edit lock; the deep link opens it, Escape and
   Back to draft leave it, and Restore to draft… from the toolbar asks first. */
test('a version opens read-only on the canvas and leaves the draft alone', async ({ page }) => {
  await login(page);
  const created = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `version view e2e ${Date.now()}`, definition: definition('hello') },
  });
  expect(created.status(), await created.text()).toBe(201);
  const flowId = (await created.json()).id as string;
  await page.request.post(`/api/flows/${flowId}/publish`, { headers: STUDIO }); // v1 = hello
  await page.request.put(`/api/flows/${flowId}`, { headers: STUDIO, data: { definition: definition('wip') } });

  const flow = async () => (await page.request.get(`/api/flows/${flowId}`)).json();
  const greeting = async () =>
    ((await flow()).definition.nodes as { id: string; params: { fields: { greeting: string } } }[]).find(
      (n) => n.id === 'greet',
    )?.params.fields.greeting;
  const strip = page.getByTestId('canvas-mode-strip');

  // -- the deep link opens it, read-only ---------------------------------------
  await page.goto(`/flows/${flowId}/edit?version=1`);
  await expect(strip).toHaveAttribute('data-mode', 'version-view');
  await expect(strip).toContainText('Read-only');
  await expect(strip).toContainText('v1, published');
  await expect(strip).toContainText('Read-only');
  await expect(page.getByRole('button', { name: 'Publish' })).toHaveCount(0);
  await page.waitForTimeout(3_000); // longer than the autosave debounce
  expect(await greeting()).toBe('wip');
  // No edit lock taken: the lock field is there, held by nobody.
  expect((await flow()).edit_lock?.holder ?? null).toBeNull();

  // -- Escape goes back to the draft ------------------------------------------
  await page.keyboard.press('Escape');
  await expect(strip).toHaveCount(0);
  expect(new URL(page.url()).searchParams.get('version')).toBeNull();

  // -- Version history → View, then Restore to draft from the toolbar ---------
  await page.getByRole('button', { name: /Open live status/ }).click();
  await page.getByRole('menuitem', { name: 'Version history…' }).click();
  const dialog = page.getByRole('dialog', { name: 'Version history' });
  await dialog.getByRole('button', { name: /^v1/ }).click();
  await dialog.getByTestId('version-detail').getByRole('button', { name: 'View', exact: true }).click();
  await expect(strip).toHaveAttribute('data-mode', 'version-view');
  // D3 (toolbar-modes): Restore to draft… is the toolbar's primary now.
  await page.getByRole('button', { name: 'Restore to draft…' }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Restore to draft' }).click();
  await expect(strip).toHaveCount(0);
  await expect.poll(greeting).toBe('hello');
  expect((await flow()).published_version).toBe(1);
});

/* D3: versions go with their runs. Publish v1–v3, each with a run through
   the public API; delete v1 and v2 from Version history; their runs are gone,
   v3 is live and its run intact, and the next publish is v4. */
test('deleting old versions takes their runs and leaves the live one intact', async ({ page }) => {
  await login(page);
  const stamp = Date.now();
  const created = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `version delete e2e ${stamp}`, definition: definition('one') },
  });
  expect(created.status(), await created.text()).toBe(201);
  const flowId = (await created.json()).id as string;
  const key = await page.request.post('/api/keys', {
    headers: STUDIO,
    data: { name: `version-delete-${stamp}`, scopes: ['run:flow', 'read:runs'] },
  });
  const auth = { Authorization: `Bearer ${(await key.json()).key}` };

  const runs: string[] = [];
  for (const greeting of ['one', 'two', 'three']) {
    await page.request.put(`/api/flows/${flowId}`, { headers: STUDIO, data: { definition: definition(greeting) } });
    await page.request.post(`/api/flows/${flowId}/publish`, { headers: STUDIO });
    await page.request.post(`/api/flows/${flowId}/activate`, { headers: STUDIO });
    const started = await page.request.post(`/v1/flows/${flowId}/run`, { headers: auth, data: {} });
    expect(started.ok(), await started.text()).toBeTruthy();
    runs.push((await started.json()).run.id as string);
    await settled(page.request, runs.at(-1)!);
  }

  await page.goto(`/flows/${flowId}/edit`);
  await page.getByRole('button', { name: /Open live status/ }).click();
  await page.getByRole('menuitem', { name: 'Version history…' }).click();
  const dialog = page.getByRole('dialog', { name: 'Version history' });
  await dialog.getByRole('button', { name: /^v3/ }).click();
  await dialog.getByRole('button', { name: 'Delete versions' }).click();
  await page.getByRole('menuitem', { name: 'Delete versions before v3' }).click();
  const confirm = page.getByRole('dialog', { name: 'Delete v1 and v2?' });
  await expect(confirm.getByTestId('version-delete-summary')).toContainText('2 runs');
  await confirm.getByRole('button', { name: 'Delete', exact: true }).click();
  await expect(dialog.getByText('Deleted v1 and v2 and 2 runs.')).toBeVisible();

  for (const gone of runs.slice(0, 2)) {
    expect((await page.request.get(`/api/runs/${gone}`)).status()).toBe(404);
  }
  expect((await page.request.get(`/api/runs/${runs[2]}`)).ok()).toBeTruthy();
  const flow = await (await page.request.get(`/api/flows/${flowId}`)).json();
  expect(flow.published_version).toBe(3);
  const versions = (await (await page.request.get(`/api/flows/${flowId}/versions`)).json()).items;
  expect(versions.map((v: { version: number }) => v.version)).toEqual([3]);

  await page.request.put(`/api/flows/${flowId}`, { headers: STUDIO, data: { definition: definition('four') } });
  const published = await page.request.post(`/api/flows/${flowId}/publish`, { headers: STUDIO });
  expect((await published.json()).published_version).toBe(4);
});
