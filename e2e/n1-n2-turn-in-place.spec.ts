/**
 * run-detail-usefulness N1, N2: on the conversation page each turn carries a
 * facts strip and a Run details button that opens the turn's steps in place,
 * with "Open full page" on to `/runs/:id`.
 */
import { expect, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const CHAT = process.env.N_CHAT ?? '01a1d9b6-d5f0-7b4c-96f9-f5c81137c40d';
const TURN = process.env.N_TURN ?? '01a1d9b6-d607-71da-89ae-f579d986d464';
const SHOTS = process.env.SHOT_DIR ?? 'test-results';

test('a turn opens its run in place and says what it came to', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  await page.goto(`/conversations/${CHAT}`);
  // N2: the facts strip, with members and checks read off the turn's trace.
  const facts = page.getByRole('list', { name: 'Turn 1 facts' });
  await expect(facts).toContainText(/\d+ steps?/, { timeout: 30_000 });
  console.log('turn 1 facts |', (await facts.locator('li').allInnerTexts()).join(' | '));
  const details = page.getByRole('button', { name: /Turn 1, \w+: show run details/ });
  await expect(details).toHaveAttribute('aria-expanded', 'false');
  await details.scrollIntoViewIfNeeded();
  await page.screenshot({ path: `${SHOTS}/33-n2-turn-facts.png` });

  // N1: the turn's steps, in place.
  await details.click();
  const full = page.getByRole('link', { name: 'Open full page' });
  await expect(full).toHaveAttribute('href', `/runs/${TURN}`);
  await full.scrollIntoViewIfNeeded();
  await page.waitForTimeout(500);
  await page.screenshot({ path: `${SHOTS}/34-n1-turn-in-place.png` });

  await page.getByRole('button', { name: /Turn 1, \w+: hide run details/ }).click();
  await expect(full).toHaveCount(0);
  await page.getByRole('button', { name: /Turn 1, \w+: show run details/ }).click();
  await page.getByRole('link', { name: 'Open full page' }).click();
  await page.waitForURL(`**/runs/${TURN}`);
});
