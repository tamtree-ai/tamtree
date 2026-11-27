/**
 * One-off Phase 4 overlay verification: register a user, open the
 * create-workspace Modal, and capture it in both themes. Confirms the new
 * modal.tsx renders (rounded-20 card, 22px title, flat primary footer button)
 * over the backdrop tint. Requires the same running stack as design-shots.
 */

import { mkdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { chromium } from 'playwright-core';

const OUT = resolve('design-shots');
const APP = process.env.TAMTREE_APP_URL ?? 'http://localhost:5173';
mkdirSync(OUT, { recursive: true });

const browser = await chromium.launch({ channel: 'chrome' });
const email = `overlay-${Date.now()}@example.com`;

for (const colorScheme of ['light', 'dark']) {
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    colorScheme,
  });
  const page = await context.newPage();
  await page.goto(`${APP}/register`, { waitUntil: 'networkidle' });
  await page.fill('#name', 'Sam Rivera');
  await page.fill('#email', `${colorScheme}-${email}`);
  await page.fill('#password', 'correct horse ok');
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
  await page.waitForLoadState('networkidle');

  await page.click('button[aria-label="Switch workspace"]');
  const createItem = page.getByRole('button', { name: 'Create workspace' });
  if (await createItem.count()) {
    await createItem.first().click();
    await page.getByRole('dialog', { name: 'Create workspace' }).waitFor();
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(500); // let the slideUp/fadeIn animation settle
    await page.screenshot({ path: `${OUT}/app-modal-create-${colorScheme}.png` });
    console.log(`  shot app-modal-create-${colorScheme}.png`);
  } else {
    console.log(`  (no create-workspace capability in ${colorScheme}; skipped)`);
  }
  await context.close();
}

await browser.close();
console.log('done');
