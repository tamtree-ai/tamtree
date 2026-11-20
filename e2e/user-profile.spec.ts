/**
 * user-profile batch 3 verification (session-scoped): the account page, the
 * workspace mail server against the dev stack's Mailpit, an email change end
 * to end, and the start page. Drives the running dev stack at :5173.
 *
 * Makes its own account per run, invited by the dev owner (open sign-up is
 * off, SEC7), and moves it into a workspace of its own, so nothing it changes
 * lands in the dev workspace.
 */

import { expect, test, type Page } from '@playwright/test';

const STAMP = Date.now();
const USER = {
  name: 'Profile Tester',
  email: `profile-${STAMP}@example.com`,
  password: 'profile-password-1',
};
const NEW_EMAIL = `profile-new-${STAMP}@example.com`;
const SHOTS = process.env.SHOT_DIR ?? '/tmp/user-profile-shots';
const MAILPIT = 'http://localhost:8025';
const STUDIO = { 'X-Tamtree-Client': 'studio' };
const DEV = { email: 'dev@tamtree.local', password: 'tamtree dev sandbox' };

async function shot(page: Page, name: string) {
  await page.screenshot({ path: `${SHOTS}/${name}.png`, fullPage: true });
}

async function latestMail(page: Page, to: string): Promise<string> {
  for (let attempt = 0; attempt < 20; attempt++) {
    const list = await page.request.get(`${MAILPIT}/api/v1/search?query=to:${to}`);
    const messages = (await list.json()).messages as { ID: string }[];
    if (messages.length > 0) {
      const message = await page.request.get(`${MAILPIT}/api/v1/message/${messages[0].ID}`);
      return (await message.json()).Text as string;
    }
    await page.waitForTimeout(500);
  }
  throw new Error(`no mail for ${to}`);
}

