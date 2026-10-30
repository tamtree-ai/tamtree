/**
 * Agent step (`tamtree.agent_step`) end-to-end — the Phase 2 acceptance the
 * pytest/vitest suites could not give: the summarizer pipeline built in the
 * real editor, run on the real worker, streaming real tokens.
 *
 * Manual Trigger → Set Fields (a paragraph under `text`) → Agent step with a
 * blank `prompt`, so `_item_text` feeds it the upstream item — the reported use
 * case ("summarize the previous node's output and hand it to the next step").
 * The seeded `fake` model profile answers, so no network and no key.
 *
 * Two claims jsdom cannot make:
 *  1. tokens stream — the browser's own `EventSource` is wrapped before the app
 *     loads and every `token` delta on the §17.4 run stream is recorded;
 *  2. the step's output reaches the run detail — `text` / `agent_id` /
 *     `model_profile` / `usage`, the Phase 2 output shape.
 */

import { expect, test, type Page } from '@playwright/test';

import { saveFlow } from './editor-save';
import { runDraft } from './run-draft';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';

/** Its own agent, per run: the dev workspace's default profile is a deliberately
 *  invalid Bedrock id, and which demo agents are present varies by what has been
 *  imported. Pinned to the seeded `FakeModel (dev)` profile — no network, no key. */
const AGENT_NAME = `Summarizer ${Date.now()}`;
const FAKE_PROFILE = 'FakeModel (dev)';
const SHOT_DIR = process.env.SHOT_DIR;

const ARTICLE =
  'Tamtree runs agent workflows. A pipeline is a graph of steps; a crew is a lead ' +
  'agent with members. Until now a reusable agent could only run as a crew lead, ' +
  'so summarizing one step of a pipeline meant authoring a whole crew flow.';

async function moveNode(page: Page, text: string, x: number, y: number) {
  const node = page.locator('.react-flow__node', { hasText: text });
  const box = await node.boundingBox();
  if (!box) throw new Error(`node not visible: ${text}`);
  await page.mouse.move(box.x + box.width / 2, box.y + 10);
  await page.mouse.down();
  await page.mouse.move(x, y, { steps: 10 });
  await page.mouse.up();
}

async function connect(page: Page, sourceText: string, targetText: string) {
  const source = page
    .locator('.react-flow__node', { hasText: sourceText })
    .locator('.react-flow__handle.source')
    .first();
  const target = page
    .locator('.react-flow__node', { hasText: targetText })
    .locator('.react-flow__handle.target')
    .first();
  const from = await source.boundingBox();
  const to = await target.boundingBox();
  if (!from || !to) throw new Error(`port handles not visible: ${sourceText} → ${targetText}`);
  await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
  await page.mouse.down();
  await page.mouse.move(to.x + to.width / 2, to.y + to.height / 2, { steps: 12 });
  await page.mouse.up();
}

