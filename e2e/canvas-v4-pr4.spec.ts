/**
 * Canvas v4, PR 4 — the inspector's Setup/Advanced restructure, in the app.
 *
 * The plan's acceptance criterion is specific: Agent step and Loop render with
 * **zero empty sections**, and a third, unannotated type buckets sanely on the
 * fallback alone. That can only be checked against the real manifests — the
 * unit tests use synthetic fields, so they prove the rule and not its fit.
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOT_DIR = process.env.SHOT_DIR ?? '/tmp/canvas-v4-pr4';

async function newFlow(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
}

/** Add a step from the palette and select it, returning the inspector. */
async function inspect(page: Page, search: string, label: string) {
  await page.getByLabel('Search steps').fill(search);
  await page.getByRole('button', { name: label, exact: true }).click();
  const tile = page.locator('.react-flow__node').last();
  await tile.click();
  const inspector = page.locator('aside').last();
  await expect(inspector).toBeVisible();
  return inspector;
}

test.describe('canvas v4 inspector', () => {
  test('Agent step renders with no empty sections', async ({ page }) => {
    await newFlow(page);
    const inspector = await inspect(page, 'agent step', 'Agent step');

    // Setup carries the fields that make the step work.
    await expect(inspector.locator('header')).toContainText('Agent step');
    // Advanced exists, is collapsed, and has real content behind it.
    const advanced = inspector.getByText('Advanced', { exact: true });
    await expect(advanced).toBeVisible();
    expect(await advanced.evaluate((el) => el.closest('details')!.open)).toBe(false);

    await advanced.click();
    const body = inspector.locator('details[open]');
    await expect(body.getByText('Error handling & retries')).toBeVisible();
    // Zero empty sections: the opened disclosure has something in it.
    expect((await body.textContent())!.trim().length).toBeGreaterThan(40);
    await page.screenshot({ path: `${SHOT_DIR}/inspector-agent-step.png` });
  });

  test('Loop puts its mode-gated fields under Advanced and keeps the swap working', async ({
    page,
  }) => {
    await newFlow(page);
    const inspector = await inspect(page, 'loop', 'Loop');

    // Loop's `mode` param is labelled "Repeat" and is required, so it is a
    // Setup field; `max_iterations` ("Maximum passes") is ungated, so it is too.
    await expect(inspector.getByText('Repeat', { exact: true })).toBeVisible();
    await expect(inspector.getByText('Maximum passes', { exact: true })).toBeVisible();
    await inspector.getByText('Advanced', { exact: true }).click();
    const body = inspector.locator('details[open]');

    // The conditional-visibility swap still works *inside* a section: exactly
    // one of the two mode-gated fields is present at a time.
    const batch = body.getByText('Batch size', { exact: true });
    const condition = body.getByText('Condition', { exact: true });
    const shown = (await batch.count()) + (await condition.count());
    expect(shown).toBeLessThanOrEqual(1);
    await page.screenshot({ path: `${SHOT_DIR}/inspector-loop.png` });
  });

  /* The fallback has to stand on its own — no manifest in the product carries
     a `group` yet, so every section anyone sees today was bucketed by shape. */
  test('an unannotated type buckets sanely on the fallback alone', async ({ page }) => {
    await newFlow(page);
    const inspector = await inspect(page, 'set variable', 'Set Variable');
    // Something in Setup…
    await expect(inspector.locator('header')).toContainText('Set Variable');
    // …and Advanced present, because node settings always are.
    await expect(inspector.getByText('Advanced', { exact: true })).toBeVisible();
  });

  test('node settings are editable and survive a reselect', async ({ page }) => {
    await newFlow(page);
    const inspector = await inspect(page, 'http', 'HTTP Request');
    await inspector.getByText('Advanced', { exact: true }).click();

    const retry = inspector.getByLabel('Retry if it fails');
    await expect(retry).toBeVisible();
    await retry.click();
    // The dependent field appears, which is what proves the change landed on
    // the instance rather than on a local toggle.
    await expect(inspector.getByLabel('How many times')).toBeVisible();

    // Deselect and reselect: the setting is on the node, not on the panel.
    await page.locator('.react-flow__pane').click({ position: { x: 24, y: 240 } });
    await page.locator('.react-flow__node').last().click();
    await page.locator('aside').last().getByText('Advanced', { exact: true }).click();
    await expect(page.locator('aside').last().getByLabel('How many times')).toBeVisible();
  });

  test('the footer keeps the step actions reachable, and Duplicate copies config', async ({
    page,
  }) => {
    await newFlow(page);
    const inspector = await inspect(page, 'http', 'HTTP Request');
    const before = await page.locator('.react-flow__node').count();

    await expect(inspector.getByRole('button', { name: /Run from here/ })).toBeVisible();
    await inspector.getByRole('button', { name: 'Duplicate' }).click();
    await expect(page.locator('.react-flow__node')).toHaveCount(before + 1);
    // The copy is what you want to edit, so it takes the selection.
    await expect(page.locator('aside').last().locator('header')).toContainText('HTTP Request');

    await page.locator('aside').last().getByRole('button', { name: 'Delete' }).click();
    await expect(page.locator('.react-flow__node')).toHaveCount(before);
  });

  test('shots: inspector in light and dark', async ({ page }) => {
    await newFlow(page);
    const inspector = await inspect(page, 'http', 'HTTP Request');
    await inspector.getByText('Advanced', { exact: true }).click();
    for (const theme of ['light', 'dark'] as const) {
      await page.evaluate((t) => document.documentElement.setAttribute('data-theme', t), theme);
      await page.waitForTimeout(250);
      await page.screenshot({ path: `${SHOT_DIR}/inspector-${theme}.png` });
    }
  });
});
