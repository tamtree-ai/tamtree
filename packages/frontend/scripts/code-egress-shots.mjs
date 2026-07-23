/**
 * Screenshot the Settings → Code security tab (D-CN8 workspace egress policy),
 * light and dark. Registers a fresh workspace (its first user is owner, so the
 * admin-gated tab is reachable), sets a policy, and captures the restricted
 * state. Requires infra + API (:8000) + Vite (:5173).
 *
 * Usage: node code-egress-shots.mjs [output-dir]
 */

import { mkdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { chromium } from 'playwright-core';

const OUT = resolve(process.argv[2] ?? 'code-egress-shots');
const APP = process.env.TAMTREE_APP_URL ?? 'http://localhost:5173';
mkdirSync(OUT, { recursive: true });

const browser = await chromium.launch({ channel: 'chrome' });

for (const colorScheme of ['light', 'dark']) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, colorScheme });
  const page = await context.newPage();
  page.on('pageerror', (e) => console.log(`  [pageerror] ${e.message}`));

  await page.goto(`${APP}/register`, { waitUntil: 'networkidle' });
  await page.fill('#name', 'Egress Admin');
  await page.fill('#email', `egress-${colorScheme}-${Date.now()}@example.com`);
  await page.fill('#password', 'correct horse ok');
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  await page.goto(`${APP}/settings`, { waitUntil: 'networkidle' });
  await page.getByRole('tab', { name: 'Code security' }).click();
  await page.waitForSelector('label:has-text("Allow full internet access")', { timeout: 10000 });
  await page.evaluate(() => document.fonts.ready);

  // The default (unrestricted) state, with its warning callout.
  await page.screenshot({ path: `${OUT}/code-egress-default-${colorScheme}.png` });
  console.log(`  shot code-egress-default-${colorScheme}.png`);

  // Capture the restricted state. The save interaction is covered by the
  // component test; here we seed the policy through the same API the tab calls
  // and reload, so the screenshot reflects a genuinely stored policy without a
  // timing-sensitive UI dance.
  await page.evaluate(async () => {
    const res = await fetch('/api/code-egress-policy', {
      method: 'PUT',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-Tamtree-Client': 'studio' },
      body: JSON.stringify({
        allowed_hosts: ['api.example.com', 'hooks.slack.com'],
        allow_full: false,
      }),
    });
    if (!res.ok) throw new Error(`seed policy failed: ${res.status} ${await res.text()}`);
  });
  await page.reload({ waitUntil: 'networkidle' });
  await page.getByRole('tab', { name: 'Code security' }).click();
  await page.waitForSelector('text=/A bound is set/', { timeout: 10000 });
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: `${OUT}/code-egress-restricted-${colorScheme}.png` });
  console.log(`  shot code-egress-restricted-${colorScheme}.png`);

  await context.close();
}

await browser.close();
console.log(`\nScreenshots written to ${OUT}`);
