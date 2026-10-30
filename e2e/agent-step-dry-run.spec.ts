/**
 * Agent step — "Skip the model call" (`dry_run`) end-to-end.
 *
 * The same summarizer pipeline `agent-step.spec.ts` builds (Manual Trigger →
 * Set Fields → Agent step, blank `prompt`), run with the preview toggle on.
 * The claim under test is a negative one, which is exactly what unit tests
 * cannot make convincingly: the real worker ran the real step and *no model was
 * called* — no tokens on the §17.4 stream, no tokens on the ledgered
 * `StepRecord` — while the step still emitted the input it was handed, so the
 * author can see their data and the rest of the graph keeps running.
 */

import { expect, test, type Page } from '@playwright/test';

import { saveFlow } from './editor-save';
import { runDraft } from './run-draft';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';

const AGENT_NAME = `Dry run summarizer ${Date.now()}`;
const FAKE_PROFILE = 'FakeModel (dev)';
const SHOT_DIR = process.env.SHOT_DIR;

const ARTICLE = 'The upstream data the author is still plumbing into this step.';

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

test('the dry-run toggle emits the input and calls no model', async ({ page }) => {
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

  await page.locator('.react-flow__node', { hasText: 'Set Fields' }).click();
  const fields = page.locator('textarea').first();
  await fields.fill(JSON.stringify({ text: ARTICLE }));
  await fields.blur();

  // -- configure: the agent, then the toggle ---------------------------------
  await agentNode.click();
  await page.getByRole('combobox', { name: 'Agent' }).click();
  await page.getByRole('option', { name: AGENT_NAME, exact: true }).click();
  await expect(page.getByRole('link', { name: /Edit this agent/ })).toBeVisible();

  const toggle = page.getByRole('switch', { name: 'Skip the model call' });
  await expect(toggle).toHaveAttribute('data-state', 'unchecked'); // off unless asked
  if (SHOT_DIR) await page.screenshot({ path: `${SHOT_DIR}/agent-step-dry-run-panel.png` });
  await toggle.click();
  await expect(toggle).toHaveAttribute('data-state', 'checked');

  // -- run --------------------------------------------------------------------
  await saveFlow(page);
  await runDraft(page);
  await expect(page.getByRole('status').filter({ hasText: 'Run finished' }).first()).toBeVisible({ timeout: 60_000 });

  // the toggle is what got saved
  const flow = await page.request.get(`/api/flows/${flowId}`).then((r) => r.json());
  const step = flow.definition.nodes.find((n: { type: string }) => n.type === 'tamtree.agent_step');
  expect(step.params.dry_run).toBe(true);

  // 1. nothing streamed — a dry run has no model turn to stream from
  const tokens = await page.evaluate(() => (window as unknown as { __tokens: string[] }).__tokens);
  expect(tokens.join('')).toEqual('');

  // 2. the step's output is the input it was handed, flagged as a preview
  await page.getByRole('button', { name: 'Run details' }).click();
  await page.getByRole('menuitem', { name: 'Open run page' }).click();
  await page.waitForURL('**/runs/*');
  await expect(page.getByText('3 · Agent step', { exact: true })).toBeVisible();
  await expect(page.getByText('"dry_run"').first()).toBeVisible();
  await expect(page.getByText(ARTICLE, { exact: false }).first()).toBeVisible();
  if (SHOT_DIR) {
    await page.screenshot({ path: `${SHOT_DIR}/agent-step-dry-run-detail.png`, fullPage: true });
  }

  // 3. the ledger is the real proof: the step ran and cost nothing
  const runId = page.url().match(/runs\/([^/?#]+)/)![1];
  const steps = await page.request.get(`/api/runs/${runId}/steps`).then((r) => r.json());
  const record = steps.items.find(
    (s: { node_type: string }) => s.node_type === 'tamtree.agent_step',
  );
  expect(record.status).toBe('succeeded');
  expect(record.tokens_in ?? 0).toBe(0);
  expect(record.tokens_out ?? 0).toBe(0);
});
