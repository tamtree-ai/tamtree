/**
 * CP-MC3 review shots: the tile → drawer → edit → tiles-updated sequence on the
 * crew canvas, in light and dark. Drives the running dev stack; writes to
 * $SHOT_DIR (default /tmp/cw-mc3-shots), same convention as the P9.x specs.
 *
 * Not an assertion suite — `member-capabilities.spec.ts` owns the behavior.
 * This exists so the checkpoint's reviewer sees what shipped.
 */

import { expect, test, type Browser, type Page } from '@playwright/test';

const DEV = { email: 'dev@tamtree.local', password: 'tamtree dev sandbox' };
const SHOTS = process.env.SHOT_DIR ?? '/tmp/cw-mc3-shots';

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
  await page.getByRole('combobox', { name: 'Agent' }).click();
  await page.getByRole('option').first().click();
  await lead.click();
  return lead;
}

/** Wait until the sliding panel has stopped moving. */
async function settle(page: Page, panel: ReturnType<Page['getByRole']>) {
  let previous = '';
  for (let i = 0; i < 20; i++) {
    const box = await panel.boundingBox();
    const current = JSON.stringify(box);
    if (current === previous) return;
    previous = current;
    await page.waitForTimeout(100);
  }
}

async function shootSequence(page: Page, scheme: 'light' | 'dark') {
  await signIn(page);
  await crewWithLead(page);

  // 1 — the crew canvas: read-through strip below, palette now just Lead +
  //     Members (3.2b), crew chat on the right.
  const tools = page.getByRole('link', { name: /^Tools:/ });
  await expect(tools).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/1-canvas-strip-${scheme}.png` });

  // 2 — the drawer, opened from the Tools tile and scrolled to that section.
  await tools.click();
  const drawer = page.getByRole('dialog');
  await expect(drawer.getByRole('link', { name: 'Open full editor' })).toBeVisible();
  // The panel slides in over 250ms and the scroll-to-section lands after it;
  // shooting on `toBeVisible` alone catches it mid-animation.
  await settle(page, drawer);
  await page.screenshot({ path: `${SHOTS}/2-drawer-open-${scheme}.png` });

  // 3 — an edit in the drawer, still on the flow-editor route behind it.
  const toolsSection = drawer.locator('div.scroll-mt-20', {
    has: page.getByRole('heading', { name: 'Tools', exact: true }),
  });
  const toolBox = toolsSection.locator('input[type=checkbox]').first();
  const wasAttached = await toolBox.isChecked();
  await toolBox.setChecked(!wasAttached);
  await page.screenshot({ path: `${SHOTS}/3-drawer-edited-${scheme}.png` });

  // 4 — saved and closed: the tiles have re-read through the shared query key.
  await drawer.getByRole('button', { name: 'Save changes' }).click();
  await expect(drawer.getByText('Saved')).toBeVisible();
  await drawer.getByRole('button', { name: 'Close' }).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await page.screenshot({ path: `${SHOTS}/4-tiles-updated-${scheme}.png` });

  // Leave the shared agent as we found it.
  await tools.click();
  const reopened = page.getByRole('dialog');
  await reopened
    .locator('div.scroll-mt-20', { has: page.getByRole('heading', { name: 'Tools', exact: true }) })
    .locator('input[type=checkbox]')
    .first()
    .setChecked(wasAttached);
  await reopened.getByRole('button', { name: 'Save changes' }).click();
  await expect(reopened.getByText('Saved')).toBeVisible();
  await reopened.getByRole('button', { name: 'Close' }).click();
}

test('CP-MC3 shots — light', async ({ page }) => {
  await shootSequence(page, 'light');
});

test('CP-MC3 shots — dark', async ({ browser }: { browser: Browser }) => {
  const context = await browser.newContext({ colorScheme: 'dark' });
  const page = await context.newPage();
  await shootSequence(page, 'dark');
  await context.close();
});
