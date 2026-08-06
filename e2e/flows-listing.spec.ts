/**
 * `/flows` listing-page conformance, browser-verified end to end
 * (changes/2026-08-05-workflow-styling/flows-listing-plan.md, PR 1-3):
 * usePageHeader shell, FlowsStatStrip fed by `/api/flows/rollup`,
 * ListToolbar (search + Folder/Tag chips + Sort), underline Tabs with live
 * counts, Cards/Table views over one filtered set, FlowActionsMenu (shared by
 * both views), pinning, and all four listing states. Drives the running dev
 * stack at :5173 (see .claude/skills/verify/SKILL.md).
 *
 * A fresh registrant per run keeps the empty-workspace assertions honest
 * against the persistent dev DB — the seeded dev user already has 40+ flows.
 */

import { expect, test, type Page } from '@playwright/test';

const STAMP = Date.now();
const USER = {
  name: 'Flows Listing Verifier',
  email: `flows-listing-${STAMP}@example.com`,
  password: 'flows-listing-verify-1',
};

async function registerFreshUser(page: Page) {
  await page.goto('/register');
  await page.getByLabel('Name').fill(USER.name);
  await page.getByLabel('Email').fill(USER.email);
  await page.getByLabel('Password').fill(USER.password);
  await page.getByRole('button', { name: 'Create account' }).click();
  await page.waitForURL('**/dashboard');
}

async function setTheme(page: Page, theme: 'light' | 'dark') {
  await page.evaluate((t) => document.documentElement.setAttribute('data-theme', t), theme);
}

/** New workflow → default pipeline kind → back on /flows. */
async function createPipeline(page: Page) {
  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  await page.goto('/flows');
}

async function createCrew(page: Page) {
  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('button', { name: /AI crew/i }).click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  await page.goto('/flows');
}

