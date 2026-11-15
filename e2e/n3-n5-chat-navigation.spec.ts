/**
 * run-detail-usefulness N3, N4, N5: a chat turn's run page says where it sits
 * in its conversation; the conversation page names its turns and its flow; the
 * /runs chat row totals its turns.
 */
import { expect, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const CHAT = process.env.N_CHAT ?? '01a1d9b6-d5f0-7b4c-96f9-f5c81137c40d';
const TURN = process.env.N_TURN ?? '01a1d9b6-d607-71da-89ae-f579d986d464';
const FLOW = process.env.N_FLOW_NAME ?? 'C3 Market Entry Strategy Crew';
const SHOTS = process.env.SHOT_DIR ?? 'test-results';

test('a chat and its turns point at each other', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  // N3: the turn's run page.
  await page.goto(`/runs/${TURN}`);
  const crumb = page.getByRole('link', { name: `${FLOW} (conversation)` });
  await expect(crumb).toHaveAttribute('href', `/conversations/${CHAT}`, { timeout: 30_000 });
  await expect(page.getByRole('group', { name: 'Other turns of this conversation' })).toContainText(
    'Turn 1 of 1',
  );
  await expect(page.getByRole('link', { name: 'Open conversation' })).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/30-n3-turn-hero.png`, clip: { x: 0, y: 0, width: 1440, height: 260 } });

  // N5: the conversation page.
  await crumb.click();
  await page.waitForURL(`**/conversations/${CHAT}`);
  await expect(page.getByRole('button', { name: 'Open workflow' })).toBeVisible();
  await expect(page.getByText(`${FLOW} (conversation)`).first()).toBeVisible();
  await expect(page.locator('a[href="#turn-1"]')).toContainText('Turn 1');
  await page.screenshot({ path: `${SHOTS}/31-n5-conversation.png` });

  // N4: its /runs row.
  await page.goto('/runs');
  const row = page.locator('tr', { has: page.getByText(`chat_${CHAT.slice(0, 8)}`) });
  await expect(row).toBeVisible({ timeout: 30_000 });
  const cells = await row.locator('td').allInnerTexts();
  console.log('group row |', cells.slice(-3).join(' | '));
  expect(cells.at(-3)).toMatch(/^\d+$/);
  expect(cells.at(-2)).toMatch(/s$/);
  await row.scrollIntoViewIfNeeded();
  await page.screenshot({ path: `${SHOTS}/32-n4-runs-group-row.png` });
});
