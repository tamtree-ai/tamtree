import { test, type Page } from '@playwright/test';

/* enterprise-ui-polish round 2: screenshots of /flows, /agents and /dashboard
   after T16-T21. Read-only against the dev DB. */
const EMAIL = 'dev@tamtree.local';
const PASSWORD = 'tamtree dev sandbox';
const SHOT_DIR = process.env.SHOT_DIR ?? '/tmp/eui2-shots';

async function login(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

async function setView(page: Page, view: 'Table' | 'Cards') {
  await page.getByRole('radio', { name: view }).click();
  await page.waitForTimeout(400);
}

async function shoot(page: Page, name: string, fullPage = false) {
  await page.waitForTimeout(600);
  await page.screenshot({ path: `${SHOT_DIR}/${name}.png`, fullPage });
}

for (const theme of ['light', 'dark'] as const) {
  test(`flows round 2 · ${theme}`, async ({ page }) => {
    test.setTimeout(120_000);
    await page.setViewportSize({ width: 1440, height: 900 });
    await login(page);
    await page.goto('/flows');
    await page.getByRole('heading', { name: 'Workflows' }).waitFor();
    /* The app's own toggle: the account preference overrides localStorage. */
    const toDark = page.getByTitle('Switch to dark theme');
    const toLight = page.getByTitle('Switch to light theme');
    if (theme === 'dark' && (await toDark.count())) await toDark.click();
    if (theme === 'light' && (await toLight.count())) await toLight.click();
    await page.getByRole('heading', { name: 'Workflows' }).waitFor();
    await page.waitForTimeout(1500);
    await setView(page, 'Table');
    await shoot(page, `${theme}-flows-table-1440`);
    await setView(page, 'Cards');
    await shoot(page, `${theme}-flows-cards-1440`);
    await page.getByRole('button', { name: 'More workflow actions' }).click();
    await shoot(page, `${theme}-flows-overflow-1440`);
    await page.keyboard.press('Escape');

    await page.getByLabel('Search workflows').fill('zzqx no such workflow');
    await shoot(page, `${theme}-flows-filtered-empty-1440`);
    await page.getByLabel('Search workflows').fill('');

    await page.setViewportSize({ width: 390, height: 844 });
    await setView(page, 'Table');
    await shoot(page, `${theme}-flows-390`);
    await page.getByRole('button', { name: 'More workflow actions' }).click();
    await shoot(page, `${theme}-flows-overflow-390`);
    await page.keyboard.press('Escape');

    await page.setViewportSize({ width: 1440, height: 900 });
    for (const path of ['/agents', '/dashboard', '/settings', '/settings/members', '/settings/workspace', '/settings/budgets']) {
      await page.goto(path);
      await page.waitForTimeout(1500);
      await shoot(page, `${theme}${path.replaceAll('/', '-')}-1440`);
    }
    // Leave the dev account on light.
    if (theme === 'dark' && (await page.getByTitle('Switch to light theme').count())) {
      await page.getByTitle('Switch to light theme').click();
    }
  });
}
