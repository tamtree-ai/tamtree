/**
 * credential-setup-steps (ADR 0008) — a credential's setup as numbered steps,
 * driven in the browser.
 *
 * - **AWS role:** the new form asks for a name and region and lists what follows;
 *   the save lands on step 1; the CLI command carries the region the form
 *   asked for and highlights `<profile>`; step 2 says where the Role ARN is; saving it marks the step
 *   done, keeps the page, and the command picks up the saved region; the
 *   listing says "setup not finished" until then.
 * - **API key:** unchanged — one "Secret" section, "Save credential".
 *
 * Needs no worker and no AWS: nothing here calls STS (with no
 * `TAMTREE_AWS_PRINCIPAL_ARN` the step warns instead of naming a principal,
 * which this spec tolerates). Screenshots go to `SHOT_DIR` (default
 * `test-results/credential-setup`).
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const CSRF = { 'X-Tamtree-Client': 'studio' };
const SHOTS = process.env.SHOT_DIR ?? 'test-results/credential-setup';
const ROLE_ARN = 'arn:aws:iam::123456789012:role/tamtree-functions-e2e';

async function signIn(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

async function shot(page: Page, name: string) {
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${SHOTS}/${name}.png`, fullPage: true });
}

async function listingSays(page: Page, name: string) {
  await page.goto('/credentials');
  await page.getByPlaceholder('Search credentials…').fill(name);
  await expect(page.getByText(name, { exact: true }).first()).toBeVisible();
}

test.describe('credential setup steps', () => {
  const created: string[] = [];

  test.afterAll(async ({ request }) => {
    for (const id of created) {
      await request.delete(`/api/credentials/${id}?force=true`, { headers: CSRF });
    }
  });

  test('an AWS role is set up step by step', async ({ page }) => {
    const stamp = Date.now();
    const name = `E2E steps role ${stamp}`;
    await signIn(page);

    // (1) The new form asks what can be answered now — a name and the
    // region — and says what comes next.
    await page.goto('/credentials/new?type=aws_role');
    const save = page.getByRole('button', { name: 'Save & continue setup' });
    await expect(save).toBeDisabled();
    await expect(page.getByLabel('Role ARN')).toHaveCount(0);
    await expect(page.getByText('What happens next')).toBeVisible();
    for (const title of [
      '1 · Create the role in AWS',
      '2 · Connect the role',
      '3 · Test the connection',
    ]) {
      await expect(page.getByText(title)).toBeVisible();
    }
    await page.getByRole('textbox', { name: 'Name', exact: true }).fill(name);
    await page.getByLabel('Default region').fill('eu-west-1');
    await shot(page, '1-new-aws-role');
    await save.click();

    // (2) The save lands on step 1; the steps are in order, step 2 is next.
    await page.waitForURL(/\/credentials\/[0-9a-f-]{36}\/edit\?step=create-role$/);
    created.push(new URL(page.url()).pathname.split('/')[2]);
    const one = page.getByText('1 · Create the role in AWS');
    const two = page.getByText('2 · Connect the role');
    const three = page.getByText('3 · Test the connection');
    await expect(one).toBeVisible();
    const top = async (l: typeof one) => (await l.boundingBox())!.y;
    expect(await top(one)).toBeLessThan(await top(two));
    expect(await top(two)).toBeLessThan(await top(three));
    await expect(page.getByText('Next', { exact: true })).toBeVisible();
    for (const button of await page.getByRole('button', { name: 'Test connection' }).all()) {
      await expect(button).toBeDisabled();
    }

    // (3) Step 1: the External ID, and a command that already carries the
    // region from the new form; only the profile is left to replace.
    await expect(page.getByText('External ID', { exact: true })).toBeVisible();
    const cli = page.getByText(/aws cloudformation deploy/);
    await expect(cli).toContainText('--region eu-west-1 --profile <profile>');
    await expect(page.locator('mark', { hasText: '<profile>' }).first()).toBeVisible();
    await expect(page.locator('mark', { hasText: '<region>' })).toHaveCount(0);
    await expect(
      page.getByText(/^Replace/).filter({ hasText: 'before running it' }).first(),
      // Without an AWS identity of its own, this instance also asks for
      // `<Tamtree principal ARN>`, listed first.
    ).toContainText('<profile> before running it.');
    await shot(page, '2-step-1-functions');
    await page.getByRole('radio', { name: /Bedrock models/ }).click();
    await expect(cli).toContainText("'BedrockModels=*'");
    await expect(cli).toContainText('--template-file tamtree-bedrock-role.yaml ');
    await shot(page, '3-step-1-bedrock');

    // (4) Step 2 says where the Role ARN is: in the stack step 1's choice made.
    await expect(page.getByText('Where to find the Role ARN')).toBeVisible();
    await expect(page.getByText(/aws cloudformation describe-stacks/)).toContainText(
      /--stack-name tamtree-bedrock-[0-9a-f]{8} /,
    );

    // (6, before) The listing says the setup is not finished.
    const editUrl = page.url();
    await listingSays(page, name);
    await expect(page.getByText(/setup not finished/i).first()).toBeVisible();
    await shot(page, '4-listing-unfinished');

    // (5) Saving the ARN keeps the page and finishes step 2; the region,
    // saved by the new form, is shown as it was.
    await page.goto(editUrl);
    await expect(page.getByLabel('Default region')).toHaveValue('eu-west-1');
    await expect(page.getByRole('button', { name: 'Save changes' })).toBeDisabled();
    await page.getByLabel('Role ARN').fill(ROLE_ARN);
    await page.getByRole('button', { name: 'Save changes' }).click();
    await expect(page.getByText('Done', { exact: true })).toBeVisible();
    // What was saved is shown: the region as itself, the ARN masked.
    await expect(page.getByLabel('Default region')).toHaveValue('eu-west-1');
    await expect(page.getByLabel('Role ARN')).toHaveValue('');
    await expect(page.getByLabel('Role ARN')).toHaveAttribute('placeholder', `••••••••${ROLE_ARN.slice(-4)}`);
    expect(new URL(page.url()).pathname).toBe(new URL(editUrl).pathname);
    await expect(page.getByText(/aws cloudformation deploy/)).toContainText(
      '--region eu-west-1 --profile <profile>',
    );
    for (const button of await page.getByRole('button', { name: 'Test connection' }).all()) {
      await expect(button).toBeEnabled();
    }
    await shot(page, '5-step-2-done');

    // (6, after) No longer unfinished.
    await listingSays(page, name);
    await expect(page.getByText(/setup not finished/i)).toHaveCount(0);
  });

  test('an API key still saves from one form', async ({ page }) => {
    const name = `E2E steps key ${Date.now()}`;
    await signIn(page);

    // (7) One "Secret" section, nothing after the save.
    await page.goto('/credentials/new?type=api_key');
    await expect(page.getByRole('heading', { name: 'Secret' })).toBeVisible();
    await expect(page.getByText('What happens next')).toHaveCount(0);
    await page.getByRole('textbox', { name: 'Name', exact: true }).fill(name);
    await page.getByLabel('API key').fill('sk-e2e-not-a-real-key');
    await page.getByRole('button', { name: 'Save credential' }).click();
    await page.waitForURL(/\/credentials\?id=[0-9a-f-]{36}$/);
    const id = new URL(page.url()).searchParams.get('id')!;
    created.push(id);

    await page.goto(`/credentials/${id}/edit`);
    await expect(page.getByRole('heading', { name: 'Secret' })).toBeVisible();
    await expect(page.getByText('Next', { exact: true })).toHaveCount(0);
    await expect(page.getByRole('button', { name: 'Test connection' })).toBeEnabled();
    await shot(page, '6-api-key-edit');
  });
});
