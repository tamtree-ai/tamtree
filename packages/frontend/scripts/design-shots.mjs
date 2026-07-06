/**
 * Design-fidelity screenshot harness (P2.1a acceptance): drives the real app
 * through register → studio shell with headless Chrome and captures light +
 * dark screenshots, plus the matching demo/v2.0 reference pages when
 * TAMTREE_DESIGN_REF points at the planning repo's demo/v2.0 directory.
 * Also asserts the forced-theme override (data-theme) wins over the OS.
 *
 * Usage: node scripts/design-shots.mjs [output-dir]
 *   TAMTREE_DESIGN_REF=~/sites/multiagent/demo/v2.0  (optional, for refs)
 *   Requires `make infra` + the API (:8000) and Vite (:5173) running.
 */

import { mkdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { chromium } from 'playwright-core';

const OUT = resolve(process.argv[2] ?? 'design-shots');
const APP = process.env.TAMTREE_APP_URL ?? 'http://localhost:5173';
const REF = process.env.TAMTREE_DESIGN_REF;

mkdirSync(OUT, { recursive: true });

const browser = await chromium.launch({ channel: 'chrome' });
let failures = 0;

async function shoot(page, name) {
  await page.screenshot({ path: `${OUT}/${name}.png`, fullPage: false });
  console.log(`  shot ${name}.png`);
}

async function inBothThemes(url, name, prepare) {
  for (const colorScheme of ['light', 'dark']) {
    const context = await browser.newContext({
      viewport: { width: 1440, height: 900 },
      colorScheme,
    });
    const page = await context.newPage();
    await page.goto(url, { waitUntil: 'networkidle' });
    if (prepare) await prepare(page);
    await shoot(page, `${name}-${colorScheme}`);
    await context.close();
  }
}

// -- demo references (optional) ----------------------------------------------
if (REF) {
  await inBothThemes(`file://${resolve(REF)}/login.html`, 'ref-login');
  await inBothThemes(`file://${resolve(REF)}/dashboard.html`, 'ref-dashboard');
} else {
  console.log('TAMTREE_DESIGN_REF not set — skipping demo reference shots');
}

// -- app: login --------------------------------------------------------------
await inBothThemes(`${APP}/login`, 'app-login');

// -- app: register a throwaway user, then the studio shell --------------------
const email = `shots-${Date.now()}@example.com`;
for (const colorScheme of ['light', 'dark']) {
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    colorScheme,
  });
  const page = await context.newPage();
  await page.goto(`${APP}/register`, { waitUntil: 'networkidle' });
  await page.fill('#name', 'Malith D.');
  await page.fill('#email', `${colorScheme}-${email}`);
  await page.fill('#password', 'correct horse ok');
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
  await page.waitForLoadState('networkidle');
  await shoot(page, `app-dashboard-${colorScheme}`);

  // Forced-theme override: with the OS dark, toggling must force light.
  if (colorScheme === 'dark') {
    await page.click('button[title="Switch to light theme"]');
    const forced = await page.getAttribute('html', 'data-theme');
    const bg = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
    const pass = forced === 'light' && bg === 'rgb(244, 244, 241)';
    console.log(
      `  forced-theme override: data-theme=${forced} body=${bg} ${pass ? 'PASS' : 'FAIL'}`,
    );
    if (!pass) failures += 1;
    await shoot(page, 'app-dashboard-forced-light');
  }
  await context.close();
}

await browser.close();
console.log(failures === 0 ? 'done' : `done with ${failures} FAILURE(S)`);
process.exit(failures === 0 ? 0 : 1);
