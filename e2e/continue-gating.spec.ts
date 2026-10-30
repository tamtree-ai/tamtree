/**
 * Continue gating (`changes/2026-10-30-continue-gating`): Continue from here
 * never runs a step before the one it names.
 *
 * Settings → Render (fails) → Script → Upload. The first run fails at Render,
 * so Script's input was never recorded. On that run's data, Continue from
 * Script is blocked: the panel holds its run button, says Render has no saved
 * output, and offers Start at render instead. Start at grays out Script and
 * Upload. Starting at Render runs from Render: Settings is reused, nothing
 * before Render executes.
 *
 * Two more: on a run where an If went the other way, Continue on the untaken
 * branch says the If sent nothing to it; and with no data, Continue keeps its
 * start and is blocked, while Test step is not gated.
 *
 * Nothing sends: Render is a GET to a host that never resolves, and Upload
 * previews. Drives a running dev stack (`make infra`, API + Vite,
 * `tamtree worker` on this branch).
 */

import { expect, type Page, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOT_DIR = process.env.SHOT_DIR;
const STUDIO = { 'X-Tamtree-Client': 'studio' };

const definition = {
  api_version: 'tamtree.dev/v1',
  flow_type: 'pipeline',
  nodes: [
    { id: 'start', type: 'tamtree.manual_trigger', position: [0, 0] },
    { id: 'settings', type: 'tamtree.set', position: [240, 0], params: { fields: { quality: 'final' } } },
    {
      id: 'render',
      type: 'tamtree.http_request',
      position: [480, 0],
      params: { method: 'GET', url: 'https://render.example.invalid/cut' },
    },
    { id: 'script', type: 'tamtree.set', position: [720, 0], params: { fields: { text: 'cut' } } },
    {
      id: 'upload',
      type: 'tamtree.http_request',
      position: [960, 0],
      params: { method: 'POST', url: 'https://videos.example.invalid/upload', body: { from: 'script' } },
    },
  ],
  connections: [
    { from_node: 'start', to_node: 'settings' },
    { from_node: 'settings', to_node: 'render' },
    { from_node: 'render', to_node: 'script' },
    { from_node: 'script', to_node: 'upload' },
  ],
  nodes_in_order: ['start', 'settings', 'render', 'script', 'upload'],
};

const branching = {
  api_version: 'tamtree.dev/v1',
  flow_type: 'pipeline',
  nodes: [
    { id: 'start', type: 'tamtree.manual_trigger', position: [0, 0] },
    { id: 'contact', type: 'tamtree.set', position: [240, 0], params: { fields: { email: '' } } },
    { id: 'has_email', type: 'tamtree.if', position: [480, 0], params: { condition: "{{ $json['email'] != '' }}" } },
    { id: 'draft_mail', type: 'tamtree.set', position: [720, -100], params: { fields: { to: 'x' } } },
    { id: 'log_mail', type: 'tamtree.set', position: [960, -100], params: { fields: { done: true } } },
    { id: 'skip', type: 'tamtree.set', position: [720, 100], params: { fields: { skipped: true } } },
  ],
  connections: [
    { from_node: 'start', to_node: 'contact' },
    { from_node: 'contact', to_node: 'has_email' },
    { from_node: 'has_email', from_port: 'true', to_node: 'draft_mail' },
    { from_node: 'draft_mail', to_node: 'log_mail' },
    { from_node: 'has_email', from_port: 'false', to_node: 'skip' },
  ],
  nodes_in_order: ['start', 'contact', 'has_email', 'draft_mail', 'log_mail', 'skip'],
};

async function login(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

async function shot(page: Page, name: string) {
  if (SHOT_DIR) await page.screenshot({ path: `${SHOT_DIR}/${name}.png` });
}

async function latestRun(page: Page, flowId: string, not?: string): Promise<string> {
  let id = '';
  await expect
    .poll(async () => {
      const listed = await page.request.get(`/api/runs?flow_id=${flowId}&limit=5`);
      const items = ((await listed.json()).items ?? []) as Array<{ id: string }>;
      id = items.find((item) => item.id !== not)?.id ?? '';
      return id;
    })
    .not.toBe('');
  return id;
}

test('continue gating: a start that needs an unrecorded step is blocked, and starting there runs nothing before it', async ({
  page,
}) => {
  test.setTimeout(240_000);
  await login(page);
  const created = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `continue gating ${Date.now()}`, definition },
  });
  expect(created.status(), await created.text()).toBe(201);
  const flowId = (await created.json()).id as string;
  await page.goto(`/flows/${flowId}/edit`);

  // The first run fails at Render, so Script and Upload never run.
  await page.getByRole('button', { name: 'Run draft…', exact: true }).click();
  const panel = page.getByTestId('run-plan-panel');
  await expect(panel).toBeVisible();
  await page.getByTestId('run-plan-run').click();
  await expect(page.getByTestId('run-plan-result')).toContainText('Failed', { timeout: 90_000 });
  const firstRun = await latestRun(page, flowId);
  await page.getByRole('button', { name: 'Close the run plan' }).click();

  // On that run's data, Continue from Script is blocked, with a fix.
  await page.goto(`/flows/${flowId}/edit?run=${firstRun}&mode=edit`);
  await page.locator('.react-flow__node', { hasText: 'script' }).first().click();
  await page.keyboard.press('Enter');
  await page.getByTestId('continue-from-here').click();
  await expect(panel).toBeVisible();
  const blocked = page.getByTestId('run-plan-blocked');
  await expect(blocked).toContainText('render has no saved output');
  await expect(page.getByTestId('run-plan-run')).toBeDisabled();
  await shot(page, 'gating-1-blocked');

  // Start at grays out every start that needs Render.
  await page.getByRole('combobox', { name: 'Start at' }).click();
  await expect(page.getByRole('option', { name: /upload/ })).toHaveAttribute('aria-disabled', 'true');
  await expect(page.getByRole('option', { name: /render/ })).not.toHaveAttribute('aria-disabled');
  await page.keyboard.press('Escape');

  // Start at render instead: the run starts there, and Settings is reused.
  await page.getByTestId('run-plan-start-instead').click();
  await expect(blocked).toHaveCount(0);
  await expect(page.getByTestId('run-plan-before-summary')).toContainText(`reused from run #${firstRun.slice(-6)}`);
  await expect(page.getByTestId('run-plan-run')).toBeEnabled();
  await shot(page, 'gating-2-start-instead');
  await page.getByTestId('run-plan-run').click();
  await expect(page.getByTestId('run-plan-result')).toContainText('Failed', { timeout: 90_000 });

  // Nothing before Render executed.
  const second = await latestRun(page, flowId, firstRun);
  const steps = (await (await page.request.get(`/api/runs/${second}/steps`)).json()).items as Array<{
    node_id: string;
    origin: string;
  }>;
  const executed = steps.filter((step) => step.origin === 'executed').map((step) => step.node_id);
  expect(executed).toEqual(['render']);
});

