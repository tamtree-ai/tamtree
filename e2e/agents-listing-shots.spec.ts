/**
 * CP-A7 review shots: the rebuilt agents listing (tasks 6.1-6.9) at three
 * catalog scales, light + dark. Drives the running dev stack; writes to
 * $SHOT_DIR. Same pattern as `agent-page-shots.spec.ts` (CP-A1).
 *
 *   SHOT_SCALE=empty  …                                    # a fresh workspace
 *   SHOT_SCALE=normal …                                    # `tamtree seed --dev`, no scale agents
 *   uv run python scripts/seed_agent_ui_scale.py --agents 180
 *   SHOT_SCALE=scale  …                                    # ~200 agents
 *
 * `empty` registers its own account, so its one shot is the real
 * empty-workspace state, not a dev workspace with the rows hidden. `normal`
 * and `scale` sign in as the dev user and shoot the {cards, table,
 * filtered-empty} triple - `empty` has no view toggle to shoot (it's not
 * rendered until at least one agent exists), so it gets one shot instead of
 * three.
 */

import { expect, test, type Browser, type Locator, type Page } from '@playwright/test';

const DEV = { email: 'dev@tamtree.local', password: 'tamtree dev sandbox' };
const SHOTS = process.env.SHOT_DIR ?? '/tmp/agents-listing-shots';
const SCALE = process.env.SHOT_SCALE ?? 'normal';
const EMPTY = SCALE === 'empty';

/** `page.screenshot` does not wait for animations the way `toHaveScreenshot`
 *  does (§7's gotcha) - settle on the root layout element first. */
async function settled(target: Locator) {
  await target.evaluate((element) =>
    Promise.all(
      element.getAnimations({ subtree: true }).map((animation) => animation.finished.catch(() => {})),
    ),
  );
}

async function signIn(page: Page) {
  await page.goto('/login');
  await page.fill('#email', DEV.email);
  await page.fill('#password', DEV.password);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

async function registerFresh(page: Page) {
  const email = `cpa7-${Date.now()}-${Math.floor(Math.random() * 1e6)}@example.com`;
  await page.goto('/register');
  await page.getByLabel('Name').fill('CP-A7 Reviewer');
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password').fill('cp-a7-password-long-1');
  await page.getByRole('button', { name: 'Create account' }).click();
  await page.waitForURL('**/dashboard');
}

async function shootSequence(page: Page, scheme: 'light' | 'dark') {
  if (EMPTY) await registerFresh(page);
  else await signIn(page);

  await page.goto('/agents');
  const main = page.locator('body');

  if (EMPTY) {
    await expect(page.getByText('No agents yet.')).toBeVisible();
    await expect(page.getByRole('link', { name: /browse agent templates/i })).toBeVisible();
    await settled(main);
    await page.screenshot({ path: `${SHOTS}/${SCALE}-1-empty-workspace-${scheme}.png`, fullPage: true });
    return;
  }

  await expect(page.getByRole('radio', { name: 'Cards' })).toHaveAttribute('aria-checked', 'true');
  await settled(main);
  await page.screenshot({ path: `${SHOTS}/${SCALE}-1-cards-${scheme}.png`, fullPage: true });

  await page.getByRole('radio', { name: 'Table' }).click();
  await expect(page.getByRole('columnheader', { name: 'Description' })).toBeVisible();
  await settled(main);
  await page.screenshot({ path: `${SHOTS}/${SCALE}-2-table-${scheme}.png`, fullPage: true });

  await page.getByLabel('Search agents').fill('zzz-no-such-agent-zzz');
  await expect(page.getByText('No agents match these filters.')).toBeVisible();
  await settled(main);
  await page.screenshot({ path: `${SHOTS}/${SCALE}-3-filtered-empty-${scheme}.png`, fullPage: true });

  // Leave the shared dev workspace's view state as found - Cards, no filter.
  await page.getByText('Clear filters').click();
  await page.getByRole('radio', { name: 'Cards' }).click();
}

test('CP-A7 agents-listing shots — light', async ({ page }) => {
  await shootSequence(page, 'light');
});

test('CP-A7 agents-listing shots — dark', async ({ browser }: { browser: Browser }) => {
  const context = await browser.newContext({ colorScheme: 'dark' });
  const page = await context.newPage();
  await shootSequence(page, 'dark');
  await context.close();
});