test('account page, mail server, email change and start page', async ({ page }) => {
  test.setTimeout(120_000);

  // -- register through an invite, then a workspace of its own -----------------
  const devLogin = await page.request.post('/api/auth/login', { headers: STUDIO, data: DEV });
  expect(devLogin.status(), await devLogin.text()).toBe(200);
  const invite = await page.request.post('/api/workspaces/invites', {
    headers: STUDIO,
    data: { email: USER.email, role: 'viewer', expires_in_hours: 1 },
  });
  expect(invite.status(), await invite.text()).toBe(201);
  const token = (await invite.json()).token as string;
  await page.request.post('/api/auth/logout', { headers: STUDIO });
  await page.context().clearCookies();

  await page.goto(`/register?invite=${encodeURIComponent(token)}`);
  await page.getByLabel('Name').fill(USER.name);
  await page.getByLabel('Email').fill(USER.email);
  await page.getByLabel('Password').fill(USER.password);
  await page.getByRole('button', { name: /create|sign up|register|join/i }).click();
  await page.waitForURL('**/dashboard');
  const own = await page.request.post('/api/workspaces', {
    headers: STUDIO,
    data: { name: `Profile test ${STAMP}` },
  });
  expect(own.status(), await own.text()).toBe(201);
  await page.goto('/dashboard');

  // -- the sidebar user block opens the account page ---------------------------
  await page.getByRole('link', { name: /Profile Tester/ }).click();
  await page.waitForURL('**/account');
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Profile Tester');
  await expect(page.getByRole('button', { name: 'Save changes' })).toBeDisabled();
  await shot(page, '01-account-initial');

  // No mail server yet: email cannot be changed, and an owner is pointed at Settings.
  await expect(page.getByRole('button', { name: 'Change', exact: true })).toBeDisabled();
  await expect(page.getByRole('link', { name: 'Set one up in Settings' })).toBeVisible();

  // -- edit the profile --------------------------------------------------------
  await page.getByLabel('Job title').fill('Support lead');
  await page.getByLabel('Phone').fill('+94 77 123 4567');
  await page.getByRole('radio', { name: 'fern avatar' }).click();
  await page.getByRole('radio', { name: /24-hour/ }).click();
  await page.getByRole('radio', { name: /Light/ }).click();
  // Each kind has its own switch; the master switch greys them out.
  await page.getByRole('switch', { name: 'A run is waiting for approval' }).click();
  await page.getByRole('switch', { name: 'Send me notifications' }).click();
  await expect(page.getByRole('switch', { name: 'A run fails' })).toBeDisabled();
  await page.getByLabel('Start page').click();
  await page.getByRole('option', { name: 'Runs' }).click();
  await expect(page.getByText('You have unsaved changes.')).toBeVisible();
  await shot(page, '02-account-dirty');
  await page.getByRole('button', { name: 'Save changes' }).click();
  await expect(page.getByText('Saved.')).toBeVisible();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await expect(page.getByRole('button', { name: 'Save changes' })).toBeDisabled();
  await shot(page, '03-account-saved-light');

  // It survives a reload, from the account not the browser.
  await page.evaluate(() => localStorage.clear());
  await page.reload();
  await expect(page.getByLabel('Job title')).toHaveValue('Support lead');
  await expect(page.getByRole('radio', { name: 'fern avatar' })).toBeChecked();
  await expect(page.getByRole('switch', { name: 'Send me notifications' })).not.toBeChecked();
  await page.getByRole('switch', { name: 'Send me notifications' }).click();
  await expect(page.getByRole('switch', { name: 'A run is waiting for approval' })).not.toBeChecked();
  await expect(page.getByRole('switch', { name: 'A run fails' })).toBeChecked();
  await page.getByRole('button', { name: 'Save changes' }).click();
  await expect(page.getByText('Saved.')).toBeVisible();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');

  // -- photo: upload, then remove and fall back to the picked avatar -----------
  // A real image, drawn in the page: wider than tall, so the square crop runs.
  const dataUrl = await page.evaluate(() => {
    const canvas = document.createElement('canvas');
    canvas.width = 640;
    canvas.height = 400;
    const context = canvas.getContext('2d')!;
    context.fillStyle = '#2f7d5b';
    context.fillRect(0, 0, 640, 400);
    context.fillStyle = '#f4c95d';
    context.beginPath();
    context.arc(320, 200, 120, 0, Math.PI * 2);
    context.fill();
    return canvas.toDataURL('image/png');
  });
  const png = Buffer.from(dataUrl.split(',')[1], 'base64');
  await page
    .getByLabel('Choose a profile photo')
    .setInputFiles({ name: 'me.png', mimeType: 'image/png', buffer: png });
  await expect(page.getByText('Photo updated.')).toBeVisible();
  await expect(page.locator('img[src*="/avatar?v="]').first()).toBeVisible();
  await shot(page, '04-account-photo');
  await page.getByRole('button', { name: 'Remove photo' }).click();
  await expect(page.getByText('Photo removed.')).toBeVisible();
  await expect(page.locator('img[src*="/avatar?v="]')).toHaveCount(0);

  // -- Settings → Email against Mailpit ---------------------------------------
  await page.goto('/settings');
  await page.getByRole('link', { name: 'Email', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Email', level: 1 })).toBeVisible();
  await expect(page.getByText('Not set up')).toBeVisible();
  await page.getByRole('textbox', { name: 'Server' }).fill('localhost');
  await page.getByLabel('Port').click();
  await page.getByRole('option', { name: '1025' }).click();
  await page.getByRole('radio', { name: /None/ }).click();
  await page.getByLabel('From name').fill('Tamtree Dev');
  await page.getByLabel('From address').fill('no-reply@tamtree.local');
  await page.getByRole('button', { name: 'Save changes' }).click();
  await expect(page.getByText('Mail server saved.')).toBeVisible();
  await page.getByRole('button', { name: 'Send test email' }).click();
  await expect(page.getByText('Test email sent')).toBeVisible();
  await shot(page, '05-settings-email');
  expect(await latestMail(page, USER.email)).toContain('is working');

  // -- members list shows the avatar and job title -----------------------------
  await page.goto('/settings/members');
  await expect(page.getByText('· Support lead')).toBeVisible();
  await shot(page, '06-members');

  // -- times follow the account: 24-hour clock, zone named on hover ------------
  await page.goto('/settings/audit');
  const stamp = page.locator('time[title]').first();
  await expect(stamp).toBeVisible();
  await expect(stamp).not.toContainText(/AM|PM/);
  expect(await stamp.getAttribute('title')).toMatch(/\d{2}:\d{2} \S+/);
  await shot(page, '06b-audit-times');

  // -- change the email, through the mailed link -------------------------------
  await page.goto('/account');
  await page.getByRole('button', { name: 'Change', exact: true }).click();
  await page.getByLabel('New email').fill(NEW_EMAIL);
  await page.getByLabel('Current password').fill(USER.password);
  await page.getByRole('button', { name: 'Send confirmation link' }).click();
  await expect(page.getByText('Check your inbox')).toBeVisible();
  await shot(page, '07-email-change-sent');
  await page.getByRole('button', { name: 'Done' }).click();

  const mail = await latestMail(page, NEW_EMAIL);
  const link = mail.match(/http\S+\/confirm-email\?token=\S+/)?.[0];
  expect(link).toBeTruthy();
  await page.goto(new URL(link!).pathname + new URL(link!).search);
  await page.getByRole('button', { name: 'Confirm new email' }).click();
  await expect(page.getByText('Your email was changed')).toBeVisible();
  await shot(page, '08-email-confirmed');
  expect(await latestMail(page, USER.email)).toBeTruthy(); // the notice to the old inbox
  await page.goto('/account');
  await expect(page.getByLabel('Email', { exact: true })).toHaveValue(NEW_EMAIL);

  // -- password dialog validates before it sends -------------------------------
  await page.getByRole('button', { name: 'Change password' }).click();
  await page.getByLabel('New password', { exact: true }).fill('short');
  await expect(page.getByText('Use at least 10 characters.')).toBeVisible();
  await page.getByRole('button', { name: 'Cancel' }).click();

  // -- start page: sign out, sign in with the new email, land on Runs ----------
  await page.getByRole('button', { name: 'Sign out', exact: true }).click();
  await page.waitForURL('**/login');
  await page.getByLabel('Email').fill(NEW_EMAIL);
  await page.getByLabel('Password').fill(USER.password);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await page.waitForURL('**/runs');
  await page.goto('/');
  await page.waitForURL('**/runs');
  await shot(page, '09-start-page-runs');
  console.log(`PROFILE_E2E_ACCOUNT ${NEW_EMAIL}`);
});
