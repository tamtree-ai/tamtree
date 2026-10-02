/**
 * cloud-functions F1 — what only a browser can answer about the Cloud Function
 * step and its AWS role connection.
 *
 * - **"Call your function" asks once per connection.** The first run on a
 *   connection opens the confirmation; Cancel starts nothing; confirming starts
 *   the editor's test-run; the next press does not ask. The run itself fails
 *   (the connection has no role ARN) — what is asserted is that it was *sent*.
 * - **Gated fields sit on their cards** (the `3ac0cfb2` fix), at every width.
 * - **An AWS role connection saves before its role exists**, lands on its
 *   edit page, and the setup names the role per connection.
 *
 * Screenshots go to `SHOT_DIR` (default `test-results/cloud-functions-f1`) at
 * 1440/1024/430 in both themes.
 */

import { expect, test, type Browser, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const CSRF = { 'X-Tamtree-Client': 'studio' };
const SHOTS = process.env.SHOT_DIR ?? 'test-results/cloud-functions-f1';
const WIDTHS = [1440, 1024, 430] as const;
const SCHEMES = ['light', 'dark'] as const;

const SETTINGS = { retry_on_fail: false, max_retries: 3, on_error: 'stop', timeout_s: null };

function step(id: string, type: string, params: Record<string, unknown>, x: number, credentials = {}) {
  return { id, type, type_version: 1, params, position: [x, 160], settings: SETTINGS, credentials };
}

async function signIn(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

/** An `aws_role` connection with no role ARN — the save the manual run could not make. */
async function roleConnection(page: Page): Promise<string> {
  const response = await page.request.post('/api/credentials', {
    headers: CSRF,
    data: { name: `F1 role ${Date.now()}`, type: 'aws_role', data: { region: 'ap-southeast-2' } },
  });
  expect(response.status(), await response.text()).toBe(201);
  return (await response.json()).id as string;
}

async function openFlow(page: Page, credentialId: string) {
  const definition = {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes: [
      step('trigger', 'tamtree.manual_trigger', {}, 40),
      step(
        'call',
        'tamtree.cloud_function',
        { provider: 'aws_lambda', region: 'ap-southeast-2', function: 'tamtree-hello', mode: 'envelope' },
        280,
        { aws_role: credentialId },
      ),
    ],
    connections: [{ from_node: 'trigger', from_port: 'main', to_node: 'call', to_port: 'main' }],
    nodes_in_order: ['trigger', 'call'],
    pinned_data: { trigger: [{ json: { n: 1 }, binary: null }] },
  };
  const created = await page.request.post('/api/flows', {
    headers: CSRF,
    data: { name: `cloud-functions F1 ${Date.now()}`, definition },
  });
  expect(created.status(), await created.text()).toBe(201);
  const flowId = (await created.json()).id as string;
  await page.goto(`/flows/${flowId}/edit`);
  const tile = page.locator('.react-flow__node[data-id="call"]');
  await expect(tile).toBeVisible();
  await tile.click();
  // Selecting a tile no longer opens the panel; "Configure step" does.
  await page.getByRole('button', { name: 'Configure step' }).click();
  return flowId;
}

test('Call your function asks once per connection, and Cancel sends nothing', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await signIn(page);
  const credentialId = await roleConnection(page);
  await openFlow(page, credentialId);

  const testRuns: string[] = [];
  page.on('request', (request) => {
    if (request.method() === 'POST' && request.url().includes('/test-run')) testRuns.push(request.url());
  });

  const call = page.getByRole('button', { name: 'Call your function' });
  await expect(call).toBeVisible();
  await expect(page.getByRole('button', { name: 'Run from here' })).toHaveCount(0);

  await call.click();
  const dialog = page.getByRole('dialog', { name: 'Call your real function?' });
  await expect(dialog).toBeVisible();
  await expect(dialog).toContainText('may be billed');
  await dialog.getByRole('button', { name: 'Cancel' }).click();
  await expect(dialog).toBeHidden();
  await page.waitForTimeout(500);
  expect(testRuns).toHaveLength(0);

  await call.click();
  await dialog.getByRole('button', { name: 'Call your function' }).click();
  await expect.poll(() => testRuns.length).toBe(1);

  // Wait out the first run so the button is enabled again, then press it: no dialog.
  await expect(call).toBeEnabled({ timeout: 30_000 });
  await call.click();
  await expect.poll(() => testRuns.length, { timeout: 10_000 }).toBe(2);
  await expect(dialog).toBeHidden();
});

async function shootPanel(browser: Browser, width: number, scheme: 'light' | 'dark') {
  const context = await browser.newContext({ viewport: { width, height: 900 }, colorScheme: scheme });
  const page = await context.newPage();
  await signIn(page);
  const credentialId = await roleConnection(page);
  await openFlow(page, credentialId);

  // Gated fields on their cards, not under the collapsed Advanced section.
  // The rework: Region is a list, Function a searchable one, and one
  // Connection list stands where the two AWS slots and "Your functions" were.
  await expect(page.getByRole('combobox', { name: 'Region' })).toContainText('ap-southeast-2');
  await expect(page.getByRole('combobox', { name: 'Function' })).toContainText('tamtree-hello');
  await expect(page.getByRole('combobox', { name: 'Connection' })).toBeVisible();
  await expect(page.getByText('Your functions')).toHaveCount(0);
  await expect(page.getByRole('button', { name: '+ Add input' })).toBeVisible();
  const call = page.getByRole('button', { name: 'Call your function' });
  await call.scrollIntoViewIfNeeded();
  await expect(call).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/${width}-${scheme}-1-panel.png` });

  await call.click();
  await expect(page.getByRole('dialog', { name: 'Call your real function?' })).toBeVisible();
  await page.waitForTimeout(600); // let the modal's enter transition finish
  await page.screenshot({ path: `${SHOTS}/${width}-${scheme}-2-confirm.png` });
  await page.getByRole('button', { name: 'Cancel' }).click();

  // The connection page: saved without a role ARN, with the setup naming the role.
  await page.goto(`/credentials/${credentialId}/edit`);
  await expect(page.getByText('Set up the role in AWS')).toBeVisible();
  await expect(page.getByText(/CAPABILITY_NAMED_IAM/)).toBeVisible();
  await expect(page.getByText(/--stack-name tamtree-functions-[0-9a-f]{8} /)).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/${width}-${scheme}-3-connection.png`, fullPage: true });
  await context.close();
}

for (const width of WIDTHS) {
  for (const scheme of SCHEMES) {
    test(`panel, confirmation and connection at ${width} ${scheme}`, async ({ browser }) => {
      await shootPanel(browser, width, scheme);
    });
  }
}

test('a new AWS role connection saves with no role ARN and opens its setup', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await signIn(page);
  await page.goto('/credentials/new');
  await page.locator('#cred-type').click();
  await page.getByRole('option', { name: 'AWS role' }).click();
  await page.getByLabel('Name').fill(`F1 new role ${Date.now()}`);
  const save = page.getByRole('button', { name: 'Save credential' });
  await expect(save).toBeEnabled();
  await page.screenshot({ path: `${SHOTS}/new-connection-form.png`, fullPage: true });
  await save.click();
  await page.waitForURL('**/credentials/*/edit');
  await expect(page.getByText('Set up the role in AWS')).toBeVisible();
});
