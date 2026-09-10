/**
 * A9 (templates-page changes): visual verification of the catalog wall and
 * two detail pages, light + dark. Same pattern as agent-page-shots.spec.ts /
 * docs-shots.spec.ts — a `shootSequence(page, scheme)` helper, `browser.
 * newContext({ colorScheme })`, one `test()` per scheme, `settled()` before
 * a shot to clear `Modal`'s fade/slide-up animation, `$SHOT_DIR` for output.
 *
 * The point (design risk register: "same-y covers") is whether the 13
 * generated `TemplateCover`s actually read as differentiated once every
 * official template is on screen, and whether any readiness status colour
 * (red/green/amber) leaks into a category wash where it shouldn't. Drives
 * the running dev stack at :5173 (see .claude/skills/verify/SKILL.md).
 */

import { expect, test, type Browser, type Page } from '@playwright/test';

const STAMP = Date.now();
const SHOTS = process.env.SHOT_DIR ?? '/tmp/p94-shots';

function user(scheme: string) {
  return {
    name: `Templates Shots ${scheme}`,
    email: `templates-shots-${scheme}-${STAMP}@example.com`,
    password: 'templates-shots-verify-1',
  };
}

async function registerFreshUser(page: Page, scheme: string) {
  const u = user(scheme);
  await page.goto('/register');
  await page.getByLabel('Name').fill(u.name);
  await page.getByLabel('Email').fill(u.email);
  await page.getByLabel('Password').fill(u.password);
  await page.getByRole('button', { name: 'Create account' }).click();
  await page.waitForURL('**/dashboard');
}

/** `page.screenshot` does not wait for animations the way `toHaveScreenshot`
 *  does, so shooting on `toBeVisible` alone can catch the Modal mid-fade. */
async function settled(page: Page) {
  await page.evaluate(() =>
    Promise.all(
      document.documentElement
        .getAnimations({ subtree: true })
        .map((animation) => animation.finished.catch(() => {})),
    ),
  );
}

async function shootSequence(page: Page, scheme: 'light' | 'dark') {
  await registerFreshUser(page, scheme);

  // -- the full catalog wall, both pages (13 official templates, PAGE_SIZE=12)
  await page.goto('/templates');
  await expect(page.getByRole('heading', { name: 'Templates', level: 1 })).toBeVisible();
  await expect(page.getByText('Looking…')).toHaveCount(0);
  await settled(page);
  await page.screenshot({ path: `${SHOTS}/wall-1-${scheme}.png`, fullPage: true });
  const nextPage = page.getByRole('button', { name: 'Next page' });
  if ((await nextPage.count()) && (await nextPage.isEnabled())) {
    await nextPage.click();
    await settled(page);
    await page.screenshot({ path: `${SHOTS}/wall-2-${scheme}.png`, fullPage: true });
  }

  // -- two visually distinct detail pages: a pipeline and a crew --------------
  for (const [slug, file] of [
    ['data-stamper', 'detail-pipeline'],
    ['support-escalation-crew', 'detail-crew'],
  ] as const) {
    await page.goto(`/templates/official/${slug}`);
    await expect(page.getByRole('heading', { name: 'Readiness', level: 3 })).toBeVisible();
    await settled(page);
    await page.screenshot({ path: `${SHOTS}/${file}-${scheme}.png`, fullPage: true });
  }
}

test('A9 templates catalog shots — light', async ({ page }) => {
  await shootSequence(page, 'light');
});

test('A9 templates catalog shots — dark', async ({ browser }: { browser: Browser }) => {
  const context = await browser.newContext({ colorScheme: 'dark' });
  const page = await context.newPage();
  await shootSequence(page, 'dark');
  await context.close();
});
