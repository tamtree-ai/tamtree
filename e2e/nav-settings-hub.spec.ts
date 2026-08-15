/**
 * Session-scoped verification of the collapsible rail + the /settings card hub.
 * Drives the running dev stack at :5173.
 */

import { expect, test } from '@playwright/test';

const OWNER = { email: 'dev@tamtree.local', password: 'tamtree dev sandbox' };

/** A rail group's fold toggle. Scoped to the sidebar: page content has buttons
 *  of its own whose names contain these words ("Test connection" on /models). */
const group = (page: import('@playwright/test').Page, name: string) =>
  page.getByRole('navigation', { name: 'Primary' }).getByRole('button', { name });
const SHOTS = process.env.SHOT_DIR ?? '/tmp/nav-shots';

test('collapsible rail and the settings hub', async ({ page }) => {
  await page.goto('/login');
  await page.getByLabel('Email').fill(OWNER.email);
  await page.getByLabel('Password').fill(OWNER.password);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await page.waitForURL('**/dashboard');

  // -- first visit: Overview + Build open, Quality + Connect folded ------------
  await expect(page.getByRole('link', { name: 'Home' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Workflows' })).toBeVisible();
  // Overview and Build are always open and have no control at all.
  await expect(group(page, 'Overview')).toHaveCount(0);
  await expect(group(page, 'Build')).toHaveCount(0);
  // Trust sits in Build now; Personas, Memory and Evaluations sit in Advanced.
  await expect(page.getByRole('link', { name: 'Trust' })).toBeVisible();
  for (const name of ['Advanced', 'Quality', 'Connect']) {
    await expect(group(page, name)).toHaveAttribute('aria-expanded', 'false');
  }
  for (const folded of ['Personas', 'Memory', 'Evaluations', 'Models']) {
    await expect(page.getByRole('link', { name: folded, exact: true })).toHaveCount(0);
  }
  // Budgets/Observability/Foundations are gone from the rail.
  for (const gone of ['Budgets', 'Observability', 'Foundations', 'Sample listing']) {
    await expect(page.getByRole('link', { name: gone, exact: true })).toHaveCount(0);
  }
  await page.screenshot({ path: `${SHOTS}/1-rail-folded.png` });

  // -- expanding, and the fold surviving a reload -----------------------------
  await group(page, 'Connect').click();
  await expect(page.getByRole('link', { name: 'Models' })).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/2-rail-toggled.png` });
  await page.reload();
  await expect(page.getByRole('link', { name: 'Models' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Workflows' })).toBeVisible(); // never folds

  // -- a fold holds, even on a route inside that group ------------------------
  await group(page, 'Connect').click(); // fold Connect again
  await expect(page.getByRole('link', { name: 'Models' })).toHaveCount(0);
  await page.goto('/models');
  await expect(group(page, 'Connect')).toHaveAttribute(
    'aria-expanded',
    'false',
  );
  await expect(page.getByRole('link', { name: 'Models' })).toHaveCount(0);
  await page.reload();
  await expect(page.getByRole('link', { name: 'Models' })).toHaveCount(0);
  // Opening it on demand still shows where you are.
  await group(page, 'Connect').click();
  await expect(page.getByRole('link', { name: 'Models' })).toHaveAttribute(
    'aria-current',
    'page',
  );
  await group(page, 'Connect').click(); // and folds again
  await expect(page.getByRole('link', { name: 'Models' })).toHaveCount(0);

  // -- the hub ----------------------------------------------------------------
  await page.getByRole('link', { name: 'Settings' }).click();
  await page.waitForURL('**/settings');
  // The hub reads as a listing: its own <h1>, and a plain "Home › Settings".
  await expect(page.getByRole('heading', { name: 'Settings', level: 1 })).toBeVisible();
  const trail = page.locator('header').first();
  await expect(trail.getByRole('link', { name: 'Home' })).toBeVisible();
  await expect(trail).toContainText('Settings');
  for (const card of [
    'Workspace',
    'Members',
    'API keys',
    'Budgets',
    'Observability',
    'Code security',
    'Audit log',
    'Foundations',
    'Sample listing',
    'Sample form',
  ]) {
    await expect(page.getByRole('link', { name: card, exact: true })).toBeVisible();
  }
  await page.screenshot({ path: `${SHOTS}/3-settings-hub.png`, fullPage: true });

  // -- a card opens its section, and the back control returns -----------------
  await page.getByRole('link', { name: 'Members', exact: true }).click();
  await page.waitForURL('**/settings/members');
  await expect(page.getByRole('heading', { name: 'Members', level: 1 })).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/4-members-section.png` });
  await page.getByRole('link', { name: 'Back to Settings' }).click();
  await page.waitForURL('**/settings');

  // -- the two that leave /settings still work, and offer a way back ----------
  await page.getByRole('link', { name: 'Budgets', exact: true }).click();
  await page.waitForURL('**/budgets');
  await expect(page.getByRole('heading', { name: 'Budgets', level: 1 })).toBeVisible();
  await page.getByRole('link', { name: 'Back to Settings' }).click();
  await page.waitForURL('**/settings');
  await page.getByRole('link', { name: 'Observability', exact: true }).click();
  await page.waitForURL('**/settings/observability');
  await expect(page.getByRole('heading', { name: 'Observability', level: 1 })).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/5-observability.png` });
  // Settings is the rail entry that covers it now. `exact` because the page's
  // own hero carries a "Back to Settings" link as well.
  await expect(page.getByRole('link', { name: 'Settings', exact: true })).toHaveAttribute(
    'aria-current',
    'page',
  );
});

test('the nav card specimen is on the foundations page', async ({ page }) => {
  await page.goto('/login');
  await page.getByLabel('Email').fill(OWNER.email);
  await page.getByLabel('Password').fill(OWNER.password);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await page.waitForURL('**/dashboard');

  await page.goto('/foundations#nav');
  const specimen = page.locator('div', { has: page.getByRole('heading', { name: 'Nav card' }) });
  await expect(specimen.first()).toBeVisible();
  await expect(page.getByRole('link', { name: 'Members', exact: true })).toBeVisible();
  await page.getByRole('heading', { name: 'Nav card' }).scrollIntoViewIfNeeded();
  await page.screenshot({ path: `${SHOTS}/6-foundations-navcard.png` });
});
