/**
 * P10.18 — the unified model picker round-trips through the stored definition.
 *
 * Add a Chat step, pick a routing tier from the grouped Model picker,
 * save, reload the editor, and the selection is still there (i.e. the picker
 * wrote `model_tier` and cleared `model_profile` into the draft, and renders
 * the pair back correctly). Fixture: `tamtree seed --dev` (same as journey).
 */

import { expect, test } from '@playwright/test';

import { saveFlow } from './editor-save';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';

test('model picker selection persists across save and reload', async ({ page }) => {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.waitForURL('**/flows/*/edit');

  // add Chat via palette search + click-to-add, then select it (display name is
  // "Chat"; the type key is still tamtree.llm_chat)
  await page.getByLabel('Search steps').fill('chat');
  await page.getByRole('button', { name: 'Chat' }).click();
  const llmNode = page.locator('.react-flow__node', { hasText: 'Chat' });
  await expect(llmNode).toBeVisible();
  await llmNode.click();

  // ONE unified picker: no separate "Model tier" row in the panel
  const picker = page.getByRole('combobox', { name: 'Model' });
  await expect(picker).toBeVisible();
  await expect(picker).toContainText('Workspace default');
  await expect(page.getByText('Model tier')).toHaveCount(0);

  // pick the Fast collection from the Collections group. `Fast` is a real
  // model collection now, seeded by the tier backfill — not an enum value — so
  // this asserts the picker is reading `/api/model-collections` for real.
  await picker.click();
  await expect(page.getByText('Collections')).toBeVisible();
  await page.getByRole('option', { name: /^Fast/ }).click();
  await expect(picker).toContainText('Fast');

  await saveFlow(page);
  await page.reload();

  // the stored pair renders back: tier still selected on the same node
  await page.locator('.react-flow__node', { hasText: 'Chat' }).click();
  await expect(page.getByRole('combobox', { name: 'Model' })).toContainText('Fast');
});
