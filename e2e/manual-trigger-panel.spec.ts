/**
 * manual-trigger-panel (`changes/2026-10-26-manual-trigger-panel`), browser-verified.
 *
 * The Manual Trigger opens on its purpose card and a "Data it sends" table. With
 * no test case picked the table takes typed values (the trigger's pin), and a
 * run sends them as its input. Save as test case creates a case and picks it,
 * after which the table shows that case's values read-only. Add a trigger
 * opens the step catalogue.
 *
 * Drives a running dev stack (API + Vite on this branch). SHOT_DIR=… for
 * screenshots of each state.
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
    {
      id: 'start',
      type: 'tamtree.manual_trigger',
      position: [0, 0],
      params: {
        input_schema: {
          type: 'object',
          properties: {
            topic: { type: 'string', description: 'What the skit is about' },
            description: { type: 'string', description: 'The story to act out' },
          },
        },
      },
    },
    {
      id: 'greet',
      type: 'tamtree.set',
      position: [240, 0],
      params: { fields: { greeting: "About {{ $json['topic'] }}" } },
    },
  ],
  connections: [{ from_node: 'start', to_node: 'greet' }],
  nodes_in_order: ['start', 'greet'],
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

async function openTrigger(page: Page) {
  await page.locator('.react-flow__node', { hasText: 'start' }).first().click();
  await page.keyboard.press('Enter');
  await expect(page.getByTestId('step-workbench')).toBeVisible();
}

test('the Manual Trigger panel: purpose, typed values, a picked case', async ({ page }) => {
  await login(page);
  const created = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `Manual trigger panel ${Date.now()}`, definition: DEFINITION },
  });
  expect(created.status(), await created.text()).toBe(201);
  const flowId = (await created.json()).id as string;

  await page.goto(`/flows/${flowId}/edit`);
  await openTrigger(page);
  const drawer = page.getByTestId('step-workbench');

  // 1. Purpose first, then the data table, editable with no case picked.
  await expect(drawer.getByRole('heading', { name: 'You start it, by hand' })).toBeVisible();
  await expect(drawer.getByText('Data it sends')).toBeVisible();
  await expect(drawer.getByText('Your values')).toBeVisible();
  await expect(drawer.getByText('This step has nothing to configure')).toHaveCount(0);
  await shot(page, '1-no-case');

  // 2. Typed values commit on blur and land in the draft as the trigger's pin.
  await drawer.getByRole('textbox', { name: 'topic', exact: true }).fill('group chats');
  await drawer.getByRole('textbox', { name: 'description', exact: true }).fill('Everyone replies at once');
  await drawer.getByRole('textbox', { name: 'description', exact: true }).press('Enter');
  await expect
    .poll(
      async () => {
        const flow = await (await page.request.get(`/api/flows/${flowId}`)).json();
        return flow.definition?.pinned_data?.start?.[0]?.json ?? null;
      },
      { timeout: 15_000 },
    )
    .toEqual({ topic: 'group chats', description: 'Everyone replies at once' });
  await shot(page, '2-typed-values');

  // 3. A run with no case picked sends them as its input.
  await page.keyboard.press('Escape');
  const runRequest = page.waitForRequest(
    (request) => request.url().endsWith('/test-run') && request.method() === 'POST',
  );
  await page.getByRole('button', { name: /^Run draft$/ }).click();
  const body = (await runRequest).postDataJSON() as { input?: unknown };
  expect(body.input).toEqual({ topic: 'group chats', description: 'Everyone replies at once' });

  // After a run the editor tests with that run's data: read-only, its run named.
  await openTrigger(page);
  await expect(drawer.getByText(/^Run #/)).toBeVisible({ timeout: 15_000 });
  await expect(drawer.getByRole('textbox', { name: 'topic', exact: true })).toHaveCount(0);
  await shot(page, '3-run-picked');

  // 4. Back to nothing picked; Save as test case creates the case and picks it.
  await page.goto(`/flows/${flowId}/edit`);
  await openTrigger(page);
  await expect(drawer.getByRole('textbox', { name: 'topic', exact: true })).toHaveValue('group chats');
  await drawer.getByRole('button', { name: 'Save as test case' }).click();
  await expect(drawer.getByText('Test case: group chats')).toBeVisible({ timeout: 15_000 });
  await expect(drawer.getByText('Changes save to this test case.')).toBeVisible();
  await expect(drawer.getByRole('link', { name: 'Open in Evals' })).toBeVisible();
  await shot(page, '4-case-picked');

  // 4b. The case is this flow's own, so its values edit in place and save to it.
  const description = drawer.getByRole('textbox', { name: 'description', exact: true });
  await expect(description).toHaveValue('Everyone replies at once');
  await description.fill('Nobody reads the pinned message');
  await description.press('Enter');
  await expect
    .poll(
      async () => {
        const suites = await (await page.request.get(`/api/flows/${flowId}/eval-suites`)).json();
        const saved = suites.own?.cases?.find(
          (testCase: { name: string }) => testCase.name === 'group chats',
        );
        return saved?.fixture?.trigger?.items?.[0]?.json?.description ?? null;
      },
      { timeout: 15_000 },
    )
    .toBe('Nobody reads the pinned message');
  await shot(page, '4b-case-edited');

  // 4c. The JSON view is the same table; a new key, committed on switching
  //     back, becomes a field with its value.
  await drawer
    .getByRole('group', { name: 'Data view' })
    .getByRole('button', { name: 'JSON' })
    .click();
  await expect(drawer.getByLabel('Data as JSON')).toHaveValue(/Nobody reads the pinned message/);
  await drawer
    .getByLabel('Data as JSON')
    .fill('{"topic": "group chats", "description": "Nobody reads the pinned message", "cast": 4}');
  await drawer
    .getByRole('group', { name: 'Data view' })
    .getByRole('button', { name: 'Fields' })
    .click();
  await expect(drawer.getByRole('spinbutton', { name: 'cast', exact: true })).toHaveValue('4', {
    timeout: 15_000,
  });
  await shot(page, '4c-json-applied');

  // 5. Add a trigger opens the step catalogue.
  await drawer.getByRole('button', { name: 'Add a trigger' }).click();
  await expect(page.getByRole('dialog')).toBeVisible();
  await page.waitForTimeout(500);
  await shot(page, '5-add-trigger');
  await expect(page.getByTestId('step-workbench')).toBeHidden();
});