test('runs a reusable agent as a pipeline step, streaming tokens', async ({ page }) => {
  // Record every `token` delta the app receives, before any app code runs.
  await page.addInitScript(() => {
    const win = window as unknown as { __tokens: string[]; EventSource: typeof EventSource };
    win.__tokens = [];
    const Native = win.EventSource;
    class Recording extends Native {
      constructor(url: string | URL, init?: EventSourceInit) {
        super(url, init);
        this.addEventListener('token', (event) => {
          try {
            win.__tokens.push(JSON.parse((event as MessageEvent<string>).data).delta);
          } catch {
            /* not ours */
          }
        });
      }
    }
    win.EventSource = Recording as unknown as typeof EventSource;
  });

  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  // -- the reusable agent this step will run (published on create) ------------
  const profiles = await page.request.get('/api/models').then((r) => r.json());
  const fake = profiles.items.find((p: { name: string }) => p.name === FAKE_PROFILE);
  expect(fake, `seeded profile ${FAKE_PROFILE} missing — run \`tamtree seed --dev\``).toBeTruthy();
  const created = await page.request.post('/api/agents', {
    headers: { 'X-Tamtree-Client': 'studio' },
    data: {
      name: AGENT_NAME,
      instructions: 'Summarize the text you are given in one sentence.',
      model_profile_id: fake.id,
    },
  });
  expect(created.ok(), await created.text()).toBeTruthy();

  // -- build: Manual Trigger → Set Fields → Agent step ------------------------
  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  const flowId = page.url().match(/flows\/([^/]+)\/edit/)![1];
  await expect(page.locator('.react-flow__node', { hasText: 'Manual Trigger' })).toBeVisible();

  await page.getByLabel('Search steps').fill('set fields');
  await page.getByRole('button', { name: 'Set Fields' }).click();
  await expect(page.locator('.react-flow__node', { hasText: 'Set Fields' })).toBeVisible();

  await page.getByLabel('Search steps').fill('agent step');
  await page.getByRole('button', { name: 'Agent step', exact: true }).click();
  const agentNode = page.locator('.react-flow__node', { hasText: 'Agent step' });
  await expect(agentNode).toBeVisible();

  await moveNode(page, 'Manual Trigger', 500, 300);
  await moveNode(page, 'Set Fields', 750, 450);
  await moveNode(page, 'Agent step', 1000, 600);

  await connect(page, 'Manual Trigger', 'Set Fields');
  await connect(page, 'Set Fields', 'Agent step');
  await expect(page.locator('.react-flow__edge')).toHaveCount(2);

  // the article to summarize, under a key `_item_text` reads
  await page.locator('.react-flow__node', { hasText: 'Set Fields' }).click();
  const fields = page.locator('textarea').first();
  await fields.fill(JSON.stringify({ text: ARTICLE }));
  await fields.blur();

  // -- configure: pick the reusable agent; leave `prompt` blank ---------------
  await agentNode.click();
  await page.getByRole('combobox', { name: 'Agent' }).click();
  await page.getByRole('option', { name: AGENT_NAME, exact: true }).click();
  await expect(page.getByRole('link', { name: /Edit this agent/ })).toBeVisible();

  // -- run --------------------------------------------------------------------
  await saveFlow(page);
  await runDraft(page);
  await expect(page.getByRole('status').filter({ hasText: 'Run finished' }).first()).toBeVisible({ timeout: 60_000 });

  if (SHOT_DIR) await page.screenshot({ path: `${SHOT_DIR}/agent-step-run.png`, fullPage: true });

  // 1. tokens streamed off the run stream while the step ran
  const tokens = await page.evaluate(() => (window as unknown as { __tokens: string[] }).__tokens);
  console.log(`streamed ${tokens.length} token deltas: ${JSON.stringify(tokens.join(''))}`);
  expect(tokens.length).toBeGreaterThan(0);
  expect(tokens.join('')).not.toEqual('');

  // 2. the step output is on the run detail, in the Phase 2 shape
  await page.getByRole('button', { name: 'Run details' }).click();
  await page.getByRole('menuitem', { name: 'Open run page' }).click();
  await page.waitForURL('**/runs/*');
  await expect(page.getByText('3 · Agent step', { exact: true })).toBeVisible();
  await expect(page.getByText('"text"').first()).toBeVisible();
  await expect(page.getByText('"model_profile"').first()).toBeVisible();
  await expect(page.getByText('"usage"').first()).toBeVisible();
  if (SHOT_DIR) {
    await page.screenshot({ path: `${SHOT_DIR}/agent-step-detail.png`, fullPage: true });
  }

  // the StepRecord is the step's own, and the usage the envelope ledgered is
  // the model's — the §6.5 envelope really wrapped the new node
  const runId = page.url().match(/runs\/([^/?#]+)/)![1];
  const steps = await page.request.get(`/api/runs/${runId}/steps`).then((r) => r.json());
  const record = steps.items.find(
    (s: { node_type: string }) => s.node_type === 'tamtree.agent_step',
  );
  expect(record.status).toBe('succeeded');
  expect(record.provider).toBe('fake');
  expect(record.tokens_in).toBeGreaterThan(0);
  expect(record.tokens_out).toBeGreaterThan(0);

  // and the stored definition really is the new node, bound to the agent
  const flow = await page.request.get(`/api/flows/${flowId}`).then((r) => r.json());
  const step = flow.definition.nodes.find((n: { type: string }) => n.type === 'tamtree.agent_step');
  expect(step).toBeTruthy();
  expect(step.params.agent_id).toMatch(/^[0-9a-f-]{36}$/);
});
