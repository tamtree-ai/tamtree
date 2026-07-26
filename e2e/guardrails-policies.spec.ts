import { expect, test } from '@playwright/test';

// Drives the Trust Centre (/trust) against the running dev stack — the
// replacement for the old separate /guardrails and /policies pages, both of
// which now permanently redirect here (T4) and have been deleted outright
// (T20). Covers: writing a rule end to end through the wizard (blank →
// test → save → history), the three rule groups + a live guardrail change,
// the "turn on a check" wizard path, dark mode, and a dedicated keyboard/
// focus-trap/live-region accessibility pass on the wizard. The activity feed
// and stats legitimately render empty (or non-empty) depending on whatever
// else has run on this shared dev workspace — assertions accept either state
// rather than depending on seeded guardrail events.
const DEV = { email: 'dev@tamtree.local', password: 'tamtree dev sandbox' };
const SHOTS = process.env.SHOT_DIR ?? '/tmp/guardrails-shots';

async function signIn(page: import('@playwright/test').Page) {
  await page.goto('/login');
  await page.getByLabel('Email').fill(DEV.email);
  await page.getByLabel('Password').fill(DEV.password);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await page.waitForURL('**/dashboard');
}

test('/trust renders proof before config', async ({ page }) => {
  await signIn(page);
  await page.goto('/trust');

  await expect(page.getByRole('heading', { name: 'Trust', exact: true })).toBeVisible();

  // Hero tiles map onto the stats response with zero invention (TC-D4) — no
  // fabricated "Checks run" total exists to report. ("Stepped in" also
  // labels a columnheader in the timeline's visually-hidden a11y table —
  // .first() is the actual hero tile, which renders first in DOM order.)
  await expect(page.getByText('Stepped in', { exact: true }).first()).toBeVisible();
  await expect(page.getByText('Checks run', { exact: true })).toHaveCount(0);

  // Your rules: all three groups, and all eight first-party checks by their
  // plain-language name, never a slug.
  await expect(page.getByRole('heading', { name: 'Your rules' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Voice & brand' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Safety & privacy' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Quality & accuracy' })).toBeVisible();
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

  // The remaining sections all land on one page now.
  await expect(page.getByRole('heading', { name: 'What the checks did' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Wider protections' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Change history' })).toBeVisible();

  await page.screenshot({ path: `${SHOTS}/trust-light.png`, fullPage: true });
});

test('/trust shows the protections and takes a live change', async ({ page }) => {
  await signIn(page);
  await page.goto('/trust');

  // The Quality & accuracy card's meta line doubles as judge-model
  // management (R4's ported JudgeCard) — accept either state, this is a
  // shared dev workspace.
  await expect(page.getByLabel('Quality & accuracy reviewer')).toBeVisible();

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

test('a rule written from blank carries its own history', async ({ page }) => {
  await signIn(page);
  await page.goto('/trust');

  const name = `E2E refunds ${Date.now()}`;

  await page.getByRole('button', { name: 'Add a rule', exact: true }).click();
  await expect(page.getByRole('dialog', { name: 'Add a rule' })).toBeVisible();

  // Step 1 of 4: what kind of rule.
  await page.getByRole('radio', { name: /Write a rule/ }).click();
  await page.getByRole('button', { name: 'Next' }).click();

  // Step 2 of 4: start from blank rather than a template.
  await page.getByRole('button', { name: 'Start from blank' }).click();
  await page.getByRole('button', { name: 'Next' }).click();

  // Step 3 of 4: name + body (advisory is already the default enforcement).
  await page.getByLabel('Name').fill(name);
  await page.getByLabel('Rule text').fill('Refunds within 30 days, no exceptions.');
  await page.getByRole('button', { name: 'Next' }).click();

  // Step 4 of 4: test it (optional), then save.
  await expect(page.getByText('Optional — you can save without testing.')).toBeVisible();
  await page.getByRole('button', { name: 'Save rule' }).click();
  await expect(page.getByRole('dialog', { name: 'Add a rule' })).toHaveCount(0);

  // Appears in Voice & brand as a real policy row.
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

  // Clean up: removing it back on /trust keeps the shared workspace tidy for
  // the next run.
  await page.goto('/trust');
  const row = page.getByRole('link', { name }).locator('..');
  await row.getByRole('button', { name: 'Remove' }).click();
  await expect(page.getByRole('link', { name })).toHaveCount(0);
});

test('turning on a check via the wizard', async ({ page }) => {
  await signIn(page);
  await page.goto('/trust');

  await page.getByRole('button', { name: 'Add a rule', exact: true }).click();
  await page.getByRole('radio', { name: /Turn on a check/ }).click();
  await page.getByRole('button', { name: 'Next' }).click();

  // Step 2 of 3: pick checks to turn on. TC-D7 never pads a step with
  // nothing to do — on this dev workspace every first-party check is
  // already on, so the honest empty state is what should render (no dead
  // "Checks to turn on" group renders around it in that case).
  await expect(page.getByText('All your built-in checks are already on.')).toBeVisible();

  // The "pick" step's footer is Back/Next, not Cancel — closing here is the
  // dialog's own close control, same as a user backing out mid-flow. The
  // form is still clean (nothing selected), so it closes without a prompt.
  await page.getByRole('button', { name: 'Close' }).click();
  await expect(page.getByRole('dialog', { name: 'Add a rule' })).toHaveCount(0);
});

test('keyboard access, focus trap, and live-region announcements in the wizard', async ({
  page,
}) => {
  await signIn(page);
  await page.goto('/trust');

  await page.getByRole('button', { name: 'Add a rule', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Add a rule' });
  await expect(dialog).toBeVisible();

  // A visually-hidden live region announces the current step for screen
  // readers — it should exist and describe step 1 as soon as the dialog opens.
  const liveRegion = dialog.locator('[aria-live="polite"]');
  await expect(liveRegion).toHaveText(/What kind of rule\?/);

  // Advancing announces the next step by name.
  await page.getByRole('radio', { name: /Write a rule/ }).click();
  await page.getByRole('button', { name: 'Next' }).click();
  await expect(liveRegion).toHaveText(/Step 2 of 4: Start from a template/);

  // Focus trap: Tab from the last focusable element in the dialog wraps
  // back to the first, rather than escaping to the page behind it.
  const focusables = dialog.locator(
    'a[href], button:not([disabled]), textarea:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])',
  );
  const count = await focusables.count();
  expect(count).toBeGreaterThan(0);

  await focusables.last().focus();
  await page.keyboard.press('Tab');
  await expect(focusables.first()).toBeFocused();

  await page.keyboard.press('Shift+Tab');
  await expect(focusables.last()).toBeFocused();

  // Escape closes the dialog outright while the form is still clean.
  await page.keyboard.press('Escape');
  await expect(dialog).toHaveCount(0);
});

test('the Trust page and wizard in dark mode', async ({ browser }) => {
  const context = await browser.newContext({ colorScheme: 'dark' });
  const page = await context.newPage();
  await signIn(page);

  await page.goto('/trust');
  await expect(page.getByRole('heading', { name: 'Trust', exact: true })).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/trust-dark.png`, fullPage: true });

  await page.getByRole('button', { name: 'Add a rule', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Add a rule' });
  await expect(dialog).toBeVisible();
  // The panel slides/fades in over 350ms — wait it out so the screenshot
  // isn't a mid-animation frame.
  await dialog.locator(':scope').evaluate((el) =>
    Promise.all(el.getAnimations().map((a) => a.finished)).catch(() => undefined),
  );
  await page.screenshot({ path: `${SHOTS}/trust-wizard-dark.png`, fullPage: true });

  await context.close();
});
