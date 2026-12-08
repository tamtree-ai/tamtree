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
const DEFINITION = {
  api_version: 'tamtree.dev/v1', flow_type: 'pipeline',
  nodes: [
    step('trigger', 'tamtree.manual_trigger', {}, 40, 160),
    step('gen', 'tamtree.code', { language: 'python', code: GEN_CODE, input_data: [], network: 'off', timeout_s: 30 }, 280, 160),
  ],
  connections: [{ from_node: 'trigger', from_port: 'main', to_node: 'gen', to_port: 'main' }],
  nodes_in_order: ['trigger', 'gen'],
};
const tile = (page: Page, id: string) => page.locator(`.react-flow__node[data-id="${id}"]`);

test('probe500: 500-row render only', async ({ page }) => {
  test.setTimeout(90_000);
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
  await expect(tile(page, 'gen')).toBeVisible();

  await runDraft(page);
  await expect(page.getByRole('status').filter({ hasText: 'Run finished' }).first()).toBeVisible({ timeout: 60_000 });

  await tile(page, 'gen').click();
  await page.waitForTimeout(500);
  const footer = page.getByText(/Showing \d+ of \d+ items/);
  console.log('footer visible (bottom run panel):', await footer.isVisible().catch(() => false));
  if (await footer.count()) console.log('footer text:', await footer.first().innerText());
  await page.screenshot({ path: `${SHOT_DIR}/probe500-footer.png` });

  // now via the code workspace, same question
  await page.locator('aside').filter({ has: page.getByTestId('code-editor') }).locator('.cm-content').click();
  await page.keyboard.press('ControlOrMeta+e');
  const workspace = page.getByLabel('Code workspace for gen');
  await expect(workspace).toBeVisible();
  await workspace.getByRole('button', { name: /Run step|Run code/ }).click().catch(() => {});
  await page.waitForTimeout(2000);
  const wsFooter = workspace.getByText(/Showing \d+ of \d+ items/);
  console.log('workspace footer visible:', await wsFooter.isVisible().catch(() => false));
  if (await wsFooter.count()) console.log('workspace footer text:', await wsFooter.first().innerText());
  await page.screenshot({ path: `${SHOT_DIR}/probe500-workspace-output.png` });
  console.log('page alive:', await page.evaluate(() => document.title));
});
