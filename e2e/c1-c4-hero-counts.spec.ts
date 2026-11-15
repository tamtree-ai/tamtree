/**
 * run-detail-usefulness C1, C4: the run hero hears the safety checks, and a
 * crew run's steps are its step tree's work rows, the same count on the hero,
 * the runs list and the conversation's turn.
 */
import { expect, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const CHAT = process.env.N_CHAT ?? '01a1d9b6-d5f0-7b4c-96f9-f5c81137c40d';
const TURN = process.env.N_TURN ?? '01a1d9b6-d607-71da-89ae-f579d986d464';
const WORKFLOW_RUN = process.env.C4_WORKFLOW_RUN ?? '01a1dd50-699b-76c8-8dc0-1b52ab89cd15';
const SHOTS = process.env.SHOT_DIR ?? 'test-results';

test('the hero agrees with the checks and with the list', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  // C1 + C4 on the crew turn whose two checks could not run.
  await page.goto(`/runs/${TURN}`);
  await expect(page.getByText('Finished unchecked')).toBeVisible({ timeout: 30_000 });
  const lede = page.getByText(/steps? ran in/).first();
  console.log('crew lede |', await lede.innerText());
  await expect(lede).toContainText('went out unchecked');
  await page.evaluate(() => document.querySelectorAll('*').forEach((el) => { if (el.scrollTop > 0) el.scrollTop = 0; }));
  await page.waitForTimeout(400);
  await page.screenshot({ path: `${SHOTS}/35-c1-c4-crew-hero.png`, clip: { x: 0, y: 0, width: 1440, height: 420 } });
  const steps = (await lede.innerText()).match(/(\d+) steps? ran/)?.[1];

  // The conversation's turn says the same count.
  await page.goto(`/conversations/${CHAT}`);
  const facts = page.getByRole('list', { name: 'Turn 1 facts' });
  await expect(facts).toContainText(`${steps} steps`, { timeout: 30_000 });

  // A workflow run's hero, for the definition-based total.
  await page.goto(`/runs/${WORKFLOW_RUN}`);
  await expect(page.getByText(/of \d+ steps?|steps? ran/).first()).toBeVisible({ timeout: 30_000 });
  await page.screenshot({ path: `${SHOTS}/36-c4-workflow-hero.png`, clip: { x: 0, y: 0, width: 1440, height: 420 } });
});