async function createFlow(page: Page, name: string, definition: unknown): Promise<string> {
  const created = await page.request.post('/api/flows', { headers: STUDIO, data: { name: `${name} ${Date.now()}`, definition } });
  expect(created.status(), await created.text()).toBe(201);
  return (await created.json()).id as string;
}

async function runWholeDraft(page: Page, flowId: string, expectText: string): Promise<string> {
  await page.goto(`/flows/${flowId}/edit`);
  await page.getByRole('button', { name: 'Run draft…', exact: true }).click();
  await expect(page.getByTestId('run-plan-panel')).toBeVisible();
  await page.getByTestId('run-plan-run').click();
  await expect(page.getByTestId('run-plan-result')).toContainText(expectText, { timeout: 90_000 });
  return latestRun(page, flowId);
}

async function continueFrom(page: Page, step: string) {
  await page.locator('.react-flow__node', { hasText: step }).first().click();
  await page.keyboard.press('Enter');
  await page.getByTestId('continue-from-here').click();
  await expect(page.getByTestId('run-plan-panel')).toBeVisible();
}

test('continue gating: Continue on the If’s untaken branch says it sent nothing', async ({ page }) => {
  test.setTimeout(240_000);
  await login(page);
  const flowId = await createFlow(page, 'branch', branching);
  const run = await runWholeDraft(page, flowId, 'Finished');
  await page.goto(`/flows/${flowId}/edit?run=${run}&mode=edit`);
  await continueFrom(page, 'draft_mail');
  await expect(page.getByTestId('run-plan-blocked')).toContainText(`has_email sent nothing to this step`);
  await expect(page.getByTestId('run-plan-run')).toBeDisabled();
  await shot(page, 'v6-sent-nothing');
});

test('continue gating: with no data the start stays and is blocked; Test step is not gated', async ({ page }) => {
  test.setTimeout(240_000);
  await login(page);
  const flowId = await createFlow(page, 'no data', definition);
  await page.goto(`/flows/${flowId}/edit`);
  // (9) Test step on script with no data: enabled, says earlier steps run.
  await page.locator('.react-flow__node', { hasText: 'script' }).first().click();
  await page.keyboard.press('Enter');
  await expect(page.getByTestId('step-workbench')).toBeVisible();
  await expect(page.getByTestId('test-step')).toBeEnabled();
  await expect(page.getByTestId('test-step-plan')).toBeVisible();
  console.log('test step plan:', await page.getByTestId('test-step-plan').innerText());
  await shot(page, 'v7-test-step');
  // (5) Continue from script with no data: the start stays, blocked "no data".
  await page.getByTestId('continue-from-here').click();
  await expect(page.getByTestId('run-plan-panel')).toBeVisible();
  await expect(page.getByTestId('run-plan-data-from')).toContainText('No data');
  await expect(page.getByTestId('run-plan-start')).toContainText('script');
  await expect(page.getByTestId('run-plan-blocked')).toContainText('Pick a run or test case in Data from');
  await expect(page.getByTestId('run-plan-start-instead')).toHaveCount(0);
  await expect(page.getByTestId('run-plan-run')).toBeDisabled();
  await shot(page, 'v8-no-data');
});
