/**
 * Send plan (`changes/2026-10-26-send-plan`), browser-verified: one send
 * setting for every run button, known before the press, confirmed when it
 * would really send, and stated on the canvas while the run goes.
 *
 * The flow posts twice (voice → upload) to an address that is never reached:
 * every run here is a dry run, and the one that would send is cancelled at
 * the confirm. Drives a running dev stack (`make infra`, API + Vite,
 * `tamtree worker` on this branch).
 */

import { expect, type Page, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOT_DIR = process.env.SHOT_DIR;
const STUDIO = { 'X-Tamtree-Client': 'studio' };

const DEFINITION = {
  api_version: 'tamtree.dev/v1',
  flow_type: 'pipeline',
  nodes: [
    { id: 'start', type: 'tamtree.manual_trigger', position: [0, 0] },
    { id: 'topic', type: 'tamtree.set', position: [240, 0], params: { fields: { topic: 'tides' } } },
    {
      id: 'voice',
      type: 'tamtree.http_request',
      position: [480, 0],
      params: { method: 'POST', url: 'https://tts.example.invalid/speak', body: { text: "{{ $json['topic'] }}" } },
    },
    {
      id: 'upload',
      type: 'tamtree.http_request',
      position: [720, 0],
      params: { method: 'POST', url: 'https://videos.example.invalid/upload', body: { from: 'voice' } },
    },
  ],
  connections: [
    { from_node: 'start', to_node: 'topic' },
    { from_node: 'topic', to_node: 'voice' },
    { from_node: 'voice', to_node: 'upload' },
  ],
  nodes_in_order: ['start', 'topic', 'voice', 'upload'],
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

const tile = (page: Page, id: string) => page.locator('.react-flow__node', { hasText: id }).first();

test('send plan: all dry by default, previewed, stated while it runs, confirmed before it sends', async ({ page }) => {
  test.setTimeout(120_000);
  await login(page);
  const created = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `send plan ${Date.now()}`, definition: DEFINITION },
  });
  expect(created.status(), await created.text()).toBe(201);
  const flowId = (await created.json()).id as string;
  await page.goto(`/flows/${flowId}/edit`);

  // Before the press: the toolbar says all dry, and so does Run.
  const sends = page.getByTestId('send-plan').first();
  await expect(sends).toContainText('All dry');
  const run = page.getByRole('button', { name: 'Run draft', exact: true });
  await expect(run).toContainText('· dry');

  // Hovering Run paints the plan: both posts dry, upload gets voice's placeholder.
  await run.hover();
  await expect(tile(page, 'voice').getByTestId('tile-forecast')).toContainText('Dry run');
  await expect(tile(page, 'upload').getByTestId('tile-placeholder')).toContainText('Gets placeholder from voice');
  await shot(page, 'send-plan-1-preview');

  // A dry run starts without asking, and the banner says so for the whole run.
  await run.click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  const banner = page.getByTestId('run-mode-banner');
  await expect(banner).toContainText('Dry run');
  await expect(banner).toContainText('nothing was sent', { timeout: 60_000 });
  await expect(banner).not.toHaveAttribute('data-running');
  await expect(tile(page, 'voice').getByTestId('tile-dry-run')).toBeVisible();
  await expect(page.getByTestId('run-chip-dry-run')).toContainText('Dry run');
  await shot(page, 'send-plan-2-dry-run-done');

  // From voice's panel: Live up to here, then Continue asks first, naming voice only.
  await tile(page, 'voice').click();
  await page.keyboard.press('Enter');
  const bench = page.getByTestId('step-workbench');
  await expect(bench).toBeVisible();
  // The run controls sit in the workbench's bar, above its panes.
  const bar = page.getByTestId('workbench-bar');
  await bar.getByTestId('send-plan').click();
  await page.getByTestId('send-plan-popover').getByRole('button', { name: 'Live up to here' }).click();
  await expect(bar.getByTestId('send-plan')).toContainText('Live up to here');
  await page.keyboard.press('Escape');
  // (The toolbar shares the one setting, but while a run is on screen it has
  // no Run draft to say so; `send-plan.test.ts` covers the sharing.)

  await bar.getByTestId('continue-from-here').click();
  const confirm = page.getByRole('dialog');
  await expect(confirm).toContainText('Send for real?');
  await expect(confirm.getByTestId('send-confirm')).toContainText('voice');
  await expect(confirm.getByTestId('send-confirm')).toContainText('POST tts.example.invalid');
  await expect(confirm.getByTestId('send-confirm')).toContainText('upload stays dry.');
  await shot(page, 'send-plan-3-confirm');
  await confirm.getByRole('button', { name: /cancel/i }).click();
  await expect(confirm).toHaveCount(0);
});
