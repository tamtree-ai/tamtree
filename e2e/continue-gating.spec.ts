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
