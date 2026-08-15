/**
 * WM3/WM6 workspace-switch FE verification (session-scoped, not committed):
 * a user who belongs to two workspaces switches between them from the sidebar
 * menu, the studio re-scopes (role-gated Settings link appears/disappears, the
 * workspace name changes), and a reload lands in the last-used workspace.
 * Drives the running dev stack at :5173.
 *
 * Setup avoids any seed dependency: two fresh accounts, then account A invites
 * B (an existing user), and B redeems through the /login?invite= path (P9.3) —
 * B ends up an editor of A's workspace and the owner of their own.
 */

import { expect, test, type Page } from '@playwright/test';

const STAMP = Date.now();
const A = { name: 'Owner Ada', email: `switch-a-${STAMP}@example.com`, password: 'switch-a-password-1' };
const B = { name: 'Owner Ben', email: `switch-b-${STAMP}@example.com`, password: 'switch-b-password-1' };
const SHOTS = process.env.SHOT_DIR ?? '/tmp/workspace-switch-shots';

async function register(page: Page, who: { name: string; email: string; password: string }) {
  await page.goto('/register');
  await page.getByLabel('Name').fill(who.name);
  await page.getByLabel('Email').fill(who.email);
  await page.getByLabel('Password').fill(who.password);
  await page.getByRole('button', { name: 'Create account' }).click();
  await page.waitForURL('**/dashboard');
}

async function openSwitcher(page: Page) {
  await page.getByRole('button', { name: 'Switch workspace' }).click();
}

test('WM3/WM6 workspace switch end-to-end', async ({ page, browser }) => {
  // -- A registers (workspace "Owner Ada's workspace", A is owner) ------------
  await register(page, A);

  // -- B registers in their own context (their own workspace, B is owner) -----
  const bCtx = await browser.newContext();
  const bPage = await bCtx.newPage();
  await register(bPage, B);

  // -- A invites B (existing account) as an editor ----------------------------
  await page.getByRole('link', { name: 'Settings' }).click();
  await page.waitForURL('**/settings');
  // Settings is a hub of cards now; Members is its own page under it.
  await page.getByRole('link', { name: 'Members' }).click();
  await page.getByLabel('Email', { exact: true }).fill(B.email);
  await page.getByLabel('Role for the invite').selectOption('editor');
  await page.getByRole('button', { name: 'Create invite' }).click();
  const linkCode = page.locator('code', { hasText: '/register?invite=' });
  await expect(linkCode).toBeVisible();
  const inviteToken = new URL((await linkCode.textContent())!.trim()).searchParams.get('invite')!;

  // -- B redeems through the signed-out login-invite path: joins A's workspace -
  await bPage.goto(`/login?invite=${inviteToken}`);
  await bPage.getByLabel('Email').fill(B.email);
  await bPage.getByLabel('Password').fill(B.password);
  await bPage.getByRole('button', { name: 'Sign in' }).click();
  await bPage.waitForURL('**/dashboard');

  // -- B now lands in the inviting workspace (Ada's), as an editor ------------
  await expect(bPage.getByText("Owner Ada's workspace")).toBeVisible();
  /* Settings is in the rail for everyone now — the hub carries the two cards a
     non-admin may read. What an editor does not get is the admin sections. */
  await expect(bPage.getByRole('link', { name: 'Settings' })).toBeVisible();
  await expect(bPage.getByRole('link', { name: 'Members', exact: true })).toHaveCount(0);
  await openSwitcher(bPage);
  await expect(bPage.getByText("Owner Ben's workspace")).toBeVisible(); // the other membership
  await bPage.screenshot({ path: `${SHOTS}/1-switcher-open.png` });

  // -- switch to B's own workspace: owner there → Settings link returns --------
  await bPage.getByText("Owner Ben's workspace").click();
  await bPage.waitForURL('**/dashboard');
  await expect(bPage.getByRole('link', { name: 'Settings' })).toBeVisible();
  await expect(bPage.getByText("Owner Ben's workspace")).toBeVisible();

  // -- switch back to Ada's workspace: editor again → the admin cards go -------
  await openSwitcher(bPage);
  await bPage.getByText("Owner Ada's workspace").click();
  await bPage.waitForURL('**/dashboard');
  await bPage.goto('/settings');
  await expect(bPage.getByRole('link', { name: 'Budgets', exact: true })).toBeVisible();
  await expect(bPage.getByRole('link', { name: 'Members', exact: true })).toHaveCount(0);
  await bPage.goto('/dashboard');

  // -- reload lands in the last-used workspace (Ada's) ------------------------
  await bPage.reload();
  await bPage.waitForURL('**/dashboard');
  await expect(bPage.getByText("Owner Ada's workspace")).toBeVisible();
  await bPage.screenshot({ path: `${SHOTS}/2-landed-last-used.png` });

  await bCtx.close();
});
