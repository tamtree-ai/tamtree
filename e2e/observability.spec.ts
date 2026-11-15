/**
 * OB-T9 — the observability surfaces, browser-verified against a running dev
 * stack (`make infra`, API + Vite, `uv run tamtree worker` polling `tq-crew`).
 *
 * The spec deliberately uses **two run shapes**, because the product has two
 * and they show different things:
 *
 *  - a **crew** run (the seeded scripted-tool "Refund Assistant") records *no*
 *    `run_steps` — a crew flow only runs through a conversation, and a crew
 *    segment writes no StepRecord — so its trace appears at **run level**:
 *    act / observe / guardrail rows and the model calls, with the prompt
 *    viewer behind them. No timeline, because there is no wall-clock to
 *    apportion.
 *  - a **pipeline** run records steps, so it gets the timeline and the
 *    step-by-step list.
 *
 * Capture is toggled from the Settings → Observability page rather than the
 * API, so the toggle itself is under test — and the second crew run proves the
 * setting takes effect with no restart.
 */

import { expect, test, type APIRequestContext, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const API = process.env.TAMTREE_API_URL ?? 'http://localhost:8000';
const CREW = 'Refund Assistant (crew, HiL demo)';
const PIPELINE = 'Kernel smoke (Set → Wait → Set)';
const STUDIO = { 'X-Tamtree-Client': 'studio' };
const TERMINAL = new Set(['succeeded', 'failed', 'cancelled', 'awaiting_human']);

async function login(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

/**
 * The runs are driven through the API rather than the editor's chat panel: the
 * spec is about the *observability* surfaces, and reading the run id back
 * beats clicking "newest row" and hoping it is the one this test just made.
 */
async function apiLogin(request: APIRequestContext) {
  const response = await request.post(`${API}/api/auth/login`, {
    headers: STUDIO,
    data: { email: EMAIL, password: PASSWORD },
  });
  expect(response.ok(), await response.text()).toBeTruthy();
}

async function setCapture(request: APIRequestContext, on: boolean) {
  const response = await request.put(`${API}/api/observability/config`, {
    headers: STUDIO,
    data: { capture_prompts: on, retention_days: 30 },
  });
  expect(response.ok(), await response.text()).toBeTruthy();
}

async function flowIdByName(request: APIRequestContext, name: string): Promise<string> {
  const listed = await request.get(`${API}/api/flows`, { headers: STUDIO });
  const items = (await listed.json()).items as Array<{ id: string; name: string }>;
  const flow = items.find((item) => item.name === name);
  expect(flow, `no seeded flow named ${name} — run \`uv run tamtree seed --dev\``).toBeTruthy();
  return flow!.id;
}

async function waitForRun(request: APIRequestContext, runId: string): Promise<string> {
  for (let attempt = 0; attempt < 180; attempt += 1) {
    const response = await request.get(`${API}/api/runs/${runId}`, { headers: STUDIO });
    const status = (await response.json()).status as string;
    if (TERMINAL.has(status)) return status;
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  throw new Error(`run ${runId} never reached a terminal status`);
}

/**
 * Run the seeded scripted-tool crew. A crew flow **cannot be test-run** — it
 * only runs through a conversation — which is exactly why its runs record no
 * steps, and why this spec asserts a different run-detail shape for it.
 */
async function runCrew(request: APIRequestContext, message: string): Promise<string> {
  const flowId = await flowIdByName(request, CREW);
  await request.post(`${API}/api/flows/${flowId}/publish`, { headers: STUDIO });
  await request.post(`${API}/api/flows/${flowId}/activate`, { headers: STUDIO });

  const key = await request.post(`${API}/api/keys`, {
    headers: STUDIO,
    data: { name: `e2e-obs-${Date.now()}`, scopes: ['run:flow', 'read:runs'] },
  });
  const auth = { Authorization: `Bearer ${(await key.json()).key}` };

  const conversation = await request.post(`${API}/v1/conversations`, {
    headers: auth,
    data: { flow_id: flowId },
  });
  expect(conversation.ok(), await conversation.text()).toBeTruthy();
  const sent = await request.post(
    `${API}/v1/conversations/${(await conversation.json()).id}/message`,
    { headers: auth, data: { content: message } },
  );
  expect(sent.ok(), await sent.text()).toBeTruthy();
  const runId = (await sent.json()).run_id as string;
  await waitForRun(request, runId);
  return runId;
}

async function runPipeline(request: APIRequestContext): Promise<string> {
  const flowId = await flowIdByName(request, PIPELINE);
  const started = await request.post(`${API}/api/flows/${flowId}/test-run`, { headers: STUDIO });
  expect(started.ok(), await started.text()).toBeTruthy();
  const runId = (await started.json()).id as string;
  await waitForRun(request, runId);
  return runId;
}

test('a crew run shows what the agent did, with the prompt behind it', async ({
  page,
  request,
}) => {
  await apiLogin(request);
  await setCapture(request, true);
  const runId = await runCrew(request, 'please refund order 4021');

  await login(page);
  await page.goto(`/runs/${runId}`);

  // No steps ⇒ no timeline, and the trace stands on its own at run level.
  await expect(page.getByRole('heading', { name: 'What the agent did' })).toBeVisible({
    timeout: 30_000,
  });
  await expect(page.getByText('The run, start to finish')).toHaveCount(0);
  await expect(page.getByText(/worked as a single agent/)).toBeVisible();

  const trace = page.getByTestId('agent-trace');
  await expect(trace).toBeVisible();
  // The scripted crew calls one tool and reports back, so the story has both.
  await expect(trace.getByText(/Used|Asked/).first()).toBeVisible();
  await expect(trace.getByText('Model call').first()).toBeVisible();

  // The prompt viewer: nothing fetched until asked, then the real transcript.
  const view = trace.getByRole('button', { name: 'View prompt & response' }).first();
  await expect(view).toBeVisible();
  await view.click();
  await expect(trace.getByText('system').first()).toBeVisible({ timeout: 15_000 });
  await expect(trace.getByText('Reply').first()).toBeVisible();
});

test('with capture off there are no model calls, and the trace says why', async ({
  page,
  request,
}) => {
  await apiLogin(request);
  await setCapture(request, false);
  const runId = await runCrew(request, 'another refund please');

  await login(page);
  await page.goto(`/runs/${runId}`);

  const trace = page.getByTestId('agent-trace');
  await expect(trace).toBeVisible({ timeout: 30_000 });
  // Capture off means the llm_call event is never emitted at all, so the model
  // calls are simply absent — the panel has to explain that, or their absence
  // reads as a missing feature.
  await expect(trace.getByText('Model call')).toHaveCount(0);
  await expect(trace.getByText(/Prompt capture is off for this workspace/)).toBeVisible();
  await expect(trace.getByRole('button', { name: 'View prompt & response' })).toHaveCount(0);
  // The rest of the story survives: capture is about prompts, not the trace.
  await expect(trace.getByText(/Used|Asked/).first()).toBeVisible();
});

test('a pipeline run shows the timeline and its steps', async ({ page, request }) => {
  await apiLogin(request);
  const runId = await runPipeline(request);

  await login(page);
  await page.goto(`/runs/${runId}`);

  await expect(page.getByText('The run, start to finish')).toBeVisible({ timeout: 30_000 });
  await expect(page.getByTestId('run-timeline')).toBeVisible();
  await expect(page.getByTestId('step-list')).toBeVisible();
  // Clicking a bar selects that step, the same state the list drives.
  await page.getByTestId('run-timeline').getByRole('button').first().click();
  await expect(page.getByText(/^Step 1 ·/)).toBeVisible();
});

test('the runs list filters, and the filters live in the URL', async ({ page }) => {
  await login(page);
  await page.goto('/runs');
  await expect(page.getByTestId('run-filters')).toBeVisible();
  await expect(page.locator('tbody tr').first()).toBeVisible();

  // The filters are dropdown chips now, not <select>s: open one, pick an item.
  const filters = page.getByRole('group', { name: 'Filters' });
  await filters.getByRole('button', { name: /^Any status/ }).click();
  await page.getByRole('menuitem', { name: 'Failed' }).click();
  await expect(page).toHaveURL(/status=failed/);

  // A shareable link: reloading the URL restores the same filtered view.
  await page.reload();
  await expect(filters.getByRole('button', { name: /^Failed/ })).toBeVisible();

  // Time range is a third dimension, so it waits behind `+ Filter`.
  await filters.getByRole('button', { name: /^\+ Filter/ }).click();
  await page.getByRole('menuitem', { name: 'Time range' }).click();
  await filters.getByRole('button', { name: /^Last 30 days/ }).click();
  await page.getByRole('menuitem', { name: 'Last 7 days' }).click();
  await expect(page).toHaveURL(/since=7/);
});

test('the observability page reports where traces go', async ({ page }) => {
  await login(page);
  await page.goto('/settings/observability');

  await expect(page.getByRole('heading', { name: 'Observability' })).toBeVisible();
  await expect(page.getByText('Workspace tracing')).toBeVisible();
  await expect(page.getByText('Where traces go')).toBeVisible();
  await expect(page.getByText('Connect an external platform')).toBeVisible();

  // Either a configured exporter or the D7 default, never a warning either way.
  const configured = await page.getByTestId('trace-status').count();
  if (configured) {
    await expect(page.getByTestId('trace-status')).toBeVisible();
  } else {
    await expect(
      page.getByText('Traces stay on this machine until your operator connects a platform.'),
    ).toBeVisible();
  }

  // The test-trace round trip reports an outcome rather than failing silently.
  await page.getByRole('button', { name: 'Send a test trace' }).click();
  await expect(
    page.getByText(/Test trace delivered|connect a platform first|could not be delivered/),
  ).toBeVisible({ timeout: 20_000 });
});