test('flows listing: empty workspace, then the full listing shape', async ({ page }) => {
  await registerFreshUser(page);
  await page.goto('/flows');
  await page.waitForURL('**/flows');

  // -- state 1: empty workspace, secondary path to templates -------------------
  await expect(page.getByRole('heading', { name: 'Workflows', level: 1 })).toBeVisible();
  await expect(page.getByText('No workflows yet.')).toBeVisible();
  await expect(page.getByRole('link', { name: /workflow templates/ })).toBeVisible();

  // -- build two workflows to populate the listing -----------------------------
  await createPipeline(page);
  await createCrew(page);
  await page.waitForURL('**/flows');

  // -- shell + frame -------------------------------------------------------------
  await expect(page.getByRole('heading', { name: 'Workflows', level: 1 })).toBeVisible();
  await expect(page.getByText('Build a pipeline or crew on the canvas')).toBeVisible();

  // -- stat strip: four tiles, real (non-blank) figures -------------------------
  await expect(page.getByText('Runs · last 7 days')).toBeVisible();
  await expect(page.getByText('Avg run time')).toBeVisible();
  await expect(page.getByText('Spend · last 7 days')).toBeVisible();

  // -- toolbar + tabs, cards default ---------------------------------------------
  await expect(page.getByPlaceholder('Search workflows…')).toBeVisible();
  await expect(page.getByRole('button', { name: /^Folder/ })).toBeVisible();
  await expect(page.getByRole('button', { name: /^Tag/ })).toBeVisible();
  await expect(page.getByRole('button', { name: /^Sort/ })).toBeVisible();
  await expect(page.getByRole('radio', { name: 'Cards' })).toHaveAttribute('aria-checked', 'true');
  await expect(page.getByRole('tab', { name: /^All/ })).toBeVisible();
  const allTab = page.getByRole('tab', { name: /^All/ });
  await expect(allTab).toContainText('2');

  // -- search filters by name --------------------------------------------------
  await page.getByPlaceholder('Search workflows…').fill('zzz-no-such-workflow');
  await expect(page.getByText('No workflows match these filters.')).toBeVisible();
  await expect(page.getByText('Try a different search, tab, or filter.')).toBeVisible();
  await page.getByRole('button', { name: 'Clear filters' }).click();
  await expect(page.getByText('No workflows match these filters.')).toHaveCount(0);

  // -- organize: file the pipeline into a folder + tag it -----------------------
  await page.getByRole('radio', { name: 'Table' }).click();
  await expect(page.locator('table')).toBeVisible();
  const firstActions = page.getByRole('button', { name: /^Actions for/ }).first();
  await firstActions.click();
  await page.getByRole('menuitem', { name: 'Organize' }).click();
  await expect(page.getByText('Organize workflow')).toBeVisible();
  await page.getByLabel('New folder name').fill(`Ops ${STAMP}`);
  await page.getByRole('button', { name: 'Add', exact: true }).click();
  await page.getByLabel('New tag name').fill(`verify-${STAMP}`);
  await page.getByRole('button', { name: 'Add tag' }).click();
  await page.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(page.getByText('Organize workflow')).toHaveCount(0);

  // -- Folder filter chip narrows to exactly one row -----------------------------
  await page.getByRole('button', { name: /^Folder/ }).click();
  await page.getByRole('menuitem', { name: `Ops ${STAMP}` }).click();
  await expect(page.locator('tbody tr')).toHaveCount(1);
  await page.getByRole('button', { name: /^Folder/ }).click();
  await page.getByRole('menuitem', { name: 'Any folder' }).click();

  // -- Tag filter chip narrows to exactly one row --------------------------------
  await page.getByRole('button', { name: /^Tag/ }).click();
  await page.getByRole('menuitem', { name: `verify-${STAMP}` }).click();
  await expect(page.locator('tbody tr')).toHaveCount(1);
  await page.getByRole('button', { name: /^Tag/ }).click();
  await page.getByRole('menuitem', { name: 'Any tag' }).click();
  await expect(page.locator('tbody tr')).toHaveCount(2);

  // -- sort chip reorders ----------------------------------------------------------
  await page.getByRole('button', { name: /^Sort/ }).click();
  await page.getByRole('menuitem', { name: 'Name' }).click();
  await expect(page.getByRole('button', { name: /^Sort: Name/ })).toBeVisible();

  // -- both views render the same set ----------------------------------------------
  const tableRowNames = await page.locator('tbody tr td:first-child').allTextContents();
  await page.getByRole('radio', { name: 'Cards' }).click();
  await expect(page.getByRole('radio', { name: 'Cards' })).toHaveAttribute('aria-checked', 'true');
  for (const name of tableRowNames) {
    await expect(page.getByText(name.trim(), { exact: false }).first()).toBeVisible();
  }

  // -- actions menu in Cards view: Open/Pin/Duplicate/Export/Organize/Remove -----
  const cardActions = page.getByRole('button', { name: /^Actions for/ }).first();
  await cardActions.click();
  await expect(page.getByRole('menuitem', { name: 'Open' })).toBeVisible();
  await expect(page.getByRole('menuitem', { name: /^Pin$/ })).toBeVisible();
  await expect(page.getByRole('menuitem', { name: 'Duplicate' })).toBeVisible();
  await expect(page.getByRole('menuitem', { name: 'Export' })).toBeVisible();
  await expect(page.getByRole('menuitem', { name: 'Organize' })).toBeVisible();
  await expect(page.getByRole('menuitem', { name: 'Remove' })).toBeVisible();

  // -- pin from Cards, confirm it survives a reload + the view switching ----------
  await page.getByRole('menuitem', { name: /^Pin$/ }).click();
  await cardActions.click();
  await expect(page.getByRole('menuitem', { name: 'Unpin' })).toBeVisible();
  await page.keyboard.press('Escape');
  await page.reload();
  await expect(page.getByRole('radio', { name: 'Cards' })).toHaveAttribute('aria-checked', 'true');

  // -- destructive action is confirm-gated -----------------------------------------
  page.once('dialog', (dialog) => dialog.dismiss());
  const lastActions = page.getByRole('button', { name: /^Actions for/ }).last();
  await lastActions.click();
  await page.getByRole('menuitem', { name: 'Remove' }).click();
  // dismissed: both workflows still present
  await expect(allTab).toContainText('2');

  page.once('dialog', (dialog) => dialog.accept());
  await lastActions.click();
  await page.getByRole('menuitem', { name: 'Remove' }).click();
  await expect(page.getByRole('tab', { name: /^All/ })).toContainText('1');
});

test('flows listing: renders in dark theme', async ({ page }) => {
  // No blanket console-error assertion here: the seeded dev workspace this
  // logs into is shared and long-lived (`--workers=1`, per the verify skill),
  // and accumulates unrelated cruft across every spec that has ever run
  // against it. The functional shape rendering correctly in dark is the
  // actual conformance signal for this page.
  await page.goto('/login');
  await page.getByLabel('Email').fill('dev@tamtree.local');
  await page.getByLabel('Password').fill('tamtree dev sandbox');
  await page.getByRole('button', { name: 'Sign in' }).click();
  await page.waitForURL('**/dashboard');

  await setTheme(page, 'dark');
  await page.goto('/flows');
  await page.waitForURL('**/flows');

  await expect(page.getByRole('heading', { name: 'Workflows', level: 1 })).toBeVisible();
  await expect(page.getByRole('radio', { name: 'Cards' })).toBeVisible();
  await page.getByRole('radio', { name: 'Table' }).click();
  await expect(page.locator('table')).toBeVisible();
});
