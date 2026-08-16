/**
 * T3.11 — the schema surfaces under a finger, at the two tablet sizes.
 * T3.22 extends the same floor onto the plan3.4 field-card redesign: the
 * type chip, the `⋯` row menu (both its trigger and its items — Always sent,
 * Add nested field, description, Move up/down, Duplicate, Remove all moved
 * off the resting row and behind a tap), and the collapse chevron.
 *
 * Phase 1's touch baseline is testable on purpose: tap targets ≥ 44×44 (Apple's
 * HIG floor), no affordance that exists only on hover, and at portrait-tablet
 * width the field picker is a bottom sheet rather than a 300px popover anchored
 * inside a panel that is itself an overlay.
 *
 * Both viewports run the same spec because the interesting difference is
 * exactly one thing — 1024×768 keeps the anchored popover, 820×1180 gets the
 * sheet — and asserting that contrast is the point. `hasTouch` is what puts
 * Chromium into `pointer: coarse`, which is the media query the 44px floor is
 * written against; a width query would grow the controls on a laptop window
 * that is merely narrow, and that is not who the floor is for.
 *
 * The flow is built through the API rather than the canvas: this spec is about
 * the panel, and twenty palette drags before the first assertion is twenty ways
 * to fail for an unrelated reason. Fixture: `tamtree seed --dev`.
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';

/** Apple HIG, and phase 1's baseline. */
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
            topic: { type: 'string', examples: ['the water cycle'] },
            seats: { type: 'integer' },
            config: {
              type: 'object',
              properties: { model: { type: 'string', examples: ['claude-sonnet'] } },
            },
          },
          required: ['topic'],
        },
      },
    },
    {
      id: 'gate',
      type: 'tamtree.if',
      position: [320, 0],
      params: { condition: '' },
    },
  ],
  connections: [{ from_node: 'start', to_node: 'gate' }],
  nodes_in_order: ['start', 'gate'],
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

/** Every tap target in `locator` clears the floor on both axes. */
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
  { name: 'tablet landscape', width: 1024, height: 768, sheet: false },
  { name: 'tablet portrait', width: 820, height: 1180, sheet: true },
];

for (const viewport of VIEWPORTS) {
  test.describe(`${viewport.name} — ${viewport.width}×${viewport.height}`, () => {
    test.use({
      viewport: { width: viewport.width, height: viewport.height },
      hasTouch: true,
      isMobile: true,
    });

    test('the schema builder is usable by finger', async ({ page }) => {
      await login(page);
      const flowId = await createFlow(page, `touch schema ${viewport.width} ${Date.now()}`);
      await page.goto(`/flows/${flowId}/edit`);

      // The canvas labels a node by its id when the definition names none.
      await page.locator('.react-flow__node', { hasText: 'start' }).first().tap();

      // The declared shape renders as rows, not a JSON textarea (T3.4);
      // T3.16 turns the type control into a labelled chip, not a <select>.
      const name = page.getByLabel('Field name topic');
      await expect(name).toBeVisible();
      await expect(page.getByRole('button', { name: 'Type of topic' })).toHaveAttribute('title', 'Text');

      await assertTapTargets(page, '[aria-label^="Field name"]', 'field name inputs');
      await assertTapTargets(page, '[aria-label^="Type of"]', 'type chips');
      await assertTapTargets(page, '[aria-label^="More actions for"]', '⋯ menu triggers');
      await assertTapTargets(page, '[aria-label^="Expand "], [aria-label^="Collapse "]', 'collapse chevrons');
      await assertTapTargets(page, 'button:has-text("+ Add field")', 'add field');

      // T3.16: the destructive control moved off the resting row and into the
      // ⋯ menu (D3) — its trigger and every item inside clear the floor too.
      await page.getByRole('button', { name: 'More actions for seats' }).tap();
      await assertTapTargets(page, '[role="menuitem"], [role="menuitemcheckbox"]', '⋯ menu items');
      await page.getByRole('menuitem', { name: 'Remove' }).tap();
      await expect(page.getByLabel('Field name seats')).toHaveCount(0);

      // The type chip's own menu clears the floor too.
      await page.getByRole('button', { name: 'Type of topic' }).tap();
      await assertTapTargets(page, '[role="menuitem"]', 'type picker items');
      await page.keyboard.press('Escape');

      // Adding a field is a tap, and the row it produces is tappable too.
      await page.getByRole('button', { name: '+ Add field' }).tap();
      const rows = page.locator('[aria-label^="Field name"]');
      await expect(rows).toHaveCount(3);
      await rows.last().fill('urgent');
      await expect(page.getByRole('button', { name: 'Type of urgent' })).toBeVisible();
    });

    test('the field picker fits the screen it is on', async ({ page }) => {
      await login(page);
      const flowId = await createFlow(page, `touch picker ${viewport.width} ${Date.now()}`);
      await page.goto(`/flows/${flowId}/edit`);

      await page.locator('.react-flow__node', { hasText: 'gate' }).first().tap();
      await page.getByRole('button', { name: 'Insert data' }).tap();

      // The trigger's authored schema is offered with nothing run (T3.8).
      await expect(page.getByText('as described on the step')).toBeVisible();
      const field = page.getByRole('button', { name: /^topic/ });
      await expect(field).toBeVisible();

      if (viewport.sheet) {
        // A sheet, pinned to the bottom edge and dismissible by tap — not a
        // popover anchored to a field inside an overlay.
        const sheet = page.getByRole('dialog', { name: 'Insert data' });
        await expect(sheet).toBeVisible();
        // Let the 200ms rise finish before measuring — mid-slide the sheet is
        // legitimately 24px below where it lands.
        await sheet.evaluate((el) => Promise.all(el.getAnimations().map((a) => a.finished)));
        const bottom = await sheet.evaluate(
          (el) => el.getBoundingClientRect().bottom - window.innerHeight,
        );
        expect(Math.round(bottom)).toBe(0);
        await expect(page.getByRole('button', { name: 'Close insert data' })).toBeVisible();
      } else {
        await expect(page.getByRole('button', { name: 'Close insert data' })).toHaveCount(0);
      }

      await assertTapTargets(page, '[aria-label="Insert data"] button:has-text("topic")', 'rows');

      // Tap-to-insert, no drag anywhere in the path.
      await field.tap();
      await expect(page.getByRole('dialog', { name: 'Insert data' })).toHaveCount(0);
      await expect(page.locator('[data-kind="ref"]').first()).toContainText('topic');
    });
  });
}
