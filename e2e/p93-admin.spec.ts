/**
 * P9.3 FE admin slice verification (session-scoped, not committed):
 * the settings hub and its sections, invite-link journey incl. the spent-invite 410, API-key
 * one-time reveal + revoke, flow organize dialog + filters, audit log,
 * and the non-admin gate. Drives the running dev stack at :5173.
 */

import { expect, test } from '@playwright/test';

const OWNER = { email: 'dev@tamtree.local', password: 'tamtree dev sandbox' };
const STAMP = Date.now();
const INVITEE = { name: 'Invited Editor', email: `invitee-${STAMP}@example.com`, password: 'invitee-password-1' };
const SHOTS = process.env.SHOT_DIR ?? '/tmp/p93-shots';

async function login(page: import('@playwright/test').Page, email: string, password: string) {
  await page.goto('/login');
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password').fill(password);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await page.waitForURL('**/dashboard');
}

/** The settings sections are their own URLs behind the `/settings` card hub
 *  now, so opening one means going back to the hub and clicking its card. */
async function openSetting(page: import('@playwright/test').Page, name: string) {
  await page.goto('/settings');
  await page.getByRole('link', { name, exact: true }).click();
  await expect(page.getByRole('heading', { name, level: 1 })).toBeVisible();
}

test('P9.3 admin surface end-to-end', async ({ page, browser }) => {
  // -- owner: settings in the nav, every card on the hub ----------------------
  await login(page, OWNER.email, OWNER.password);
  await expect(page.getByRole('link', { name: 'Settings' })).toBeVisible();
  await page.getByRole('link', { name: 'Settings' }).click();
  await page.waitForURL('**/settings');
  // Budgets and Observability are cards here now, not sidebar entries.
  for (const card of ['Workspace', 'Members', 'API keys', 'Audit log', 'Budgets', 'Observability']) {
    await expect(page.getByRole('link', { name: card, exact: true })).toBeVisible();
  }
  await page.screenshot({ path: `${SHOTS}/0-settings-hub.png` });

  // -- workspace rename -------------------------------------------------------
  await openSetting(page, 'Workspace');
  const nameInput = page.getByLabel('Name');
  await expect(nameInput).toHaveValue(/./); // loaded
  const originalName = await nameInput.inputValue();
  await nameInput.fill(`${originalName} ✎`);
  await page.getByRole('button', { name: 'Save changes' }).click();
  await expect(page.getByText('Saved.')).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/1-workspace-renamed.png` });
  // rename it back
  await nameInput.fill(originalName);
  await page.getByRole('button', { name: 'Save changes' }).click();
  await expect(page.getByText('Saved.')).toBeVisible();

  // -- members: create an invite, capture the one-time link -------------------
  await openSetting(page, 'Members');
  await expect(page.getByText(OWNER.email)).toBeVisible();
  await page.getByLabel('Email', { exact: true }).fill(INVITEE.email);
  await page.getByLabel('Role for the invite').selectOption('editor');
  await page.getByRole('button', { name: 'Create invite' }).click();
  const linkCode = page.locator('code', { hasText: '/register?invite=' });
  await expect(linkCode).toBeVisible();
  const inviteLink = (await linkCode.textContent())!.trim();
  await page.screenshot({ path: `${SHOTS}/2-invite-revealed.png` });
  await expect(page.getByText(INVITEE.email).first()).toBeVisible(); // pending list

  // -- invitee: register through the link in a fresh context ------------------
  const inviteeCtx = await browser.newContext();
  const inviteePage = await inviteeCtx.newPage();
  await inviteePage.goto(inviteLink);
  await expect(inviteePage.getByText('Accept your invite')).toBeVisible();
  await expect(inviteePage.getByText(/joining an existing workspace/i)).toBeVisible();
  await inviteePage.screenshot({ path: `${SHOTS}/3-register-invite.png` });
  await inviteePage.getByLabel('Name').fill(INVITEE.name);
  await inviteePage.getByLabel('Email').fill(INVITEE.email);
  await inviteePage.getByLabel('Password').fill(INVITEE.password);
  await inviteePage.getByRole('button', { name: 'Create account' }).click();
  await inviteePage.waitForURL('**/dashboard');

  /* editor: Settings is in the nav (the hub carries the two cards a non-admin
     may read), the admin cards are absent, and a typed section URL is refused. */
  await expect(inviteePage.getByRole('link', { name: 'Settings' })).toBeVisible();
  await inviteePage.goto('/settings');
  await expect(inviteePage.getByRole('link', { name: 'Budgets', exact: true })).toBeVisible();
  await expect(inviteePage.getByRole('link', { name: 'Members', exact: true })).toHaveCount(0);
  await expect(inviteePage.getByText('The rest of Settings is admin-only')).toBeVisible();
  await inviteePage.goto('/settings/members');
  await expect(inviteePage.getByText('This setting is admin-only')).toBeVisible();
  await inviteePage.screenshot({ path: `${SHOTS}/4-editor-admin-only.png` });

  // -- spent invite: registering again through the same link → 410 copy -------
  const spentCtx = await browser.newContext();
  const spentPage = await spentCtx.newPage();
  await spentPage.goto(inviteLink);
  await spentPage.getByLabel('Name').fill('Second Try');
  await spentPage.getByLabel('Email').fill(`second-try-${STAMP}@example.com`);
  await spentPage.getByLabel('Password').fill('another-password-1');
  await spentPage.getByRole('button', { name: 'Create account' }).click();
  await expect(
    spentPage.getByText(/invalid, expired, or already used — ask whoever invited you/i),
  ).toBeVisible();
  await spentPage.screenshot({ path: `${SHOTS}/5-spent-invite-410.png` });
  await spentCtx.close();

  // -- owner sees the new member with role Editor ------------------------------
  await openSetting(page, 'Members');
  const memberRow = page.locator('tr', { hasText: INVITEE.email });
  await expect(memberRow.getByLabel(`Role for ${INVITEE.email}`)).toHaveValue('editor');

  // owner may promote to admin (option exists for owners)
  await memberRow.getByLabel(`Role for ${INVITEE.email}`).selectOption('admin');
  await expect(memberRow.getByLabel(`Role for ${INVITEE.email}`)).toHaveValue('admin');
  // invited session should have been revoked by the role change (SEC-A3)
  await inviteePage.goto('/dashboard');
  await inviteePage.waitForURL('**/login**');
  await inviteeCtx.close();

  // -- API keys: one-time reveal + revoke --------------------------------------
  await openSetting(page, 'API keys');
  await page.getByLabel('Name').fill(`Verify key ${STAMP}`);
  await page.getByRole('button', { name: 'Create key' }).click();
  const keyCode = page.locator('code', { hasText: /^ttk_/ });
  await expect(keyCode).toBeVisible();
  const plaintext = (await keyCode.textContent())!.trim();
  expect(plaintext).toMatch(/^ttk_/);
  await page.screenshot({ path: `${SHOTS}/6-key-revealed.png` });

  // the minted key works against /v1
  const v1 = await page.request.get('http://localhost:8000/v1/flows', {
    headers: { Authorization: `Bearer ${plaintext}` },
  });
  expect(v1.status()).toBe(200);

  await page.getByRole('button', { name: 'Done' }).click();
  await expect(page.locator('code', { hasText: /^ttk_.{20,}/ })).toHaveCount(0); // gone after dismiss
  const keyRow = page.locator('li', { hasText: `Verify key ${STAMP}` });
  await keyRow.getByRole('button', { name: 'Revoke' }).click();
  await expect(keyRow.getByText('Revoked')).toBeVisible();
  // revoked key is dead on /v1
  const v1After = await page.request.get('http://localhost:8000/v1/flows', {
    headers: { Authorization: `Bearer ${plaintext}` },
  });
  expect(v1After.status()).toBe(401);

  // -- flows: organize dialog + filter -----------------------------------------
  await page.getByRole('link', { name: 'Workflows' }).click();
  await page.waitForURL('**/flows');
  // Table view for stable row-scoped locators below (Cards is the default).
  await page.getByRole('radio', { name: 'Table' }).click();
  const firstActions = page.getByRole('button', { name: /^Actions for/ }).first();
  await firstActions.click();
  await page.getByRole('menuitem', { name: 'Organize' }).click();
  await expect(page.getByText('Organize workflow')).toBeVisible();
  await page.getByLabel('New folder name').fill(`Ops ${STAMP}`);
  await page.getByRole('button', { name: 'Add', exact: true }).click();
  await expect(page.getByLabel('Folder', { exact: true })).toHaveValue(/./); // auto-selected new folder
  await page.getByLabel('New tag name').fill(`prod-${STAMP}`);
  await page.getByRole('button', { name: 'Add tag' }).click();
  await expect(page.getByRole('button', { name: `prod-${STAMP}` })).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  await page.screenshot({ path: `${SHOTS}/7-organize-dialog.png` });
  await page.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(page.getByText('Organize workflow')).toHaveCount(0);
  // filter by the new folder → exactly one row (the listing shows counts,
  // not names, on the row/card itself — the filter is the honest check).
  await page.getByRole('button', { name: /^Folder/ }).click();
  await page.getByRole('menuitem', { name: `Ops ${STAMP}` }).click();
  await expect(page.locator('tbody tr')).toHaveCount(1);
  await page.screenshot({ path: `${SHOTS}/8-flows-filtered.png` });
  // reset the folder filter (the "Clear filters" empty-state action only
  // renders when a filter yields zero results, which one match does not)
  await page.getByRole('button', { name: /^Folder/ }).click();
  await page.getByRole('menuitem', { name: 'Any folder' }).click();

  // -- audit log shows this session's actions ----------------------------------
  await openSetting(page, 'Audit log');
  await expect(page.getByRole('cell', { name: /^[a-z_]+\.[a-z_.]+$/ }).first()).toBeVisible();
  /* This session's actions, read through the same endpoint with its
     `target_type` filter: the page shows the newest 50 rows, and on a shared
     dev workspace another worker's traffic (one /credentials listing writes a
     `credential.access` row per decrypted credential) can push them off it. */
  const actions = async (targetType: string) => {
    const response = await page.request.get(`/api/audit?target_type=${targetType}&limit=50`, {
      headers: { 'X-Tamtree-Client': 'studio' },
    });
    expect(response.ok(), await response.text()).toBeTruthy();
    return ((await response.json()) as { items: { action: string }[] }).items.map((e) => e.action);
  };
  expect(await actions('workspace')).toContain('workspace.update');
  expect(await actions('workspace_invite')).toContain('invite.create');
  await page.screenshot({ path: `${SHOTS}/9-audit-log.png`, fullPage: true });
});
