/**
 * The run page's `aria-live` region, watched against a run that is
 * actually moving.
 *
 * The unit tests drive it by re-rendering with a different sentence, which
 * proves the component and proves nothing about the page: the region only earns
 * its place if the stream, the refetch and the derived sentence all line up on
 * a real run. So this parks a run on the shipped approval gate, answers it in
 * the browser, and waits for the region to report what the run did next.
 *
 * **Answering the gate rather than watching one park**, and the difference is
 * the whole rule: the region says nothing about the state the reader arrived
 * in. A gate parks a second or two after `test-run` returns and a login plus a
 * navigation takes longer, so the reader always arrives *at* the parked run —
 * which is a state to be silent about, not to announce. Approving it is a
 * transition the reader is present for, which is exactly what the region is
 * for. Both halves are asserted here.
 *
 * It also checks the same rule from the other side: arriving at a run that
 * settled days ago must announce **nothing**. That one is not hypothetical —
 * it is what this spec caught on its first run, because the page renders on the
 * run row alone and the steps landing afterwards read as a change (`ready`,
 * `RunAnnouncer.tsx`).
 *
 * Publishes the shipped `examples/flows/approval-gate.flow.json`, like
 * `approval-gate.spec.ts`, and needs the same running stack — API, Vite and
 * `tamtree worker` on the pipeline task queue.
 */

import { readFileSync } from 'node:fs';
import { expect, type Page, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';

const DEFINITION = JSON.parse(
  readFileSync(new URL('../examples/flows/approval-gate.flow.json', import.meta.url), 'utf8'),
);

const STUDIO = { 'X-Tamtree-Client': 'studio' };

async function login(page: Page): Promise<void> {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

test('announces what the run does next, and nothing about how the reader found it', async ({ page }) => {
  await login(page);

  const created = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `announcer e2e ${Date.now()}`, definition: DEFINITION },
  });
  expect(created.status(), await created.text()).toBe(201);
  const flowId = (await created.json()).id;

  const started = await page.request.post(`/api/flows/${flowId}/test-run`, {
    headers: STUDIO,
    data: {},
  });
  expect(started.status(), await started.text()).toBe(202);
  const runId = (await started.json()).id;

  await page.goto(`/runs/${runId}`);
  const announcer = page.getByTestId('run-announcer');
  await expect(announcer).toHaveAttribute('aria-live', 'polite');

  // The reader arrives at the parked run — the banner is the page saying so,
  // and the region must not say it again.
  await expect(
    page.getByRole('heading', { name: /^Refund 240 to ada@example\.com\?$/ }),
  ).toBeVisible({ timeout: 60_000 });
  await expect(announcer).toHaveText('');

  await page.getByPlaceholder(/Add a note/).fill('cleared by the announcer spec');
  await page.getByRole('button', { name: 'Yes, approve', exact: true }).click();

  // …and now something happens while they are here, which is the whole point.
  await expect(announcer).toHaveText(/^Done\. \d+ steps? finished\.$/, { timeout: 60_000 });
});

test('a run that had already settled is announced not at all', async ({ page }) => {
  await login(page);

  const listed = await page.request.get('/api/runs?limit=50');
  expect(listed.ok(), await listed.text()).toBeTruthy();
  const settled = ((await listed.json()).items as Array<{ id: string; status: string }>).find(
    (run) => run.status === 'succeeded' || run.status === 'failed',
  );
  expect(settled, 'the dev DB holds no finished run — run a flow first').toBeTruthy();

  await page.goto(`/runs/${settled!.id}`);
  await expect(page.getByRole('tree', { name: 'Execution tree' })).toBeVisible();
  // Give the page every chance to say something it should not.
  await page.waitForTimeout(2500);
  await expect(page.getByTestId('run-announcer')).toHaveText('');
});
