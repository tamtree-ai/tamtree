/**
 * Workbench redesign UX1–UX4: the step drawer on a Google Sheets · Find records
 * step, tested once, in light and dark. Needs the dev DB's Google service
 * account and a sheet it can read (set TAMTREE_E2E_SHEET).
 * `SHOT_DIR=… npx playwright test workbench-redesign-shots.spec.ts`
 */
import { expect, type Page, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOT_DIR = process.env.SHOT_DIR;
const STUDIO = { 'X-Tamtree-Client': 'studio' };
/** A sheet the e2e service account can read; the test skips without one. */
const SHEET = process.env.TAMTREE_E2E_SHEET;

async function shot(page: Page, name: string) {
  if (SHOT_DIR) await page.screenshot({ path: `${SHOT_DIR}/${name}.png` });
}

test('the redesigned workbench on Find records, light and dark', async ({ page }) => {
  test.skip(!SHEET, 'set TAMTREE_E2E_SHEET to a sheet the service account can read');
  test.setTimeout(180_000);
  await page.setViewportSize({ width: 1600, height: 960 });
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  const credentials = await (await page.request.get('/api/credentials')).json();
  const account = (credentials.items as Array<{ id: string; type: string }>).find(
    (entry) => entry.type === 'google_service_account',
  );
  test.skip(!account, 'needs a Google service account in the dev DB');

  const created = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: {
      name: `redesign shots ${Date.now()}`,
      definition: {
        api_version: 'tamtree.dev/v1',
        flow_type: 'pipeline',
        nodes: [
          { id: 'topic', type: 'tamtree.manual_trigger', position: [0, 0] },
          {
            id: 'records_find_1',
            type: 'tamtree.records_find',
            position: [260, 0],
            params: {
              source: 'google_sheets',
              location: { spreadsheet: SHEET, sheet: 'Sheet1' },
              filters: [{ column: 'Status', op: 'ne', value: 'DONE' }],
              match: 'all',
              limit: 1,
            },
            credentials: { google_service_account: account!.id },
          },
        ],
        connections: [{ from_node: 'topic', to_node: 'records_find_1' }],
        nodes_in_order: ['topic', 'records_find_1'],
      },
    },
  });
  expect(created.status(), await created.text()).toBe(201);
  const flowId = (await created.json()).id;
  await page.goto(`/flows/${flowId}/edit`);

  await page.locator('.react-flow__node', { hasText: 'records_find_1' }).first().click();
  await page.keyboard.press('Enter');
  const bench = page.getByTestId('step-workbench');
  await expect(bench).toBeVisible();

  // UX1: the title is the action; the id is the secondary line.
  await expect(page.getByTestId('step-action-title')).toHaveText('Google Sheets · Find records');
  await expect(page.getByRole('button', { name: /Rename this step \(currently records_find_1\)/ })).toBeVisible();
  await expect(page.getByTestId('step-breadcrumb')).toContainText('records_find_1');
  // UX4 S5: the summary of what it will do.
  await expect(page.getByTestId('step-summary')).toContainText('Sheet1');
  // UX2 S3: the connection's state.
  await expect(page.getByTestId('connection-status')).toBeVisible();
  // UX2 L1: no Tests band in the drawer.
  await expect(bench.getByTestId('case-strip')).toHaveCount(0);

  await page.getByTestId('test-step').click();
  await expect(page.getByTestId('output-status')).toContainText(/Succeeded|Failed/, { timeout: 60_000 });
  await page.waitForTimeout(800);
  await shot(page, 'redesign-light');

  await page.evaluate(() => {
    localStorage.setItem('tamtree-theme-choice', 'dark');
    document.documentElement.setAttribute('data-theme', 'dark');
  });
  await page.waitForTimeout(500);
  await shot(page, 'redesign-dark');
  await page.evaluate(() => {
    localStorage.removeItem('tamtree-theme-choice');
    document.documentElement.removeAttribute('data-theme');
  });
});
