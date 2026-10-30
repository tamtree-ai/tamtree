/**
 * Resume plan (`changes/2026-10-28-resume-plan`), browser-verified on
 * StickStage's shape: Settings → Script → Render (fails) → Upload (sends).
 *
 * Run draft… opens the run panel (pressed, and closes it again); the panel
 * runs, shows progress and the result, offers Resume from here on the failed
 * row and Save as test case. Settings is then changed (quality final → draft)
 * and the run resumed from Render with Settings reused anyway: the panel's
 * result names the run the reuse came from, and the run page says "reused
 * from run #x (changed since)". Test step's inline plan and its Send choice
 * are checked on the way.
 *
 * Nothing sends: Render is a GET to a host that never resolves (so it fails,
 * as StickStage's render did), and Upload previews. Drives a running dev stack
 * (`make infra`, API + Vite, `tamtree worker` on this branch).
 */

import { expect, type Page, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOT_DIR = process.env.SHOT_DIR;
const STUDIO = { 'X-Tamtree-Client': 'studio' };

const definition = (quality: string) => ({
  api_version: 'tamtree.dev/v1',
  flow_type: 'pipeline',
  nodes: [
    { id: 'start', type: 'tamtree.manual_trigger', position: [0, 0] },
    { id: 'settings', type: 'tamtree.set', position: [240, 0], params: { fields: { quality } } },
    {
      id: 'script',
      type: 'tamtree.set',
      position: [480, 0],
      params: { fields: { text: "A {{ $json['quality'] }} cut" } },
    },
    {
      id: 'render',
      type: 'tamtree.http_request',
      position: [720, 0],
      params: { method: 'GET', url: "https://render.example.invalid/{{ $json['text'] }}" },
    },
    {
      id: 'upload',
      type: 'tamtree.http_request',
      position: [960, 0],
      params: { method: 'POST', url: 'https://videos.example.invalid/upload', body: { from: 'render' } },
    },
  ],
  connections: [
    { from_node: 'start', to_node: 'settings' },
    { from_node: 'settings', to_node: 'script' },
    { from_node: 'script', to_node: 'render' },
    { from_node: 'render', to_node: 'upload' },
  ],
  nodes_in_order: ['start', 'settings', 'script', 'render', 'upload'],
});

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

const row = (page: Page, name: string) =>
  page.getByTestId('run-plan-row').filter({ hasText: new RegExp(name, 'i') }).first();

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

test('resume plan: the panel runs, resumes with a reuse it owns up to, and the run page says so', async ({ page }) => {
  test.setTimeout(240_000);
  await login(page);
  const created = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `resume plan ${Date.now()}`, definition: definition('final') },
  });
  expect(created.status(), await created.text()).toBe(201);
  const flowId = (await created.json()).id as string;
  await page.goto(`/flows/${flowId}/edit`);

  // R9: Run draft… is a toggle for the panel; the panel's button is the one that runs.
  const toolbarRun = page.getByRole('button', { name: 'Run draft…' });
  await toolbarRun.click();
  const panel = page.getByTestId('run-plan-panel');
  await expect(panel).toBeVisible();
  await expect(toolbarRun).toHaveAttribute('aria-pressed', 'true');
  await toolbarRun.click();
  await expect(panel).toHaveCount(0);
  await toolbarRun.click();
  await expect(panel).toBeVisible();
  await expect(row(page, 'upload').getByTestId('run-plan-source')).toContainText('Preview only');
  await shot(page, 'resume-1-plan');

  // run-presets: Send all sends every step that can; Safe defaults takes it back.
  const runButton = page.getByTestId('run-plan-run');
  const presets = page.getByTestId('run-plan-presets');
  await expect(presets).toContainText('Safe defaults');
  await presets.click();
  await page.getByTestId('run-plan-send-all').click();
  await expect(row(page, 'upload').getByTestId('run-plan-source')).toContainText('Send');
  await expect(runButton).toHaveText(/^Run draft · [1-9]\d* send$/);
  await expect(runButton).toHaveClass(/bg-danger/);
  await expect(presets).toContainText('Send all');
  await presets.click();
  await page.getByTestId('run-plan-safe-defaults').click();
  await expect(row(page, 'upload').getByTestId('run-plan-source')).toContainText('Preview only');
  await expect(runButton).toHaveText('Run draft');
  await expect(presets).toContainText('Safe defaults');

  // R8: progress, then the result; the failed row offers Resume from here.
  await page.getByTestId('run-plan-run').click();
  const result = page.getByTestId('run-plan-result');
  await expect(result).toContainText('Failed', { timeout: 90_000 });
  await expect(row(page, 'render').getByTestId('run-plan-resume-row')).toBeVisible();
  await expect(page.getByTestId('run-plan-save-case')).toBeVisible();
  await shot(page, 'resume-2-result');
  const firstRun = await latestRun(page, flowId);

  // R10: Save as test case from the panel.
  await page.getByTestId('run-plan-save-case').click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toContainText('Save this run as a test case');
  await dialog.getByRole('button', { name: 'Save test case' }).click();
  await expect(dialog).toContainText('Saved');
  await dialog.getByRole('button', { name: 'Skip checks' }).click();
  await expect(dialog).toHaveCount(0);

  // Back to plan keeps the panel, in its plan phase.
  await page.getByTestId('run-plan-replan').click();
  await expect(page.getByTestId('run-plan-run')).toBeVisible();

  // The author fixes Settings (quality final → draft), on the failed run's data.
  const saved = await page.request.put(`/api/flows/${flowId}`, {
    headers: STUDIO,
    data: { definition: definition('draft') },
  });
  expect(saved.status(), await saved.text()).toBe(200);
  await page.goto(`/flows/${flowId}/edit?run=${firstRun}&mode=edit`);

  // R9b: Test step's plan is inline, and Send is the step's own choice.
  await page.locator('.react-flow__node', { hasText: 'upload' }).first().click();
  await page.keyboard.press('Enter');
  await expect(page.getByTestId('step-workbench')).toBeVisible();
  await expect(page.getByTestId('test-step-plan')).toBeVisible();
  await expect(page.getByTestId('test-step-choice')).toContainText('Preview');
  await page.getByTestId('test-step-menu').click();
  await expect(page.getByRole('menuitem', { name: /Send for real/ })).toBeVisible();
  await page.keyboard.press('Escape');
  await shot(page, 'resume-3-test-step-plan');
  // Not Escape: with focus back on the Test step button, Escape leaves the drawer open.
  await page.getByRole('button', { name: 'Close the step panel' }).click();
  await expect(page.getByTestId('step-workbench')).toBeHidden();

  // Resume from Render: Settings has changed, but before the start every step
  // reuses, with nothing to pick (D16). Those rows fold into one line until
  // opened (continue-gating D10).
  await page.getByTestId('canvas-mode-resume').click();
  await expect(panel).toBeVisible();
  await expect(page.getByTestId('run-plan-before-summary')).toContainText('reused');
  await page.getByTestId('run-plan-before-summary').click();
  await expect(row(page, 'settings').getByTestId('run-plan-changed')).toBeVisible();
  for (const name of ['settings', 'script']) {
    const source = row(page, name).getByTestId('run-plan-source');
    await expect(source).toContainText('Reuse');
    await expect(source).toBeDisabled();
  }
  await expect(page.getByTestId('run-plan-run')).toBeEnabled();
  await shot(page, 'resume-4-resume-plan');
  await page.getByTestId('run-plan-run').click();
  await expect(result).toContainText('Failed', { timeout: 90_000 });
  await expect(result).toContainText(`reused from run #${firstRun.slice(-6)}`);
  await shot(page, 'resume-5-resume-result');

  // R10: the run page says where each stand-in came from, and owns the stale reuse.
  const resumed = await latestRun(page, flowId, firstRun);
  await page.goto(`/runs/${resumed}`);
  await page.locator('[role=treeitem][data-row-id="settings"]').first().click();
  await expect(page.getByTestId('step-usage').first()).toContainText(
    `reused from run #${firstRun.slice(-6)} (changed since)`,
  );
  await shot(page, 'resume-6-run-page');
});
