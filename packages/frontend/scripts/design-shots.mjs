/**
 * Design-fidelity screenshot harness (P2.1b design-system adoption): drives the
 * real app through register → studio shell with headless Chrome and captures
 * light + dark screenshots. Also asserts the forced-theme override (data-theme)
 * wins over the OS.
 *
 * Usage: node scripts/design-shots.mjs [output-dir]
 *   Requires `make infra` + the API (:8000) and Vite (:5173) running.
 */

import { mkdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { chromium } from 'playwright-core';

const OUT = resolve(process.argv[2] ?? 'design-shots');
const APP = process.env.TAMTREE_APP_URL ?? 'http://localhost:5173';

mkdirSync(OUT, { recursive: true });

const browser = await chromium.launch({ channel: 'chrome' });
let failures = 0;

async function shoot(page, name) {
  await page.evaluate(() => document.fonts.ready);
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
  await page.fill('#name', 'Sam Rivera');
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
    // Read --page off the element the override is *stamped on* rather than
    // comparing against a literal: the assertion is "the forced light theme
    // won over the OS", not "the palette is still this exact hex", and a
    // hardcoded value turns every future palette change into a false failure.
    const { bg, expected } = await page.evaluate(() => ({
      bg: getComputedStyle(document.body).backgroundColor,
      expected: getComputedStyle(document.documentElement).getPropertyValue('--page').trim(),
    }));
    const hex = (rgb) => {
      const [r, g, b] = rgb.match(/\d+/g).map(Number);
      return '#' + [r, g, b].map((v) => v.toString(16).padStart(2, '0')).join('');
    };
    const pass = forced === 'light' && hex(bg) === expected.toLowerCase();
    console.log(
      `  forced-theme override: data-theme=${forced} body=${bg} (--page ${expected}) ${pass ? 'PASS' : 'FAIL'}`,
    );
    if (!pass) failures += 1;
    await shoot(page, 'app-dashboard-forced-light');
  }
  await context.close();
}

await browser.close();
console.log(failures === 0 ? 'done' : `done with ${failures} FAILURE(S)`);
process.exit(failures === 0 ? 0 : 1);
