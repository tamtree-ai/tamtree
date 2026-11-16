/**
 * authz A10: Settings > Members > "Compare roles" shows the fixed-role
 * reference from GET /api/authz/roles. Drives the running dev stack as the
 * dev user (an owner); writes light and dark shots to $SHOT_DIR.
 */

import { expect, test, type Browser, type Locator } from '@playwright/test';

const DEV = { email: 'dev@tamtree.local', password: 'tamtree dev sandbox' };
const SHOTS = process.env.SHOT_DIR ?? '/tmp/a10-role-guide-shots';

async function checks(row: Locator): Promise<string> {
  const cells = row.getByRole('cell');
  const marks: string[] = [];
  for (let i = 1; i < (await cells.count()); i++) {
    marks.push((await cells.nth(i).getByLabel('Yes').count()) ? 'Y' : '-');
  }
  return marks.join('');
}

for (const scheme of ['light', 'dark'] as const) {
  test(`A10 compare roles — ${scheme}`, async ({ browser }: { browser: Browser }) => {
    const context = await browser.newContext({ colorScheme: scheme, viewport: { width: 1280, height: 900 } });
    const page = await context.newPage();
    await page.goto('/login');
    await page.fill('#email', DEV.email);
    await page.fill('#password', DEV.password);
    await page.click('button[type=submit]');
    await page.waitForURL('**/dashboard');

    await page.goto('/settings/members');
    await page.getByRole('button', { name: 'Compare roles' }).click();
    const dialog = page.getByRole('dialog', { name: 'Compare roles' });
    await expect(dialog.getByRole('columnheader')).toHaveText(['Permission', 'Viewer', 'Editor', 'Admin', 'Owner']);

    const row = (name: string) => dialog.getByRole('row').filter({ hasText: name });
    expect(await checks(row('read:runs'))).toBe('YYYY');
    expect(await checks(row('run:flow'))).toBe('-YYY');
    expect(await checks(row('manage:members'))).toBe('--YY');
    expect(await checks(row('delete:workspace'))).toBe('---Y');
    await expect(dialog.getByRole('row')).toHaveCount(1 + 34 + (await dialog.locator('td[colspan]').count()));

    await page.waitForTimeout(400); // modal slide-up
    await page.screenshot({ path: `${SHOTS}/compare-roles-${scheme}.png` });
    await dialog.evaluate((el) => el.scrollTo(0, el.scrollHeight));
    await page.screenshot({ path: `${SHOTS}/compare-roles-${scheme}-end.png` });
    await page.keyboard.press('Escape');
    await expect(dialog).toBeHidden();
    await page.screenshot({ path: `${SHOTS}/members-${scheme}.png` });
    await context.close();
  });
}
