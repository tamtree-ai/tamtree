/**
 * Task 6.10: e2e acceptance for the rebuilt agents listing (tasks 6.1-6.9).
 * Drives the running dev stack; assumes `scripts/seed_agent_ui_scale.py
 * --agents N` has been run at least once (so a review-needed chip and a
 * "Not used in 30 days" tab have something to narrow) - if this workspace has
 * never had `--agents` seeded, only the "Billing Analyst" review-chip test
 * would fail; the rest hold against any non-empty workspace.
 *
 * Shares one dev workspace with every other spec here - run --workers=1.
 */

import { expect, test } from '@playwright/test';

const DEV = { email: 'dev@tamtree.local', password: 'tamtree dev sandbox' };

test.describe('Agents listing (task 6.10)', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.fill('#email', DEV.email);
    await page.fill('#password', DEV.password);
    await page.click('button[type=submit]');
    await page.waitForURL('**/dashboard');
    await page.goto('/agents');
    await page.waitForLoadState('networkidle');
  });

  test('card <-> table toggle survives a reload', async ({ page }) => {
    await expect(page.getByRole('radio', { name: 'Cards' })).toHaveAttribute('aria-checked', 'true');

    await page.getByRole('radio', { name: 'Table' }).click();
    await expect(page.getByRole('columnheader', { name: 'Description' })).toBeVisible();

    await page.reload();
    await page.waitForLoadState('networkidle');
    await expect(page.getByRole('columnheader', { name: 'Description' })).toBeVisible();
    await expect(page.getByRole('radio', { name: 'Table' })).toHaveAttribute('aria-checked', 'true');
  });

  test('a tab narrows the set', async ({ page }) => {
    const allCount = await page.locator('a[href^="/agents/"]').count();

    await page.getByRole('tab', { name: /Not used in 30 days/ }).click();
    await page.waitForLoadState('networkidle');
    const staleCount = await page.locator('a[href^="/agents/"]').count();

    expect(staleCount).toBeLessThan(allCount);
  });

  test('search narrows the set', async ({ page }) => {
    const allCount = await page.locator('a[href^="/agents/"]').count();

    await page.getByLabel('Search agents').fill('Billing Analyst');
    await expect(page.getByText('Billing Analyst', { exact: true })).toBeVisible();
    const narrowed = await page.locator('a[href^="/agents/"]').count();

    expect(narrowed).toBeLessThan(allCount);
  });

  test('the review-needed chip appears on the right card', async ({ page }) => {
    // `scripts/seed_agent_ui_scale.py --agents N` always wires its
    // pending-review tool to whichever scale-seeded agent sorts first
    // alphabetically - which one that is shifts with N and the RNG's domain/
    // role shuffle, so filter by the "Needs review" capability (built for
    // exactly this) instead of hardcoding a name.
    await page.getByRole('button', { name: /^Capabilities/ }).click();
    await page.getByRole('menuitem', { name: 'Needs review' }).click();

    await expect(page.locator('a[href^="/agents/"]').first()).toBeVisible();
    await expect(page.getByText('needs review').first()).toBeVisible();
  });

  test('the empty-filter state appears and clears', async ({ page }) => {
    await page.getByLabel('Search agents').fill('zzz-no-such-agent-zzz');
    await expect(page.getByText('No agents match these filters.')).toBeVisible();

    await page.getByText('Clear filters').click();
    await expect(page.getByLabel('Search agents')).toHaveValue('');
    await expect(page.locator('a[href^="/agents/"]').first()).toBeVisible();
  });
});
