/**
 * cloud-functions F2 — a suspended step, seen from the editor.
 *
 * - **A Cloud Function step waiting for a callback.** The function (a local
 *   HTTP server standing in for one) answers 202; the tile then reads
 *   "Waiting for callback · N min left" instead of the elapsed ticker. POSTing
 *   the envelope's `callback.url` finishes the step with the callback's items.
 * - **A Wait "until a webhook is called".** An upstream Set Fields step writes
 *   `{{ $execution.resume_url }}`; the Wait tile shows the same chip; calling
 *   that URL finishes the run with the callback body as the Wait's item.
 *
 * Needs the dev stack with the webhook routes proxied (`/webhook/` in
 * vite.config.ts) and a worker restarted onto F2. The `https` provider sends
 * only over HTTPS, so the stand-in function serves `FN_CERT`/`FN_KEY` (a
 * self-signed cert for 127.0.0.1), and the worker must trust it:
 * `SSL_CERT_FILE=<certifi bundle + FN_CERT> uv run tamtree worker`. Screenshots go to
 * `SHOT_DIR` (default `test-results/cloud-functions-f2`).
 */

import { readFileSync } from 'node:fs';
import https from 'node:https';
import type { AddressInfo } from 'node:net';

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const CSRF = { 'X-Tamtree-Client': 'studio' };
const SHOTS = process.env.SHOT_DIR ?? 'test-results/cloud-functions-f2';
const SETTINGS = { retry_on_fail: false, max_retries: 3, on_error: 'stop', timeout_s: null };

function step(id: string, type: string, params: Record<string, unknown>, x: number, credentials = {}) {
  return { id, type, type_version: 1, params, position: [x, 160], settings: SETTINGS, credentials };
}

