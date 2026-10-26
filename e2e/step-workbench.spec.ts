/**
 * Step Workbench B6 + B7 gates (`changes/2026-10-21-step-workbench`), browser-verified.
 *
 * B6: create a test case, test a step, pin its output, test the next step on
 *     the carried input, run the whole flow, save the run as a test case, run all.
 * B7: open a failing run, fix the step, test it, run the flow again, save the
 *     run as a test case, run all.
 *
 * A test case tests the whole flow, so it is saved from a run, not from a step
 * (flow-test-management R3/R5).
 * B9: install a template that ships tests, open the workflow from the install
 *     screen on Test with its first case, run all green.
 *
 * Flows are created through the API (Set Fields only, so no sandbox is
 * needed); everything else is driven in the editor. Drives a running dev stack
 * (`make infra`, API + Vite, `tamtree worker` on this branch).
 */

import { expect, type Page, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOT_DIR = process.env.SHOT_DIR;
const STUDIO = { 'X-Tamtree-Client': 'studio' };

function definition(labelExpr: string) {
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes: [
      { id: 'start', type: 'tamtree.manual_trigger', position: [0, 0] },
      {
        id: 'seed',
        type: 'tamtree.set',
        position: [240, 0],
        params: { fields: { greeting: "Hello {{ $json['name'] }}", score: '{{ 40 + 2 }}' } },
      },
      {
        id: 'label',
        type: 'tamtree.set',
        position: [480, 0],
        params: { fields: { label: labelExpr } },
      },
    ],
    connections: [
      { from_node: 'start', to_node: 'seed' },
      { from_node: 'seed', to_node: 'label' },
    ],
    nodes_in_order: ['start', 'seed', 'label'],
  };
}

async function login(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

async function createFlow(page: Page, name: string, labelExpr: string): Promise<string> {
  const created = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name, definition: definition(labelExpr) },
  });
  expect(created.status(), await created.text()).toBe(201);
  return (await created.json()).id;
}

async function shot(page: Page, name: string) {
  if (SHOT_DIR) await page.screenshot({ path: `${SHOT_DIR}/${name}.png` });
}

async function openStep(page: Page, label: string) {
  await page.locator('.react-flow__node', { hasText: label }).first().click();
  await page.keyboard.press('Enter');
  await expect(page.getByTestId('step-workbench')).toBeVisible();
}

/** A test case is made where test cases are managed — the Evals side, here
 *  its API — and the editor opened on it (`?case=`), which is test case mode
 *  (evals-only test data). Picking it from Test with is B10's.
 *
 *  Call it *instead of* opening the editor, not after: a second load of the
 *  editor finds the first tab's edit lock (version clarity C2) not yet freed
 *  and opens read-only, with no Test step — B6 flaked on exactly that. */
async function newCase(page: Page, flowId: string, name: string, payload: object) {
  const created = await page.request.post(`/api/flows/${flowId}/test-cases`, {
    headers: STUDIO,
    data: { name, fixture: { v: 1, scope: { kind: 'flow' }, trigger: { items: [{ json: payload }] } } },
  });
  expect(created.status(), await created.text()).toBe(201);
  await page.goto(`/flows/${flowId}/edit?case=${(await created.json()).id}`);
  await expect(page.getByTestId('tests-menu')).toContainText(name);
}

/** Saving opens "Saved …" with the suggested checks; keep them. */
async function keepChecks(page: Page, name: string) {
  const keep = page.getByRole('button', { name: 'Add these checks', exact: true });
  await keep.waitFor({ state: 'visible', timeout: 15_000 });
  await shot(page, name);
  await keep.click();
  await expect(keep).toBeHidden();
}

/** Run the whole flow (the draft as stored) and wait for it to finish. */
async function runFlow(page: Page, flowId: string, input: object): Promise<string> {
  const run = await page.request.post(`/api/flows/${flowId}/test-run`, {
    headers: STUDIO,
    data: { input },
  });
  expect(run.status(), await run.text()).toBe(202);
  const runId = (await run.json()).id as string;
  await expect
    .poll(async () => (await (await page.request.get(`/api/runs/${runId}`)).json()).status, {
      timeout: 60_000,
    })
    .toMatch(/succeeded|failed/);
  return runId;
}

