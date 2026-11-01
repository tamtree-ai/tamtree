/**
 * CE9 + CE10 — the Crew step's two authoring dead ends from the G3 journey.
 *
 * CE9: the Crew step's picker offers "＋ New crew…". It creates an AI-crew
 * workflow, opens it in a new tab and selects it here, still "publish first"
 * until it is published.
 *
 * CE10: a Crew step fed a bare Manual trigger's empty item fails before any
 * model call, with a sentence that says how to give the crew a message —
 * instead of the crew answering `{}` with a guess.
 *
 * Drives a running dev stack (`make infra`, API + Vite, `tamtree worker`)
 * seeded with `tamtree seed --dev`; the worker must poll `tq-crew`.
 */

import { expect, test, type Page } from '@playwright/test';

import { saveFlow } from './editor-save';
import { runDraft } from './run-draft';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const PUBLISHED_CREW = 'Order Status (crew, answer shape demo)';

async function login(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

/** A new pipeline (Manual trigger) with a Crew step added, its panel open. */
async function pipelineWithCrewStep(page: Page) {
  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  const flowId = page.url().match(/flows\/([^/]+)\/edit/)![1];

  // T4.3: every add goes through the "Add step" dialog, after the trigger.
  // A card's name is its display name plus its description.
  await page.locator('.react-flow__node').first().click();
  await page.getByRole('button', { name: 'Add step' }).click();
  const dialog = page.getByRole('dialog', { name: 'Add a step' });
  await dialog.getByLabel('Search all steps').fill('crew');
  await dialog.getByRole('button', { name: /^Crew\W*Runs a whole crew/ }).first().click();
  await expect(dialog).toBeHidden();
  const crewNode = page.locator('.react-flow__node', { hasText: 'Crew' });
  await expect(crewNode).toBeVisible();
  await crewNode.click();
  const picker = page.getByRole('combobox', { name: 'Crew' });
  await expect(picker).toBeVisible();
  return { flowId, picker };
}

test('CE9: "＋ New crew…" creates a crew, opens it and selects it', async ({ page, context }) => {
  await login(page);
  const { flowId, picker } = await pipelineWithCrewStep(page);

  // Keyboard, not a click: in the e2e viewport the canvas pane sits over
  // the step panel's trigger and takes the pointer (to check by eye).
  await picker.focus();
  await picker.press('Enter');
  const popup = context.waitForEvent('page');
  await page.getByRole('option', { name: '＋ New crew…' }).click();
  const tab = await popup;
  await tab.waitForURL('**/flows/*/edit');
  const crewId = tab.url().match(/flows\/([^/]+)\/edit/)![1];
  await tab.close();

  // Selected here at once, and honest that it can't run yet.
  await expect(picker).toContainText('publish first');
  await expect(page.getByText(/^Publish New crew( \d+)? to run it here\.$/)).toBeVisible();

  const crew = await page.request.get(`/api/flows/${crewId}`).then((r) => r.json());
  expect(crew.flow_type).toBe('crew');
  await saveFlow(page);
  await expect
    .poll(async () => {
      const flow = await page.request.get(`/api/flows/${flowId}`).then((r) => r.json());
      const step = flow.definition.nodes.find((n: { type: string }) => n.type === 'tamtree.crew');
      return step?.params.crew_flow_id ?? '';
    })
    .toBe(crewId);
});

test('CE10: a crew given no message fails early and says how to fix it', async ({ page }) => {
  await login(page);
  const { picker } = await pipelineWithCrewStep(page);
  // Keyboard, not a click: in the e2e viewport the canvas pane sits over
  // the step panel's trigger and takes the pointer (to check by eye).
  await picker.focus();
  await picker.press('Enter');
  await page.getByRole('option', { name: PUBLISHED_CREW, exact: true }).click();
  await saveFlow(page);

  await runDraft(page);
  await page.getByRole('button', { name: 'Run details' }).click();
  await page.getByRole('menuitem', { name: 'Open run page' }).click();
  await page.waitForURL('**/runs/*');

  await expect(page.getByText(/This crew got no message/).first()).toBeVisible({
    timeout: 30_000,
  });
  const runId = page.url().match(/runs\/([^/?#]+)/)![1];
  const run = await page.request.get(`/api/runs/${runId}`).then((r) => r.json());
  // "Before any model call" is the harness test's to prove
  // (`test_harness.py -k no_message`); here, that the run says so.
  expect(run.status).toBe('failed');
});
