/**
 * bedrock-aws-role B4.2 — what only a browser can answer about a Bedrock model
 * that signs in through an AWS role connection.
 *
 * - **The role is the default way in.** Choosing Bedrock opens on "AWS role";
 *   picking a connection is enough to add the model, and its page then names
 *   the shared connection in the hero and the rail.
 * - **"Create new" comes back.** The model form sends you to a new AWS role
 *   connection with the purpose (its setup step's choice) preset; its setup hands out the Bedrock (and
 *   "Both") commands; saving the role ARN returns to the model form with what
 *   you had typed and the new connection chosen.
 *
 * Needs no worker and no AWS: nothing here calls STS or Bedrock (the setup's
 * principal comes from `TAMTREE_AWS_PRINCIPAL_ARN`). The live Test is the
 * manual gate's (B4.1). Screenshots go to `SHOT_DIR` (default
 * `test-results/bedrock-role`).
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const CSRF = { 'X-Tamtree-Client': 'studio' };
const SHOTS = process.env.SHOT_DIR ?? 'test-results/bedrock-role';
const ROLE_ARN = 'arn:aws:iam::123456789012:role/tamtree-bedrock-e2e';

async function signIn(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

async function roleConnection(page: Page, name: string): Promise<string> {
  const response = await page.request.post('/api/credentials', {
    headers: CSRF,
    data: { name, type: 'aws_role', data: { role_arn: ROLE_ARN, region: 'us-east-1' } },
  });
  expect(response.status(), await response.text()).toBe(201);
  return (await response.json()).id as string;
}

async function cleanUp(page: Page, models: string[], credentials: string[]) {
  for (const id of models) await page.request.delete(`/api/models/${id}`, { headers: CSRF });
  for (const id of credentials) {
    await page.request.delete(`/api/credentials/${id}?force=true`, { headers: CSRF });
  }
}

async function chooseBedrock(page: Page) {
  await page.getByRole('combobox', { name: 'Provider' }).click();
  await page.getByRole('option', { name: 'Bedrock (AWS)' }).click();
}

async function shot(page: Page, name: string, width: number, scheme: 'light' | 'dark') {
  await page.setViewportSize({ width, height: 900 });
  await page.emulateMedia({ colorScheme: scheme });
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${SHOTS}/${width}-${scheme}-${name}.png`, fullPage: true });
}

/** A phone-width shot of a page whose state lives in its URL and on the
 *  server: the shell decides its layout on load, so shrinking an open page
 *  would shoot a desktop sidebar squeezed into 430px. */
async function phoneShot(page: Page, name: string, ready: () => Promise<void>) {
  const phone = await page.context().newPage();
  await phone.setViewportSize({ width: 430, height: 900 });
  await phone.emulateMedia({ colorScheme: 'dark' });
  await phone.goto(page.url());
  await ready.call(phone);
  await phone.waitForTimeout(300);
  await phone.screenshot({ path: `${SHOTS}/430-dark-${name}.png`, fullPage: true });
  await phone.close();
}

test('a Bedrock model signs in through a role connection, and its page says so', async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await signIn(page);
  const stamp = Date.now();
  const connectionName = `E2E Bedrock role ${stamp}`;
  const connectionId = await roleConnection(page, connectionName);
  const models: string[] = [];
  try {
    await page.goto('/models/new');
    await chooseBedrock(page);
    await expect(page.getByRole('radio', { name: /AWS role \(recommended\)/ })).toHaveAttribute(
      'aria-checked',
      'true',
    );
    await expect(page.getByLabel('AWS access key ID')).toHaveCount(0);
    await page.getByRole('textbox', { name: 'Name', exact: true }).fill(`E2E role model ${stamp}`);
    await page.getByRole('textbox', { name: 'Model', exact: true }).fill('us.anthropic.claude-haiku-4-5-20251001-v1:0');
    const add = page.getByRole('button', { name: 'Add model' });
    await expect(add).toBeDisabled();

    await page.getByRole('combobox', { name: 'AWS role connection' }).click();
    await page.getByRole('option', { name: connectionName }).click();
    await expect(page.getByText(/Shared: everything using/)).toBeVisible();
    await shot(page, '1-new-model-role', 1440, 'light');
    await expect(add).toBeEnabled();
    await add.click();

    await page.waitForURL(/\/models\/[0-9a-f-]{36}$/);
    models.push(page.url().split('/').pop()!);
    await expect(page.getByText(`AWS role · ${connectionName}`)).toBeVisible();
    await expect(page.getByText('Signs in with')).toBeVisible();
    await expect(page.getByRole('radio', { name: /AWS role \(recommended\)/ })).toHaveAttribute(
      'aria-checked',
      'true',
    );
    // Untouched, so nothing to save: the connection reads back as the saved one.
    await expect(page.getByRole('button', { name: 'Save changes' })).toBeDisabled();
    await shot(page, '2-model-detail-role', 1440, 'light');
    await expect(page.getByText(/Leave the credential fields blank/)).toHaveCount(0);
    await phoneShot(page, '2-model-detail-role', async function (this: Page) {
      await expect(this.getByText(`AWS role · ${connectionName}`)).toBeVisible();
    });
  } finally {
    await cleanUp(page, models, [connectionId]);
  }
});

