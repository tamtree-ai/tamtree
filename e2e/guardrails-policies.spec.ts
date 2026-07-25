import { expect, test } from '@playwright/test';

// Drives the trust layer against the running dev stack: a policy from creation
// through a second version and its history, then /guardrails rendering the
// eight protections with a live action change. The activity feed and stats
// legitimately render empty on a fresh workspace — the assertions accept
// either state rather than depending on seeded guardrail events.
const DEV = { email: 'dev@tamtree.local', password: 'tamtree dev sandbox' };
const SHOTS = process.env.SHOT_DIR ?? '/tmp/guardrails-shots';

async function signIn(page: import('@playwright/test').Page) {
  await page.goto('/login');
  await page.getByLabel('Email').fill(DEV.email);
  await page.getByLabel('Password').fill(DEV.password);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await page.waitForURL('**/dashboard');
}

test('a policy carries its own history', async ({ page }) => {
  await signIn(page);

  const name = `E2E refunds ${Date.now()}`;
  await page.goto('/policies');
  await page.getByRole('button', { name: 'New policy' }).click();
  await page.getByLabel('Name').fill(name);
  await page.getByLabel('Policy text').fill('Refunds within 30 days, no exceptions.');
  await page.getByRole('button', { name: 'Save policy' }).click();

  // List → detail.
  await page.getByRole('link', { name }).click();
  await expect(page.getByRole('heading', { name })).toBeVisible();
  await expect(page.getByText('Advisory · v1')).toBeVisible();

  // An advisory policy must not claim a publish gate it doesn't have.
  await expect(page.getByText(/Advisory policies don’t gate publishing/)).toBeVisible();
  await expect(page.getByText('Read by every agent, every turn')).toBeVisible();

  await page.screenshot({ path: `${SHOTS}/policy-detail-light.png`, fullPage: true });

  // Save a second version.
  await page
    .getByLabel(/Policy text/)
    .fill('Refunds within 30 days. Escalate anything older to a human.');
  await expect(page.getByText('Unsaved changes')).toBeVisible();
  await page.getByRole('button', { name: 'Save as v2' }).click();
  await expect(page.getByText('Advisory · v2')).toBeVisible();

  // History holds both, and only the older one can be restored.
  await page.getByRole('button', { name: 'History' }).click();
  await expect(page.getByText('v2')).toBeVisible();
  await expect(page.getByText('v1')).toBeVisible();
  await expect(page.getByText('current')).toBeVisible();

  await page.getByRole('button', { name: 'Restore' }).click();
  // Restoring stages the old body as an edit — it does not rewind history.
  await expect(page.getByLabel(/Policy text/)).toHaveValue(
    'Refunds within 30 days, no exceptions.',
  );
  await expect(page.getByText('Unsaved changes')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Save as v3' })).toBeEnabled();
});

test('/guardrails shows the protections and takes a change', async ({ page }) => {
  await signIn(page);
  await page.goto('/guardrails');

  await expect(page.getByRole('heading', { name: 'Guardrails' })).toBeVisible();
  for (const name of [
    'Hide personal data',
    'Block prompt tricks',
    'Keep structured replies valid',
    'Oversized inputs',
    'Deep prompt-trick check',
    'Inappropriate content',
    'Answers must match your documents',
    'Follows your policies',
  ]) {
    await expect(page.getByText(name, { exact: true })).toBeVisible();
  }

  // The stats row reports recorded activity only — no "checks run" total
  // exists to report. Exact, or this matches the "instant checks run before…"
  // sentence in the tier callout.
  await expect(page.getByText(/Actions taken ·/)).toBeVisible();
  await expect(page.getByText('Checks run', { exact: true })).toHaveCount(0);
  await expect(page.getByText('Recent activity')).toBeVisible();
  // By role: on a workspace with no judge configured, every feed row's detail
  // quotes "no guardrail judge model configured" and would match by text.
  await expect(page.getByRole('heading', { name: 'Judge model' })).toBeVisible();

  await page.screenshot({ path: `${SHOTS}/guardrails-light.png`, fullPage: true });

  // Change one action; the row comes back marked as customised.
  await page.getByLabel('Oversized inputs — what happens').click();
  await page.getByRole('option', { name: 'Flag' }).click();
  await expect(page.getByText('Customised').first()).toBeVisible();

  // Advanced holds the honest bits, off the primary surface.
  await page.getByRole('button', { name: 'Advanced' }).first().click();
  await expect(page.getByText('If this check itself errors')).toBeVisible();

  // Put it back so re-runs start clean.
  await page.getByRole('button', { name: 'Reset to default' }).first().click();
});

test('the trust layer in dark mode', async ({ browser }) => {
  const context = await browser.newContext({ colorScheme: 'dark' });
  const page = await context.newPage();
  await signIn(page);

  await page.goto('/guardrails');
  await expect(page.getByText('Hide personal data')).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/guardrails-dark.png`, fullPage: true });

  await page.goto('/policies');
  await expect(page.getByRole('heading', { name: 'Policies' })).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/policies-dark.png`, fullPage: true });

  await context.close();
});
