/**
 * WM4/WM5/WM9 workspace-lifecycle FE verification (session-scoped, not
 * committed): from the sidebar switcher a user creates a workspace and is
 * dropped into it; from Settings an owner deletes one (danger zone, type-the-
 * name confirm) and a member leaves one — each landing back in the previous
 * workspace. Drives the running dev stack at :5173.
 */

import { expect, test, type Page } from '@playwright/test';

const STAMP = Date.now();
const ADA = { name: 'Owner Ada', email: `life-a-${STAMP}@example.com`, password: 'life-a-password-1' };

async function register(page: Page) {
  await page.goto('/register');
  await page.getByLabel('Name').fill(ADA.name);
  await page.getByLabel('Email').fill(ADA.email);
  await page.getByLabel('Password').fill(ADA.password);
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

test('WM4/WM5/WM9 create, delete, and leave', async ({ page }) => {
  await register(page); // "Owner Ada's workspace"
  const home = "Owner Ada's workspace";

  // -- create a workspace from the switcher and land in it --------------------
  await createWorkspace(page, `Zeta ${STAMP}`);

  // -- delete it from the Settings danger zone → land back in home ------------
  await page.getByRole('link', { name: 'Settings' }).click();
  await page.waitForURL('**/settings');
  await page.getByRole('button', { name: 'Delete workspace…' }).click();
  await page.getByLabel('Type the workspace name to confirm').fill(`Zeta ${STAMP}`);
  await page.getByRole('button', { name: 'Delete workspace', exact: true }).click();
  await page.waitForURL('**/dashboard');
  await expect(page.getByRole('button', { name: 'Switch workspace' })).toContainText(home);

  // -- create another, then leave it from the Members tab → land back home ----
  await createWorkspace(page, `Theta ${STAMP}`);
  await page.getByRole('link', { name: 'Settings' }).click();
  await page.getByRole('tab', { name: 'Members' }).click();
  await page.getByRole('button', { name: 'Leave workspace' }).click();
  await page.waitForURL('**/dashboard');
  await expect(page.getByRole('button', { name: 'Switch workspace' })).toContainText(home);
});