test('Create new comes back to the model with the new connection chosen', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await signIn(page);
  const stamp = Date.now();
  const modelName = `E2E parked model ${stamp}`;
  const credentials: string[] = [];
  try {
    await page.goto('/models/new');
    await chooseBedrock(page);
    await page.getByRole('textbox', { name: 'Name', exact: true }).fill(modelName);
    await page.getByRole('textbox', { name: 'Model', exact: true }).fill('us.anthropic.claude-haiku-4-5-20251001-v1:0');
    await page.getByRole('link', { name: 'Create new AWS role connection' }).click();

    await page.waitForURL('**/credentials/new?*');
    await expect(page.getByRole('heading', { name: 'New credential' })).toBeVisible();
    const connectionName = page.getByRole('textbox', { name: 'Name', exact: true });
    await connectionName.fill(`E2E new role ${stamp}`);
    await expect(connectionName).toHaveValue(`E2E new role ${stamp}`);
    await page.getByRole('button', { name: 'Save & continue setup' }).click();

    // The setup opens on Bedrock, naming a Bedrock role and its own template,
    // with nothing of Lambda in the command.
    await page.waitForURL(/\/credentials\/[0-9a-f-]{36}\/edit\?step=create-role&choice=bedrock&return_to=/);
    credentials.push(new URL(page.url()).pathname.split('/')[2]);
    await expect(page.getByRole('radio', { name: /Bedrock models/ })).toHaveAttribute(
      'aria-checked',
      'true',
    );
    const cli = page.getByText(/aws cloudformation deploy/);
    await expect(cli).toContainText(/--stack-name tamtree-bedrock-[0-9a-f]{8} /);
    await expect(cli).toContainText("'BedrockModels=*'");
    await expect(cli).toContainText('--template-file tamtree-bedrock-role.yaml ');
    await expect(cli).not.toContainText(/lambda/i);
    // Step 2 looks for the ARN in the stack step 1 just named.
    const arn = page.getByText(/aws cloudformation describe-stacks/);
    await expect(arn).toContainText(/--stack-name tamtree-bedrock-[0-9a-f]{8} /);
    await shot(page, '3-setup-bedrock', 1440, 'light');

    // Both: one role with a name of its own, from the combined template.
    await page.getByRole('radio', { name: /^Both/ }).click();
    await expect(cli).toContainText(/--stack-name tamtree-functions-bedrock-[0-9a-f]{8} /);
    await expect(cli).toContainText("'BedrockModels=*'");
    await expect(cli).toContainText('--template-file tamtree-lambda-bedrock-role.yaml ');
    await expect(arn).toContainText(/--stack-name tamtree-functions-bedrock-[0-9a-f]{8} /);
    await shot(page, '4-setup-both', 1440, 'light');
    await phoneShot(page, '3-setup-bedrock', async function (this: Page) {
      // Both the deploy command and step 2's lookup name the stack.
      await expect(this.getByText(/deploy --stack-name tamtree-bedrock-/)).toBeVisible();
    });

    await page.getByLabel('Role ARN').fill(ROLE_ARN);
    await page.getByRole('button', { name: 'Save changes' }).click();
    await expect(page.getByText(/Back to where you were, with “E2E new role/)).toBeVisible();

    // Back on the model form: what was typed, with the new connection chosen.
    await page.waitForURL(/\/models\/new$/);
    await expect(page.getByRole('textbox', { name: 'Name', exact: true })).toHaveValue(modelName);
    await expect(page.getByRole('textbox', { name: 'Model', exact: true })).toHaveValue('us.anthropic.claude-haiku-4-5-20251001-v1:0');
    await expect(page.getByRole('link', { name: `E2E new role ${stamp}` })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Add model' })).toBeEnabled();
    await shot(page, '5-back-on-the-model', 1440, 'light');
  } finally {
    await cleanUp(page, [], credentials);
  }
});
