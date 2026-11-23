/**
 * Docs screenshot harness (docs-completeness Phase 6). Drives the running dev
 * stack — same pattern as agent-page-shots.spec.ts and agents-listing-shots.spec.ts
 * (settled(), SHOT_DIR, light/dark) — and shoots one illustrative frame per doc
 * area, proven here on three: the Agents list (tamtree-docs: docs/user-guide/agents-and-ai/agents.md), the crew editor
 * with the Composer panel open (tamtree-docs: docs/user-guide/workflows/describe-it.md), and a run's detail page
 * (tamtree-docs: docs/user-guide/runs/watching-runs.md §4).
 *
 * `make docs-shots` runs this against `make dev` with `SHOT_DIR` set to the docs repo's
 * `docs/assets/screenshots` (`../tamtree-docs` by default), so the output lands where the docs pages `![alt](../assets/screenshots/...)`
 * expect it. State comes entirely from `tamtree seed --dev` — no hand-made
 * workspace, so anyone can regenerate these by reseeding and re-running.
 */

import { expect, test, type Page } from '@playwright/test';

const DEV = { email: 'dev@tamtree.local', password: 'tamtree dev sandbox' };
const SHOTS = process.env.SHOT_DIR ?? '/tmp/docs-shots';

/** `page.screenshot` does not wait for animations the way `toHaveScreenshot`
 *  does, so shooting on `toBeVisible` alone can catch a panel mid-fade. */
async function settled(page: Page) {
  await page.evaluate(() =>
    Promise.all(
      document.documentElement
        .getAnimations({ subtree: true })
        .map((animation) => animation.finished.catch(() => {})),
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

async function shootAgentsList(page: Page, scheme: string) {
  await page.goto('/agents');
  await expect(page.getByRole('heading', { name: 'Agents' })).toBeVisible();
  await expect(page.getByText('Looking…')).toHaveCount(0);
  await settled(page);
  await page.screenshot({ path: `${SHOTS}/agents-list-${scheme}.png` });
}

/** The seeded `triage-crew` flow — a lead delegating to two crew members —
 *  is the one seed workflow with enough shape to be worth a shot; every other
 *  seeded flow is an untitled draft. */
async function shootComposer(page: Page, scheme: string) {
  await page.goto('/flows');
  await expect(page.getByText('Looking…')).toHaveCount(0);
  await page.getByText('triage-crew', { exact: true }).click();
  await page.waitForURL('**/flows/**');
  await expect(page.getByText('Build your crew')).toBeVisible();
  await expect(page.getByPlaceholder('Describe a change…')).toBeVisible();
  await settled(page);
  await page.screenshot({ path: `${SHOTS}/composer-${scheme}.png` });
}

/** The most recent succeeded run — content shape (progress, timing bars,
 *  step-by-step, step output) is stable even though the exact run picked by
 *  "first row" varies with what the seed's schedule has fired since. */
async function shootRunDetail(page: Page, scheme: string) {
  await page.goto('/runs');
  await expect(page.getByRole('row', { name: /Done/ }).first()).toBeVisible();
  await page.getByRole('row', { name: /Done/ }).first().click();
  await expect(page.getByText('The run, start to finish')).toBeVisible();
  await expect(page.getByText('Step by step')).toBeVisible();
  await settled(page);
  await page.screenshot({ path: `${SHOTS}/run-detail-${scheme}.png` });
}

async function shootAll(page: Page, scheme: string) {
  await signIn(page);
  await shootAgentsList(page, scheme);
  await shootComposer(page, scheme);
  await shootRunDetail(page, scheme);
}

test('docs shots — light', async ({ page }) => {
  await shootAll(page, 'light');
});

test('docs shots — dark', async ({ browser }) => {
  const context = await browser.newContext({ colorScheme: 'dark' });
  const page = await context.newPage();
  await shootAll(page, 'dark');
  await context.close();
});
