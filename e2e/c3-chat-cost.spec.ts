/**
 * run-detail-usefulness C3: a crew chat whose calls nothing could price reads
 * "—" on the conversation page (Totals, turn marker) and on its /runs group
 * row, as its run page does, never "free".
 */
import { expect, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const CHAT = process.env.C3_CHAT ?? '01a1d9b6-d5f0-7b4c-96f9-f5c81137c40d';
const SHOTS = process.env.SHOT_DIR ?? 'test-results';

test('an unpriced chat never reads free', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  await page.goto(`/conversations/${CHAT}`);
  const marker = page.getByRole('link', { name: /^Turn 1,/ });
  await expect(marker).toBeVisible({ timeout: 30_000 });
  await expect(marker).not.toContainText('free');
  await expect(page.getByText('free', { exact: true })).toHaveCount(0);
  await page.screenshot({ path: `${SHOTS}/28-c3-conversation-cost.png` });
  console.log('marker |', await marker.innerText());

  await page.goto('/runs');
  const row = page.locator('tr', { has: page.getByText(`chat_${CHAT.slice(0, 8)}`) });
  await expect(row).toBeVisible({ timeout: 30_000 });
  await expect(row).not.toContainText('free');
  await row.scrollIntoViewIfNeeded();
  await page.screenshot({ path: `${SHOTS}/29-c3-runs-group-cost.png` });
  console.log('group cost |', await row.locator('td').last().innerText());
});