async function signIn(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

async function createFlow(page: Page, name: string, nodes: unknown[], order: string[]) {
  const connections = order.slice(1).map((to, i) => ({
    from_node: order[i],
    from_port: 'main',
    to_node: to,
    to_port: 'main',
  }));
  const definition = {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes,
    connections,
    nodes_in_order: order,
    pinned_data: { trigger: [{ json: { n: 1 }, binary: null }] },
  };
  const created = await page.request.post('/api/flows', {
    headers: CSRF,
    data: { name: `${name} ${Date.now()}`, definition },
  });
  expect(created.status(), await created.text()).toBe(201);
  return (await created.json()).id as string;
}

/** Open a step's panel and start "Run from here"; returns the test-run's id. */
async function runFrom(page: Page, flowId: string, nodeId: string, button: RegExp): Promise<string> {
  await page.goto(`/flows/${flowId}/edit`);
  const tile = page.locator(`.react-flow__node[data-id="${nodeId}"]`);
  await expect(tile).toBeVisible();
  await tile.click();
  await page.getByRole('button', { name: 'Configure step' }).click();
  const started = page.waitForResponse(
    (r) => r.request().method() === 'POST' && r.url().includes('/test-run'),
  );
  await page.getByRole('button', { name: button }).click();
  // The Cloud Function asks once per connection before calling a real function.
  const confirm = page.getByRole('dialog', { name: 'Call your real function?' });
  if (await confirm.isVisible({ timeout: 1500 }).catch(() => false)) {
    await confirm.getByRole('button', { name: 'Call your function' }).click();
  }
  const response = await started;
  expect(response.status(), await response.text()).toBeLessThan(300);
  return (await response.json()).id as string;
}

async function runStatus(page: Page, runId: string): Promise<string> {
  return (await (await page.request.get(`/api/runs/${runId}`)).json()).status as string;
}

test('a Cloud Function step waits for its callback and finishes on it', async ({ page }) => {
  test.skip(!process.env.FN_CERT || !process.env.FN_KEY, 'set FN_CERT and FN_KEY (see the header)');
  const envelopes: Record<string, unknown>[] = [];
  const tls = { cert: readFileSync(process.env.FN_CERT!), key: readFileSync(process.env.FN_KEY!) };
  const fn = https.createServer(tls, (req, res) => {
    let body = '';
    req.on('data', (chunk) => (body += chunk));
    req.on('end', () => {
      envelopes.push(JSON.parse(body || '{}'));
      res.writeHead(202).end();
    });
  });
  await new Promise<void>((resolve) => fn.listen(0, '127.0.0.1', resolve));
  const port = (fn.address() as AddressInfo).port;
  try {
    await page.setViewportSize({ width: 1440, height: 900 });
    await signIn(page);
    const conn = await page.request.post('/api/credentials', {
      headers: CSRF,
      data: {
        name: `F2 fn ${Date.now()}`,
        type: 'https_function',
        data: { url: `https://127.0.0.1:${port}/run` },
      },
    });
    expect(conn.status(), await conn.text()).toBe(201);
    const flowId = await createFlow(
      page,
      'cloud-functions F2 callback',
      [
        step('trigger', 'tamtree.manual_trigger', {}, 40),
        step(
          'call',
          'tamtree.cloud_function',
          { provider: 'https', mode: 'envelope', wait_for: 'callback', max_wait_s: 3600 },
          280,
          { https_function: (await conn.json()).id },
        ),
      ],
      ['trigger', 'call'],
    );

    const runId = await runFrom(page, flowId, 'call', /Call your function|Run from here/);
    await expect.poll(() => envelopes.length, { timeout: 30_000 }).toBe(1);
    const callbackUrl = (envelopes[0].callback as { url: string }).url;
    expect(callbackUrl).toMatch(/\/webhook\/resume\/rt_/);

    const tile = page.locator('.react-flow__node[data-id="call"]');
    await expect(tile).toContainText(/Waiting for callback · \d+ min left/, { timeout: 15_000 });
    expect(await runStatus(page, runId)).toBe('running');
    await page.screenshot({ path: `${SHOTS}/1-callback-waiting.png` });

    const resumed = await page.request.post(callbackUrl, {
      data: { items: [{ json: { resized: 3 } }], logs: ['done'] },
    });
    expect(resumed.status(), await resumed.text()).toBe(202);
    await expect.poll(() => runStatus(page, runId), { timeout: 30_000 }).toBe('succeeded');
    await expect(tile).not.toContainText('Waiting for callback', { timeout: 15_000 });
    const output = await (await page.request.get(`/api/runs/${runId}/nodes/call/output`)).json();
    expect(JSON.stringify(output)).toContain('"resized":3');
    await page.screenshot({ path: `${SHOTS}/2-callback-finished.png` });

    // The URL is spent: a second, different delivery is refused.
    expect((await page.request.post(callbackUrl, { data: {} })).status()).toBe(410);
  } finally {
    fn.close();
  }
});

test('a Wait until a webhook is called finishes when its resume URL is called', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await signIn(page);
  const flowId = await createFlow(
    page,
    'cloud-functions F2 wait',
    [
      step('trigger', 'tamtree.manual_trigger', {}, 40),
      step('link', 'tamtree.set', { fields: { approve_url: '{{ $execution.resume_url }}' } }, 280),
      step('approval', 'tamtree.wait', { mode: 'webhook', max_wait_s: 3600, on_timeout: 'fail' }, 520),
    ],
    ['trigger', 'link', 'approval'],
  );

  const runId = await runFrom(page, flowId, 'link', /Run from here/);
  const wait = page.locator('.react-flow__node[data-id="approval"]');
  await expect(wait).toContainText(/Waiting for callback · \d+ min left/, { timeout: 30_000 });
  expect(await runStatus(page, runId)).toBe('running');
  await page.screenshot({ path: `${SHOTS}/3-wait-waiting.png` });

  const linkOut = await (await page.request.get(`/api/runs/${runId}/nodes/link/output`)).json();
  const url = /https?:\/\/[^"]+\/webhook\/resume\/rt_[A-Za-z0-9_-]+/.exec(JSON.stringify(linkOut))?.[0];
  expect(url, JSON.stringify(linkOut)).toBeTruthy();

  const resumed = await page.request.post(url!, { data: { approved: true, by: 'e2e' } });
  expect(resumed.status(), await resumed.text()).toBe(202);
  await expect.poll(() => runStatus(page, runId), { timeout: 30_000 }).toBe('succeeded');
  await expect(wait).not.toContainText('Waiting for callback', { timeout: 15_000 });
  const waitOut = await (await page.request.get(`/api/runs/${runId}/nodes/approval/output`)).json();
  expect(JSON.stringify(waitOut)).toContain('"approved":true');
  await page.screenshot({ path: `${SHOTS}/4-wait-finished.png` });
});
