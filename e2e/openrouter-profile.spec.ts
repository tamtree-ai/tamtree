/**
 * BYO gateway (§5, CHG-G1) — OpenRouter as a first-class provider, verified
 * against the running stack rather than jsdom.
 *
 * Sign in → /models → add a profile with provider *OpenRouter*, a
 * `vendor/model` id and a key → the table labels it "OpenRouter" → Test
 * connection drives the real worker path (`POST /api/models/{id}/test` →
 * `TestConnectionWorkflow` on tq-crew → a one-token `acompletion`).
 *
 * The key here is deliberately a dummy, so the expected outcome is a *provider
 * auth error* — which is the assertion that matters: reaching OpenRouter's
 * auth check proves the whole wire path (profile → credential store → worker →
 * LiteLLM → openrouter.ai) resolved. A green result needs a real key; run with
 * TAMTREE_E2E_OPENROUTER_KEY set to assert that instead.
 */

import { expect, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const REAL_KEY = process.env.TAMTREE_E2E_OPENROUTER_KEY;
const API_KEY = REAL_KEY ?? 'sk-or-v1-not-a-real-key';

test('creates an OpenRouter profile and tests it through the worker', async ({ page }) => {
  const name = `OpenRouter ${Date.now()}`; // the dev DB persists across runs

  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  await page.goto('/models');
  await page.getByRole('button', { name: 'Add model' }).click();

  // Scoped to the form: the profile rows behind it carry per-row controls
  // labelled with their own model names.
  const form = page.locator('#model-form');
  await form.getByLabel('Provider').click();
  await page.getByRole('option', { name: 'OpenRouter' }).click();

  // A keyed gateway: an API key, and no server address to get wrong — LiteLLM
  // knows the endpoint. The placeholder is where the `vendor/` prefix is taught.
  await expect(form.getByLabel('API key')).toBeVisible();
  await expect(form.getByLabel('Server address (optional)')).toHaveCount(0);
  await expect(form.getByLabel('Model')).toHaveAttribute(
    'placeholder',
    /anthropic\/claude-sonnet-4\.5/,
  );

  await form.getByLabel('Name').fill(name);
  await form.getByLabel('Model').fill('anthropic/claude-sonnet-4.5');
  await form.getByLabel('API key').fill(API_KEY);
  await page.getByRole('button', { name: 'Save model' }).click();

  // The row reads as prose, and the key round-tripped into the credential store.
  const row = page.locator('tr', { hasText: name });
  await expect(row).toBeVisible();
  await expect(row).toContainText('OpenRouter · anthropic/claude-sonnet-4.5');
  await expect(row).toContainText('Key saved');

  await row.getByText('Test connection').click();

  if (REAL_KEY) {
    await expect(row).toContainText(/Connected \(\d+ ms\)/, { timeout: 60_000 });
    return;
  }

  // Dummy key: OpenRouter answers 401. What is being pinned is that the error
  // is the *provider's*, surfaced as a result — and that LL6 stripped the
  // endpoint URL out of it before it reached the UI.
  const result = row.locator('td').nth(4);
  await expect(result).toContainText(/auth|key|401|credential/i, { timeout: 60_000 });
  await expect(result).not.toContainText('https://');
  await expect(result).not.toContainText('openrouter.ai');
});
