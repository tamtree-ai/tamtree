import { expect, test, type Page } from '@playwright/test';
import { runDraft } from './run-draft';

const EMAIL = 'dev@tamtree.local';
const PASSWORD = 'tamtree dev sandbox';
const CSRF = { 'X-Tamtree-Client': 'studio' };
const SHOT_DIR = '/tmp/phase0-shots';

const SETTINGS = { retry_on_fail: false, max_retries: 3, on_error: 'stop', timeout_s: null };
function step(id: string, type: string, params: Record<string, unknown>, x: number, y: number) {
  return { id, type, type_version: 1, params, position: [x, y], settings: SETTINGS, credentials: {} };
}
const GEN_CODE = 'items = [{"json": {"id": i, "name": "row-" + str(i), "value": i * 3}} for i in range(500)]';
const TRANSFORM_CODE = 'items = [{"json": {"count": len(items)}}]';
const DEFINITION = {
  api_version: 'tamtree.dev/v1', flow_type: 'pipeline',
  nodes: [
    step('trigger', 'tamtree.manual_trigger', {}, 40, 160),
    step('gen', 'tamtree.code', { language: 'python', code: GEN_CODE, input_data: [], network: 'off', timeout_s: 30 }, 280, 160),
    step('transform', 'tamtree.code', { language: 'python', code: TRANSFORM_CODE, input_data: [], network: 'off', timeout_s: 30 }, 520, 160),
  ],
  connections: [
    { from_node: 'trigger', from_port: 'main', to_node: 'gen', to_port: 'main' },
    { from_node: 'gen', from_port: 'main', to_node: 'transform', to_port: 'main' },
  ],
  nodes_in_order: ['trigger', 'gen', 'transform'],
};
const tile = (page: Page, id: string) => page.locator(`.react-flow__node[data-id="${id}"]`);

test('probe dark mode', async ({ page }) => {
  test.setTimeout(120_000);
  const consoleErrors: string[] = [];
  page.on('console', (m) => { if (m.type() === 'error') consoleErrors.push(m.text()); });

  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  const flowId = page.url().match(/flows\/([^/]+)\/edit/)![1];
  const put = await page.request.put(`/api/flows/${flowId}`, { headers: CSRF, data: { definition: DEFINITION } });
  expect(put.ok()).toBeTruthy();
  await page.reload();
  await expect(tile(page, 'transform')).toBeVisible();
  await runDraft(page);
  await expect(page.getByRole('status').filter({ hasText: 'Run finished' }).first()).toBeVisible({ timeout: 60_000 });

  // Switch to dark BEFORE opening anything — it's in the canvas toolbar's
  // "More actions" (⋯) overflow menu, not a topbar toggle on this page.
  await page.getByRole('button', { name: 'More actions' }).click();
  await page.getByRole('menuitem', { name: 'Dark theme' }).click();
  await page.waitForTimeout(300);

  await tile(page, 'transform').click();
  const panel = page.locator('aside').filter({ has: page.getByTestId('code-editor') });
  await expect(panel).toBeVisible();
  await page.screenshot({ path: `${SHOT_DIR}/dark-1-panel.png` });

  const insertBtn = panel.getByRole('button', { name: 'Insert data your code can read' });
  await insertBtn.click();
  await page.waitForTimeout(200);
  await page.screenshot({ path: `${SHOT_DIR}/dark-2-datareference.png` });
  await page.keyboard.press('Escape');

  const disclosure = panel.getByText('Returned items → expected shape');
  await disclosure.first().click();
  await page.screenshot({ path: `${SHOT_DIR}/dark-3-inlinedisclosure.png` });

  await page.screenshot({ path: `${SHOT_DIR}/dark-4-cardbadges.png` });

  await panel.locator('.cm-content').click();
  await page.keyboard.press('Control+End');
  await page.keyboard.type("\nitems[0]['");
  await page.waitForTimeout(400);
  await page.screenshot({ path: `${SHOT_DIR}/dark-5-completion.png` });

  console.log('console errors so far:', consoleErrors.length);
  for (const e of consoleErrors) console.log('ERR:', e);
});
