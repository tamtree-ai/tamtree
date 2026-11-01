/**
 * CE14 — a Crew step with an answer shape feeds the step after it fields, not
 * a paragraph.
 *
 * The seeded "Order Status Report (answer shape demo)" pipeline is Manual
 * Trigger → Set Fields (the `message`, CE10) → Crew step → Set Fields. The Crew step runs the published "Order
 * Status (crew, answer shape demo)" with an `output_schema` of `order` and
 * `status`; the crew's scripted lead answers with `final_answer`. Set Fields
 * writes `Order {{ $json['order'] }} is {{ $json['status'] }}`, which only
 * reads as a sentence if the Crew step's item carries those fields.
 *
 * Drives a running dev stack (`make infra`, API + Vite, `tamtree worker`)
 * seeded with `tamtree seed --dev`; the worker must poll `tq-crew`.
 */

import { expect, test, type Page } from '@playwright/test';

import { runDraft } from './run-draft';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const PIPELINE = 'Order Status Report (answer shape demo)';

async function login(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

test('crew step answer shape: the next step reads the crew’s fields', async ({ page }) => {
  await login(page);
  await page.goto('/flows');
  const card = page.getByRole('link', { name: PIPELINE, exact: true });
  await expect(card).toBeVisible();
  await card.click();
  await page.waitForURL('**/flows/*/edit');

  await runDraft(page);

  await page.getByRole('button', { name: 'Run details' }).click();
  await page.getByRole('menuitem', { name: 'Open run page' }).click();
  await page.waitForURL('**/runs/*');

  // Set Fields could only build this sentence from the Crew step's fields.
  await expect(page.getByText('Order 4021 is shipped').first()).toBeVisible({ timeout: 30_000 });

  const runId = page.url().match(/runs\/([^/?#]+)/)![1];
  const steps = (await (await page.request.get(`/api/runs/${runId}/steps`)).json()) as {
    items: { node_type: string; status: string }[];
  };
  const crewStep = steps.items.find((step) => step.node_type === 'tamtree.crew');
  expect(crewStep?.status).toBe('succeeded');
});
