/**
 * toolbar-modes (`changes/2026-11-02-toolbar-modes`, TB9), browser-verified:
 * a workflow published with "Activate after publishing" unticked is live but
 * off, and the toolbar says so — the live chip turns amber and offers
 * Activate; one click turns it green. Then, with a test case picked, the bar
 * becomes the case's: the case chip and Run all tests.
 *
 * Nothing fires: the schedule is yearly, and the flow is switched on for only
 * as long as the spec runs. Drives a running dev stack (`make infra`, API +
 * Vite, `tamtree worker`).
 */

import { expect, type Page, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const STUDIO = { 'X-Tamtree-Client': 'studio' };

const definition = {
  api_version: 'tamtree.dev/v1',
  flow_type: 'pipeline',
  nodes: [
    {
      id: 'schedule_1',
      type: 'tamtree.schedule_trigger',
      position: [0, 0],
      params: { cron: '0 0 1 1 *' },
    },
    {
      id: 'set_1',
      type: 'tamtree.set',
      position: [240, 0],
      params: { fields: { text: 'hello' } },
    },
  ],
  connections: [{ from_node: 'schedule_1', to_node: 'set_1' }],
  nodes_in_order: ['schedule_1', 'set_1'],
};

async function login(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

test('publish without activating: amber chip, Activate, green chip; case mode runs all tests', async ({
  page,
}) => {
  test.setTimeout(120_000);
  await login(page);

  const created = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `toolbar modes ${Date.now()}`, definition },
  });
  expect(created.status(), await created.text()).toBe(201);
  const flowId = (await created.json()).id as string;

  try {
    await page.goto(`/flows/${flowId}/edit`);
    const chip = page.getByTestId('live-status-chip');
    await expect(chip).toContainText('Not published yet');

    // TB7: the first publish asks, ticked; untick it.
    await page.getByRole('button', { name: 'Publish', exact: true }).click();
    await expect(page.getByRole('heading', { name: 'Publish as v1' })).toBeVisible();
    const activateBox = page.getByRole('checkbox', { name: /Activate after publishing/ });
    await expect(activateBox).toBeChecked();
    await expect(page.getByText('Schedule Trigger will run v1.')).toBeVisible();
    await activateBox.uncheck();
    await page.getByTestId('publish-confirm').click();

    // TB2: live but off, with a trigger that won't fire — amber, with Activate.
    await expect(chip).toHaveAttribute('data-status', 'inactive-triggers', { timeout: 30_000 });
    await chip.getByRole('button', { name: 'Activate', exact: true }).click();
    await expect(chip).toHaveAttribute('data-status', 'active', { timeout: 30_000 });
    await expect(chip.getByRole('button', { name: /v1 live · Active/ })).toBeVisible();
    await expect
      .poll(async () => (await (await page.request.get(`/api/flows/${flowId}`)).json()).is_active)
      .toBe(true);

    // TB5: a picked case puts its chip and Run all tests in the bar.
    const saved = await page.request.post(`/api/flows/${flowId}/test-cases`, {
      headers: STUDIO,
      data: {
        name: 'smoke',
        fixture: { v: 1, scope: { kind: 'flow' }, trigger: { items: [{ json: {} }] } },
      },
    });
    expect(saved.status(), await saved.text()).toBe(201);
    const caseId = (await saved.json()).id as string;
    await page.goto(`/flows/${flowId}/edit?case=${caseId}`);
    await expect(page.getByTestId('tests-menu')).toContainText('smoke');
    await expect(page.getByRole('button', { name: 'Run all tests' })).toBeVisible();
  } finally {
    // Leave no schedule armed in the dev workspace.
    await page.request.post(`/api/flows/${flowId}/deactivate`, { headers: STUDIO });
  }
});
