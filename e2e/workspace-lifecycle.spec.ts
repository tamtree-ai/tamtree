/**
 * WM4/WM5/WM9 workspace-lifecycle FE verification (session-scoped, not
 * committed): from the sidebar switcher a user creates a workspace and is
 * dropped into it; an owner deletes one from the Settings danger zone; a
 * non-owner leaves one from the switcher — each landing back in another
 * workspace. Drives the running dev stack at :5173.
 */

import { expect, test, type Page } from '@playwright/test';

const STAMP = Date.now();
let seq = 0;

// A unique account per call (the email must be fresh across tests; the display
// name stays stable so the "<name>'s workspace" assertions hold).
function user(name: string): { name: string; email: string; password: string } {
  seq += 1;
  return { name, email: `life-${STAMP}-${seq}@example.com`, password: 'life-password-long-1' };
}

async function register(page: Page, who: { name: string; email: string; password: string }) {
  await page.goto('/register');
  await page.getByLabel('Name').fill(who.name);
  await page.getByLabel('Email').fill(who.email);
  await page.getByLabel('Password').fill(who.password);
  await page.getByRole('button', { name: 'Create account' }).click();
  await page.waitForURL('**/dashboard');
}

async function createWorkspace(page: Page, name: string) {
  await page.getByRole('button', { name: 'Switch workspace' }).click();
  await page.getByText('Create workspace').click();
  await page.getByLabel('Name').fill(name);
  await page.getByRole('button', { name: 'Create' }).click();
  await page.waitForURL('**/dashboard');
  await expect(page.getByRole('button', { name: 'Switch workspace' })).toContainText(name);
}

test('WM4/WM9 create from the switcher, delete from the danger zone', async ({ page }) => {
  await register(page, user('Owner Ada'));
  const home = "Owner Ada's workspace";

  await createWorkspace(page, `Zeta ${STAMP}`);

  await page.getByRole('link', { name: 'Settings' }).click();
  await page.waitForURL('**/settings');
  await page.getByRole('link', { name: 'Workspace' }).click();
  await page.getByRole('button', { name: 'Delete workspace…' }).click();
  // ConfirmDialog names the value it wants in the label itself.
  await page.getByLabel(`Type Zeta ${STAMP} to confirm`).fill(`Zeta ${STAMP}`);
  await page.getByRole('button', { name: 'Delete workspace', exact: true }).click();
  await page.waitForURL('**/dashboard');
  await expect(page.getByRole('button', { name: 'Switch workspace' })).toContainText(home);
});

test('WM5 a non-owner leaves from the switcher', async ({ page, browser }) => {
  await register(page, user('Owner Ada')); // Ada owns her home and will own "Shared"

  const ben = user('Owner Ben');
  const bCtx = await browser.newContext();
  const bPage = await bCtx.newPage();
  await register(bPage, ben); // Ben owns his own home

  // Ada creates a workspace and invites Ben into it as an editor.
  await createWorkspace(page, `Shared ${STAMP}`);
  await page.getByRole('link', { name: 'Settings' }).click();
  // Settings is a hub of cards now; Members is its own page under it.
  await page.getByRole('link', { name: 'Members' }).click();
  await page.getByLabel('Email', { exact: true }).fill(ben.email);
  await page.getByLabel('Role for the invite').selectOption('editor');
  await page.getByRole('button', { name: 'Create invite' }).click();
  const linkCode = page.locator('code', { hasText: '/register?invite=' });
  await expect(linkCode).toBeVisible();
  const token = new URL((await linkCode.textContent())!.trim()).searchParams.get('invite')!;

  // Ben redeems through the login-invite path → lands in Shared as an editor.
  await bPage.goto(`/login?invite=${token}`);
  await bPage.getByLabel('Email').fill(ben.email);
  await bPage.getByLabel('Password').fill(ben.password);
  await bPage.getByRole('button', { name: 'Sign in' }).click();
  await bPage.waitForURL('**/dashboard');
  await expect(bPage.getByRole('button', { name: 'Switch workspace' })).toContainText(
    `Shared ${STAMP}`,
  );

  // As an editor (no Settings access), Ben leaves from the switcher menu and
  // lands back in his own workspace.
  await bPage.getByRole('button', { name: 'Switch workspace' }).click();
  await bPage.getByRole('button', { name: 'Leave workspace' }).click();
  await bPage.waitForURL('**/dashboard');
  await expect(bPage.getByRole('button', { name: 'Switch workspace' })).toContainText(
    "Owner Ben's workspace",
  );
  await bCtx.close();
});
