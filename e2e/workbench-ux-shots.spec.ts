/**
 * Step Workbench UX shots: the drawer on a trigger, a mid-flow step before and
 * after Test step, and the last step, for design review. Not a gate.
 *
 *   cd e2e && SHOT_DIR=/tmp/shots npx playwright test workbench-ux-shots.spec.ts
 */

import { expect, type Page, test } from '@playwright/test';
import { openTestsMenu } from './tests-menu';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOT_DIR = process.env.SHOT_DIR;
const STUDIO = { 'X-Tamtree-Client': 'studio' };

const DEFINITION = {
  api_version: 'tamtree.dev/v1',
  flow_type: 'pipeline',
  nodes: [
    { id: 'new_lead', type: 'tamtree.manual_trigger', position: [0, 0] },
    {
      id: 'normalise',
      type: 'tamtree.set',
      position: [260, 0],
      params: {
        fields: {
          full_name: "{{ $json['first_name'] }} {{ $json['last_name'] }}",
          email: "{{ $json['email'] }}",
          company: "{{ $json['company']['name'] }}",
        },
      },
    },
    {
      id: 'score',
      type: 'tamtree.set',
      position: [520, 0],
      params: { fields: { score: '{{ 40 + 2 }}', tier: 'warm' } },
    },
    {
      id: 'summary',
      type: 'tamtree.set',
      position: [780, 0],
      params: { fields: { line: '' } },
    },
  ],
  connections: [
    { from_node: 'new_lead', to_node: 'normalise' },
    { from_node: 'normalise', to_node: 'score' },
    { from_node: 'score', to_node: 'summary' },
  ],
  nodes_in_order: ['new_lead', 'normalise', 'score', 'summary'],
};

const PAYLOAD = {
  first_name: 'Ada',
  last_name: 'Lovelace',
  email: 'ada@analytical.io',
  company: { name: 'Analytical Engines', size: 40, domain: 'analytical.io' },
  tags: ['inbound', 'webinar'],
};

async function shot(page: Page, name: string) {
  if (SHOT_DIR) await page.screenshot({ path: `${SHOT_DIR}/${name}.png` });
}

/** The Input pane's groups start shut (insertpicker autoCollapse); open
 *  every one so a field can be clicked. The insert target outlives the blur. */
async function openInputGroups(page: Page) {
  const shut = page.getByTestId('input-fields').locator('[role="group"] > button[aria-expanded="false"]');
  while ((await shut.count()) > 0) await shut.first().click();
}

async function openStep(page: Page, label: string) {
  const rail = page.getByRole('navigation', { name: 'Step rail' }).getByRole('button', { name: new RegExp(label) });
  if (await rail.count()) {
    await rail.first().click();
  } else {
    if (await page.getByTestId('step-workbench').isVisible()) {
      await page.keyboard.press('Escape');
      await page.waitForTimeout(400);
    }
    await page.locator('.react-flow__node', { hasText: label }).first().click();
    await page.keyboard.press('Enter');
  }
  await expect(page.getByTestId('step-workbench')).toBeVisible();
  await page.waitForTimeout(800);
}

test('workbench UX shots', async ({ page }) => {
  test.setTimeout(180_000);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  const created = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `bench UX ${Date.now()}`, definition: DEFINITION },
  });
  expect(created.status(), await created.text()).toBe(201);
  const flowId = (await created.json()).id;
  // Test cases are made on the Evals side (here its API) and picked in Test
  // with, which puts the editor in test case mode (evals-only test data).
  const testCase = await page.request.post(`/api/flows/${flowId}/test-cases`, {
    headers: STUDIO,
    data: {
      name: 'Ada, inbound',
      fixture: { v: 1, scope: { kind: 'flow' }, trigger: { items: [{ json: PAYLOAD }] } },
    },
  });
  expect(testCase.status(), await testCase.text()).toBe(201);
  await page.goto(`/flows/${flowId}/edit`);

  await openTestsMenu(page);
  // A pick closes the menu.
  await page.getByTestId('case-chip').filter({ hasText: 'Ada, inbound' }).click();
  await expect(page.getByTestId('tests-menu')).toContainText('Ada');
  await shot(page, '01-canvas');

  await openStep(page, 'new_lead');
  await shot(page, '02-trigger');

  await openStep(page, 'normalise');
  await shot(page, '03-mid-before-test');
  await page.getByTestId('test-step').click();
  await expect(page.getByTestId('output-status')).toContainText(/Succeeded|Failed/, { timeout: 30_000 });
  await page.waitForTimeout(500);
  await shot(page, '04-mid-after-test');

  const next = page.getByTestId('open-next-step');
  if (await next.isVisible()) await next.click();
  else await openStep(page, 'score');
  await page.waitForTimeout(800);
  await shot(page, '05-next-step');

  await openStep(page, 'summary');
  await page.waitForTimeout(500);
  await shot(page, '06-last-before');
  const field = page.getByTestId('workbench-pane-settings').locator('[contenteditable=true]').first();
  await field.click();
  await page.waitForTimeout(300);
  await shot(page, '07-last-focused');
  await openInputGroups(page);
  await page.getByTestId('input-fields').getByTitle(/full_name/).first().click();
  await page.waitForTimeout(300);
  await shot(page, '08-last-inserted');
  await page.getByTestId('test-step').click();
  await expect(page.getByTestId('output-status')).toContainText(/Succeeded|Failed/, { timeout: 30_000 });
  await page.waitForTimeout(400);
  await shot(page, '09-last-tested');
});

