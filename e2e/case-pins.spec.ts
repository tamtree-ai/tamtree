/**
 * Test cases saved from a run (`changes/2026-10-26-send-plan`, batch D),
 * browser-verified: the case pins every step's output with the settings that
 * made it; with the case picked, a pinned step shows those settings
 * read-only and says when the draft has moved on; Edit confirms what differs
 * and which pinned steps after it go with it; Use my draft settings unpins
 * them, and Test step then runs the draft's code.
 *
 * Nothing here sends: the flow is a Code step and a Set step. Drives a
 * running dev stack (`make infra`, API + Vite, `tamtree worker` on this
 * branch, both from the same folder).
 */

import { expect, type Page, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOT_DIR = process.env.SHOT_DIR;
const STUDIO = { 'X-Tamtree-Client': 'studio' };

const code = (sum: string) => `items = [{"json": {"sum": ${sum}}}]`;

const definition = (sum: string) => ({
  api_version: 'tamtree.dev/v1',
  flow_type: 'pipeline',
  nodes: [
    { id: 'start', type: 'tamtree.manual_trigger', position: [0, 0] },
    {
      id: 'code_1',
      type: 'tamtree.code',
      position: [240, 0],
      params: { language: 'python', code: code(sum), input_data: [], network: 'off', timeout_s: 30 },
    },
    {
      id: 'draft_reminder',
      type: 'tamtree.set',
      position: [480, 0],
      params: { fields: { text: "Total {{ $json['sum'] }}" } },
    },
  ],
  connections: [
    { from_node: 'start', to_node: 'code_1' },
    { from_node: 'code_1', to_node: 'draft_reminder' },
  ],
  nodes_in_order: ['start', 'code_1', 'draft_reminder'],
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

async function openStep(page: Page, label: string) {
  await page.locator('.react-flow__node', { hasText: label }).first().click();
  await page.keyboard.press('Enter');
  await expect(page.getByTestId('step-workbench')).toBeVisible();
}

test('a case saved from a run pins its outputs; Edit unpins them and the draft runs', async ({ page }) => {
  test.setTimeout(180_000);
  await login(page);

  const created = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `case pins ${Date.now()}`, definition: definition('1 + 19') },
  });
  expect(created.status(), await created.text()).toBe(201);
  const flowId = (await created.json()).id as string;

  // A run of the draft, finished.
  const started = await page.request.post(`/api/flows/${flowId}/test-run`, { headers: STUDIO });
  expect(started.ok(), await started.text()).toBeTruthy();
  const runId = (await started.json()).id as string;
  await expect
    .poll(
      async () => {
        const response = await page.request.get(`/api/runs/${runId}`);
        return response.ok() ? ((await response.json()).status as string) : 'unknown';
      },
      { timeout: 60_000, intervals: [500, 1_000] },
    )
    .toBe('succeeded');

  // Saved as a case: every step pinned with its settings, nothing overridden.
  const saved = await page.request.post(`/api/flows/${flowId}/test-cases/from-run/${runId}`, {
    headers: STUDIO,
    data: { name: 'hhhhhhh' },
  });
  expect(saved.status(), await saved.text()).toBe(201);
  const testCase = await saved.json();
  expect(Object.keys(testCase.fixture.mocks).sort()).toEqual(['code_1', 'draft_reminder']);
  expect(testCase.fixture.mocks.code_1.recorded.params.code).toBe(code('1 + 19'));
  expect(testCase.fixture.overrides).toEqual({});

  // The workflow moves on after the case was saved.
  const put = await page.request.put(`/api/flows/${flowId}`, {
    headers: STUDIO,
    data: { definition: definition('1 + 20') },
  });
  expect(put.ok(), await put.text()).toBeTruthy();

  await page.goto(`/flows/${flowId}/edit?case=${testCase.id}`);
  await openStep(page, 'code_1');

  // Pinned: the recorded settings, read-only, and the drift named.
  const band = page.getByTestId('read-only-band');
  await expect(band).toContainText('pinned in “hhhhhhh”');
  await expect(band).toContainText('1 setting differs in the workflow now (code)');
  await expect(page.getByTestId('step-workbench')).toContainText('1 + 19');
  await shot(page, 'case-pins-1-read-only');

  // Edit: what differs, and the pinned step after it that goes with it.
  await band.getByTestId('case-pin-edit').click();
  const dialog = page.getByTestId('case-pin-edit-dialog');
  await expect(dialog.getByTestId('case-pin-drift')).toContainText('code');
  await expect(dialog.getByTestId('case-pin-following')).toContainText('draft_reminder');
  await expect(page.getByRole('dialog')).toContainText('Edits change the workflow, not this test case.');
  await shot(page, 'case-pins-2-confirm');

  await page.getByTestId('case-pin-unpin').click();
  await expect(page.getByTestId('read-only-band')).toHaveCount(0);

  // The case kept both recordings, unpinned.
  const suites = await (await page.request.get(`/api/flows/${flowId}/eval-suites`)).json();
  const after = suites.own.cases.find((candidate: { id: string }) => candidate.id === testCase.id);
  expect(after.fixture.mocks.code_1.replay).toBe(false);
  expect(after.fixture.mocks.draft_reminder.replay).toBe(false);
  expect(after.fixture.mocks.code_1.items).toEqual(testCase.fixture.mocks.code_1.items);

  // Test step runs the draft's code now.
  await page.getByTestId('test-step').click();
  await expect(page.getByTestId('output-status')).toContainText(/Succeeded|Failed/, { timeout: 30_000 });
  await expect(page.getByTestId('step-workbench')).toContainText('21');
  await shot(page, 'case-pins-3-draft-runs');
});