/** Open the run in the editor and save it as a test case, keeping its checks. */
async function saveRunAsCase(page: Page, flowId: string, runId: string, name: string, shotName: string) {
  await page.goto(`/flows/${flowId}/edit?run=${runId}`);
  // Viewing the run: Save as test case sits in Save's slot (run view modes, W1).
  await page.getByRole('button', { name: 'Save as test case' }).click();
  await page.getByLabel('Test case name').fill(name);
  await page.getByRole('button', { name: 'Save test case' }).click();
  await keepChecks(page, shotName);
  // Back to the draft, whose Tests menu reaches the suite.
  await page.goto(`/flows/${flowId}/edit`);
}

/** Run the flow's tests from its suite in Evals — the editor's Tests menu only
 *  picks a case — then come back and open the menu, which shows the results. */
async function runAllInEvals(page: Page, allPass = false) {
  const editorUrl = page.url();
  await page.getByTestId('tests-menu').click();
  await page.getByTestId('manage-tests').click();
  await page.waitForURL(/\/evals\//);
  await page.getByRole('button', { name: 'Run all tests' }).click();
  // The run lands in Runs with its score once it settles.
  const scored = page
    .getByRole('region', { name: /^Runs/ })
    .getByRole('button', { name: allPass ? /· Draft .* 100%$/ : /· Draft .* \d+%$/ });
  await expect(scored.first()).toBeVisible({ timeout: 90_000 });
  await page.goto(editorUrl);
  await page.getByTestId('tests-menu').click();
  const strip = page.getByTestId('case-strip');
  await expect(strip).toBeVisible();
  return strip;
}

async function testStep(page: Page) {
  await page.getByTestId('test-step').click();
  await expect(page.getByTestId('output-status')).toContainText(/Succeeded|Failed/, { timeout: 30_000 });
}

test('B6: case, test step, pin, carry, run, save the run as a case, run all', async ({ page }) => {
  test.setTimeout(180_000);
  await login(page);
  const stamp = Date.now();
  const flowId = await createFlow(page, `bench B6 ${stamp}`, "{{ $json['greeting'] }} ({{ $json['score'] }})");
  await newCase(page, flowId, 'Ada', { name: 'Ada' });
  await shot(page, 'b6-1-case');

  await openStep(page, 'seed');
  await testStep(page);
  await expect(page.getByTestId('output-status')).toContainText('Succeeded');
  await expect(page.getByTestId('step-workbench')).toContainText('Hello Ada');
  await shot(page, 'b6-2-test-seed');

  await page.getByTestId('pin-output').click();
  await page.getByRole('menuitem', { name: "This attempt's output" }).click();
  await shot(page, 'b6-3-pinned');

  await page.getByTestId('open-next-step').click();
  await page.getByRole('region', { name: 'Input' }).getByRole('tab', { name: 'Records' }).click();
  await expect(page.getByRole('region', { name: 'Input' })).toContainText('greeting');
  await testStep(page);
  await expect(page.getByTestId('output-status')).toContainText('Succeeded');
  await expect(page.getByTestId('step-workbench')).toContainText('Hello Ada (42)');
  await shot(page, 'b6-4-test-label');

  const runId = await runFlow(page, flowId, { name: 'Ada' });
  await saveRunAsCase(page, flowId, runId, 'Ada, whole flow', 'b6-5-suggested-checks');
  // The suite runs from Evals; the toolbar's Tests menu shows the results.
  await expect(await runAllInEvals(page)).toContainText('Passed');
  await shot(page, 'b6-6-run-all');
});

test('B7: failing run, fix, test step, run again, save the run as a case, run all', async ({ page }) => {
  test.setTimeout(180_000);
  await login(page);
  const stamp = Date.now();
  // `missing` is not on the item, so reading a key off it fails the step.
  const flowId = await createFlow(page, `bench B7 ${stamp}`, "{{ $json['missing']['deep'] }}");

  const run = await page.request.post(`/api/flows/${flowId}/test-run`, {
    headers: STUDIO,
    data: { input: { name: 'Grace' } },
  });
  expect(run.status(), await run.text()).toBe(202);
  const runId = (await run.json()).id;
  await expect
    .poll(async () => (await (await page.request.get(`/api/runs/${runId}`)).json()).status, {
      timeout: 60_000,
    })
    .toBe('failed');

  /* Run view modes: a linked run opens read-only, on the definition that ran.
     Fixing it is editing the draft with its data — the chip's ▾ says so. */
  await page.goto(`/flows/${flowId}/edit?run=${runId}`);
  await expect(page.getByText('Read-only', { exact: true })).toBeVisible();
  await expect(page.getByTestId('save-status')).toHaveCount(0);
  await page.getByRole('button', { name: 'Run details' }).click();
  await page.getByRole('menuitem', { name: 'Edit the draft with this data' }).click();
  await expect(page).toHaveURL(/[?&]mode=edit/);
  await expect(page.getByTestId('save-status')).toBeVisible();
  await openStep(page, 'label');
  await expect(page.getByTestId('output-status')).toContainText('Failed');
  await shot(page, 'b7-1-failed');

  // Fix: the Settings pane is ParamPanel; set the field to a valid expression.
  // The value is a pill editor ("Input · missing.deep"). Click its empty end,
  // not the pill: the pill is an atomic, unselectable chip, and a click on it
  // focuses the editor without a caret, so ⌘A selects the page instead.
  const field = page.getByTestId('step-workbench').getByLabel('Field value 1');
  const box = (await field.boundingBox())!;
  await field.click({ position: { x: box.width - 6, y: box.height / 2 } });
  await expect(field).toBeFocused();
  await page.keyboard.press('ControlOrMeta+a');
  await page.keyboard.type("{{ $json['greeting'] }}!");
  await page.keyboard.press('Tab');
  await shot(page, 'b7-2-fixed');

  await testStep(page);
  await expect(page.getByTestId('output-status')).toContainText('Succeeded');
  await expect(page.getByTestId('step-workbench')).toContainText('Hello Grace!');
  await shot(page, 'b7-3-test-ok');

  // The fix must be in the stored draft before the whole flow runs again.
  await expect
    .poll(
      async () =>
        JSON.stringify((await (await page.request.get(`/api/flows/${flowId}`)).json()).definition),
      { timeout: 15_000 },
    )
    .toContain("$json['greeting'] }}!");
  const fixedRun = await runFlow(page, flowId, { name: 'Grace' });
  await saveRunAsCase(page, flowId, fixedRun, 'Grace, after the fix', 'b7-4-suggested-checks');
  await expect(await runAllInEvals(page)).toContainText('Passed');
  await shot(page, 'b7-5-run-all');
});

test('B9: install a template with tests, open on its first case, run all green', async ({ page }) => {
  test.setTimeout(180_000);
  await login(page);

  await page.goto('/templates/official/invoice-reminders');
  await expect(page.getByText(/^·?\s*Comes with tests$/)).toBeVisible();
  await expect(page.getByText(/Tests:.*Invoice reminders tests · 3 cases/)).toBeVisible();
  await shot(page, 'b9-1-detail');

  await page.getByRole('button', { name: 'Install' }).click();
  await page.getByRole('button', { name: 'Install as drafts' }).click();
  await expect(page.getByText('Template installed')).toBeVisible();
  await page.getByRole('link', { name: /Open .invoice-reminders. on the canvas/ }).click();
  await page.waitForURL(/\/flows\/[^/]+\/edit\?case=/);

  await expect(page.getByTestId('tests-menu')).toContainText('Overdue invoice sends a reminder');
  await shot(page, 'b9-2-test-with');

  // The send step dry-runs in a test, and its Sent record is what the checks read.
  const strip = await runAllInEvals(page, true);
  await expect(strip).toContainText('Customer has no email');
  await expect(strip.getByText('Passed', { exact: true })).toHaveCount(3);
  await expect(strip).not.toContainText('Failed');
  await shot(page, 'b9-3-run-all');
});

test('B10: a case keeps the settings it ran with, and says when it no longer fits', async ({ page }) => {
  // test-case-configuration K1–K7.
  test.setTimeout(180_000);
  await login(page);
  const stamp = Date.now();
  const flowId = await createFlow(page, `bench B10 ${stamp}`, "{{ $json['greeting'] }}");
  const runId = await runFlow(page, flowId, { name: 'Ada' });

  // The workflow moves on after the run: `label` is set up differently now.
  const changed = definition("{{ $json['greeting'] }}!");
  const put = await page.request.put(`/api/flows/${flowId}`, { headers: STUDIO, data: { definition: changed } });
  expect(put.status(), await put.text()).toBe(200);

  await page.goto(`/flows/${flowId}/edit?run=${runId}`);
  await page.getByRole('button', { name: 'Save as test case' }).click();
  await page.getByLabel('Test case name').fill('Ada, as it ran');
  await page.getByRole('button', { name: 'Save test case' }).click();
  const keep = page.getByTestId('keep-config');
  // send-plan S10: the case pins the run's outputs and keeps no settings
  // unless asked; a deliberate override is still a choice here.
  await expect(keep.getByRole('radio', { name: /Follow the workflow/ })).toBeChecked();
  await expect(keep).toContainText('1 step now set up differently');
  await keep.getByRole('radio', { name: /Keep only what differs/ }).click();
  await shot(page, 'b10-1-keep-config');
  await page.getByRole('button', { name: 'Add these checks', exact: true }).click();
  await expect(keep).toBeHidden();

  const suites = async () => (await (await page.request.get(`/api/flows/${flowId}/eval-suites`)).json()).own.cases;
  const saved = (await suites()).find((c: { name: string }) => c.name === 'Ada, as it ran');
  expect(saved.fixture.overrides).toEqual({ label: { fields: { label: "{{ $json['greeting'] }}" } } });

  // Now the step the case keeps settings for is deleted from the workflow.
  const without = definition("{{ $json['greeting'] }}!");
  without.nodes = without.nodes.filter((node) => node.id !== 'label');
  without.connections = without.connections.filter((c) => c.to_node !== 'label');
  without.nodes_in_order = ['start', 'seed'];
  expect((await page.request.put(`/api/flows/${flowId}`, { headers: STUDIO, data: { definition: without } })).status()).toBe(200);
  const refused = await page.request.post(`/api/flows/${flowId}/run-plan`, { headers: STUDIO, data: { case_id: saved.id } });
  expect(refused.status()).toBe(409);
  expect((await refused.json()).error.code).toBe('case_incompatible');

  await page.goto(`/flows/${flowId}/edit`);
  await page.getByTestId('tests-menu').click();
  await page.getByTestId('case-chip').filter({ hasText: 'Ada, as it ran' }).click();
  const notice = page.getByRole('dialog', { name: /doesn’t fit the workflow/ });
  await expect(notice).toContainText('no step label any more');
  await shot(page, 'b10-2-doesnt-fit');
  // Fixed where test cases are managed: the Evals page, opened on the case.
  await notice.getByRole('button', { name: 'Fix in Evals' }).click();
  const editor = page.getByTestId('flow-case-editor');
  await editor.getByRole('button', { name: 'Remove this step from the test case' }).click();
  await page.getByRole('button', { name: 'Save test case' }).click();
  await expect(editor).toBeHidden();

  await expect.poll(async () => (await suites()).find((c: { id: string }) => c.id === saved.id).issues).toEqual([]);
  const planned = await page.request.post(`/api/flows/${flowId}/run-plan`, { headers: STUDIO, data: { case_id: saved.id } });
  expect(planned.status(), await planned.text()).toBe(200);
});