/** The same drawer on an existing flow (e.g. one with AI steps), by id:
 *  USER_FLOW=<id> USER_STEPS=topic,premise */
test('existing flow shots', async ({ page }) => {
  test.skip(!process.env.USER_FLOW, 'set USER_FLOW to an existing flow id');
  test.setTimeout(180_000);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
  await page.goto(`/flows/${process.env.USER_FLOW}/edit`);
  await page.waitForTimeout(1500);
  const steps = (process.env.USER_STEPS ?? '').split(',').filter(Boolean);
  for (const [index, step] of steps.entries()) {
    await openStep(page, step);
    await page.waitForTimeout(1500);
    await shot(page, `u${index + 1}-${step}`);
  }
});

/** Dilhan's report (2026-10-22): a pinned Manual Trigger, a Code step after
 *  it, Test with a past run. */
test('pinned trigger into code', async ({ page }) => {
  test.setTimeout(180_000);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
  const definition = {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes: [
      { id: 'manual_trigger_1', type: 'tamtree.manual_trigger', position: [0, 0] },
      {
        id: 'code_1',
        type: 'tamtree.code',
        position: [300, 0],
        params: { language: 'python', code: "items = [{'json': {'sum': 1}}]\n" },
      },
    ],
    connections: [{ from_node: 'manual_trigger_1', to_node: 'code_1' }],
    nodes_in_order: ['manual_trigger_1', 'code_1'],
  };
  const created = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `bench pinned ${Date.now()}`, definition },
  });
  expect(created.status(), await created.text()).toBe(201);
  const flowId = (await created.json()).id;
  // The trigger's data is a test case's, opened in test case mode.
  const testCase = await page.request.post(`/api/flows/${flowId}/test-cases`, {
    headers: STUDIO,
    data: {
      name: 'Numbers',
      fixture: { v: 1, scope: { kind: 'flow' }, trigger: { items: [{ json: { number1: 5, number2: 7 } }] } },
    },
  });
  expect(testCase.status(), await testCase.text()).toBe(201);
  await page.goto(`/flows/${flowId}/edit?case=${(await testCase.json()).id}`);
  await openStep(page, 'manual_trigger_1');
  await shot(page, 'p1-trigger-open');
  await page.getByTestId('test-step').click();
  await expect(page.getByTestId('output-status')).toContainText(/Succeeded|Failed/, { timeout: 30_000 });
  await page.waitForTimeout(400);
  await shot(page, 'p2-trigger-tested');
  await openStep(page, 'code_1');
  await page.waitForTimeout(1200);
  await shot(page, 'p3-code-open');
  await page.getByTestId('code-editor').locator('.cm-content').click();
  await page.keyboard.press('ControlOrMeta+End');
  await page.keyboard.press('Enter');
  await page.waitForTimeout(300);
  await openInputGroups(page);
  await page.getByTestId('input-fields').getByTitle(/number1/).first().click();
  await page.waitForTimeout(500);
  await shot(page, 'p4-code-inserted');
  const code = await page.getByTestId('code-editor').locator('.cm-content').textContent();
  expect(code).not.toContain('{{');
  expect(code).toContain('number1');
});
