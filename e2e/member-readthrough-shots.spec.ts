/**
 * CP-MC4 review shots: the member surfaces Task 3.3 added — the inspector's
 * pickers, a member's own capability strip, and the drawer opened over the
 * canvas from an inherited tile — in light and dark. Drives the running dev
 * stack; writes to $SHOT_DIR (default /tmp/cw-mc4-shots), same convention as
 * `member-capabilities-shots.spec.ts`.
 *
 * Not an assertion suite — `member-capabilities.spec.ts` owns the behavior.
 * This exists so the checkpoint's reviewer sees what shipped.
 */

import { expect, test, type Browser, type Page } from '@playwright/test';

import { attachFirstMemberTool } from './agent-attachments';

const DEV = { email: 'dev@tamtree.local', password: 'tamtree dev sandbox' };
const SHOTS = process.env.SHOT_DIR ?? '/tmp/cw-mc4-shots';

async function signIn(page: Page) {
  await page.goto('/login');
  await page.fill('#email', DEV.email);
  await page.fill('#password', DEV.password);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

async function crewWithLead(page: Page) {
  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('dialog', { name: 'New workflow' }).getByText('AI crew').click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');

  const lead = page.locator('.react-flow__node-tamtree').first();
  await expect(lead).toBeVisible();
  await lead.click();
  await page.getByRole('combobox', { name: 'Based on agent' }).click();
  await page.getByRole('option').first().click();
  await lead.click();
}

function inspectorOf(page: Page) {
  return page
    .getByText('A delegate subagent the lead can hand work to.')
    .locator('xpath=ancestor::div[contains(@class,"overflow-y-auto")][1]');
}

/** Wait until the sliding panel has stopped moving. */
async function settle(page: Page, panel: ReturnType<Page['getByRole']>) {
  let previous = '';
  for (let i = 0; i < 20; i++) {
    const current = JSON.stringify(await panel.boundingBox());
    if (current === previous) return;
    previous = current;
    await page.waitForTimeout(100);
  }
}

async function shootSequence(page: Page, scheme: 'light' | 'dark') {
  await signIn(page);
  await crewWithLead(page);

  // 1 — a member just added: the strip teaches instead of showing five muted
  //     tiles, and the inspector's pickers are right there.
  await page.getByRole('button', { name: 'Add member' }).click();
  const member = page.locator('.react-flow__node-member').first();
  await member.click();
  await expect(page.getByText(/This member has no tools yet/)).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/1-bare-member-${scheme}.png` });

  // 2 — equipped from the picker: the member's own five-facet strip (DoD-4).
  const inspector = inspectorOf(page);
  await attachFirstMemberTool(inspector, page);
  await expect(page.getByRole('button', { name: /^Tools: 1 tool/ })).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/2-member-strip-${scheme}.png` });

  // 3 — an inline tile scrolls the inspector to that control and flashes it.
  await page.getByRole('button', { name: /^Skills:/ }).click();
  await expect(page.locator('#member-skills')).toBeInViewport();
  await page.screenshot({ path: `${SHOTS}/3-facet-focused-${scheme}.png` });

  // 4 — based on a published agent: inherited tiles, named after their source.
  await inspector.getByRole('combobox', { name: 'Based on agent' }).click();
  await page.getByRole('option').nth(1).click();
  await expect(page.getByRole('link', { name: /^Skills:/ })).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/4-inherited-strip-${scheme}.png` });

  // 5 — an inherited tile opens that agent's drawer over the canvas, never
  //     leaving the flow route.
  await page.getByRole('link', { name: /^Skills:/ }).click();
  const drawer = page.getByRole('dialog');
  await expect(drawer.getByRole('link', { name: 'Open full editor' })).toBeVisible();
  await settle(page, drawer);
  await page.screenshot({ path: `${SHOTS}/5-inherited-drawer-${scheme}.png` });

  // Nothing to restore: the drawer was not saved, and the crew is throwaway.
  page.once('dialog', (d) => void d.accept());
  await drawer.getByRole('button', { name: 'Close' }).click();
}

test('CP-MC4 shots — light', async ({ page }) => {
  await shootSequence(page, 'light');
});

test('CP-MC4 shots — dark', async ({ browser }: { browser: Browser }) => {
  const context = await browser.newContext({ colorScheme: 'dark' });
  const page = await context.newPage();
  await shootSequence(page, 'dark');
  await context.close();
});
