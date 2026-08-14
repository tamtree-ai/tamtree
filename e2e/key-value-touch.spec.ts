/**
 * T3.15 — the Key/Value editor under a finger, and the promise T3.8 made
 * finally kept on a `json` param.
 *
 * The gap this covers: "Insert data" was wired into `string` params only, so
 * Set Fields — the node whose entire job is "put this upstream value on that
 * field" — had no way to reach the upstream contract at all. The functional
 * half of that is asserted here against a live stack, because the unit tests
 * can prove the rows serialize and cannot prove the pill menu opens over a
 * real contract fetched from the server.
 *
 * Same two viewports and the same 44px floor as `schema-touch.spec.ts`, for
 * the same reason: `hasTouch` is what puts Chromium into `pointer: coarse`,
 * which is the media query the floor is written against.
 *
 * Fixture: `tamtree seed --dev`.
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';

const TAP_FLOOR = 44;

const DEFINITION = {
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
            email: { type: 'string', examples: ['ada@example.com'] },
            seats: { type: 'integer' },
          },
          required: ['email'],
        },
      },
    },
    {
      id: 'shape',
      type: 'tamtree.set',
      position: [320, 0],
      params: { fields: { greeting: 'hello' } },
    },
  ],
  connections: [{ from_node: 'start', to_node: 'shape' }],
  nodes_in_order: ['start', 'shape'],
};

async function login(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

async function createFlow(page: Page, name: string): Promise<string> {
  const response = await page.request.post('/api/flows', {
    headers: { 'X-Tamtree-Client': 'studio' },
    data: { name, definition: DEFINITION },
  });
  expect(response.status(), await response.text()).toBe(201);
  return ((await response.json()) as { id: string }).id;
}

async function assertTapTargets(page: Page, selector: string, label: string) {
  const targets = page.locator(selector);
  const count = await targets.count();
  expect(count, `${label}: nothing to measure`).toBeGreaterThan(0);
  for (let index = 0; index < count; index += 1) {
    const target = targets.nth(index);
    if (!(await target.isVisible())) continue;
    const box = await target.boundingBox();
    expect(box, `${label} #${index} has no box`).not.toBeNull();
    expect(
      Math.round(box!.height),
      `${label} #${index} is ${box!.height}px tall`,
    ).toBeGreaterThanOrEqual(TAP_FLOOR);
  }
}

const VIEWPORTS = [
  { name: 'tablet landscape', width: 1024, height: 768 },
  { name: 'tablet portrait', width: 820, height: 1180 },
];

for (const viewport of VIEWPORTS) {
  test.describe(`${viewport.name} — ${viewport.width}×${viewport.height}`, () => {
    test.use({
      viewport: { width: viewport.width, height: viewport.height },
      hasTouch: true,
      isMobile: true,
    });

    test('Set Fields edits as rows, and each row reaches the upstream contract', async ({
      page,
    }) => {
      await login(page);
      const flowId = await createFlow(page, `touch kv ${viewport.width} ${Date.now()}`);
      await page.goto(`/flows/${flowId}/edit`);

      await page.locator('.react-flow__node', { hasText: 'shape' }).first().tap();

      // Rows, not a JSON textarea — the saved value renders as what it is.
      await expect(page.getByLabel('Field name 1')).toHaveValue('greeting');
      await expect(page.getByLabel('Fields as JSON')).toHaveCount(0);

      await assertTapTargets(page, '[aria-label^="Field name"]', 'row name inputs');
      await assertTapTargets(page, '[aria-label^="More actions for field"]', '⋯ triggers');
      await assertTapTargets(page, 'button:has-text("+ Add field")', 'add field');

      // The whole point: the pill menu opens on a `json` param's row and is
      // fed by the trigger's authored schema, with nothing run yet (T3.8).
      await page.getByRole('button', { name: 'Insert data' }).first().tap();
      await expect(page.getByText('as described on the step')).toBeVisible();
      await page.getByRole('button', { name: /^email/ }).tap();
      await expect(page.locator('[data-kind="ref"]').first()).toContainText('email');

      // Adding a row is a tap, and what it produces is tappable.
      await page.getByRole('button', { name: '+ Add field' }).tap();
      const names = page.locator('[aria-label^="Field name"]');
      await expect(names).toHaveCount(2);
      await names.last().fill('seats');
      await assertTapTargets(page, '[aria-label^="Field name"]', 'row name inputs after add');

      // Remove lives behind the ⋯ menu, and its items clear the floor too.
      await page.getByRole('button', { name: 'More actions for field 2' }).tap();
      await assertTapTargets(page, '[role="menuitem"], [role="menuitemcheckbox"]', '⋯ items');
      await page.getByRole('menuitem', { name: 'Remove' }).tap();
      await expect(names).toHaveCount(1);
    });

    test('the JSON tab is the same document, and survives a save', async ({ page }) => {
      await login(page);
      const flowId = await createFlow(page, `touch kv json ${viewport.width} ${Date.now()}`);
      await page.goto(`/flows/${flowId}/edit`);

      await page.locator('.react-flow__node', { hasText: 'shape' }).first().tap();
      await page.getByRole('button', { name: 'JSON' }).tap();
      const json = page.getByLabel('Fields as JSON');
      await expect(json).toBeVisible();
      await json.fill('{"greeting": "hello", "seats": "{{ $json[\\"seats\\"] }}"}');

      await page.getByRole('button', { name: 'Fields' }).tap();
      await expect(page.getByLabel('Field name 2')).toHaveValue('seats');

      // Saved, then read back from the server rather than from React state —
      // the only proof that what the rows wrote is what the engine will run.
      await page.getByRole('button', { name: /^Save/ }).click();
      await expect(page.getByText(/saved/i).first()).toBeVisible({ timeout: 10_000 });
      await page.reload();
      await page.locator('.react-flow__node', { hasText: 'shape' }).first().tap();
      await expect(page.getByLabel('Field name 2')).toHaveValue('seats');
    });
  });
}
