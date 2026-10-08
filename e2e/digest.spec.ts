/**
 * Digest DG4 (A14, and A15 without t-asset) — the digest pair end to end on
 * the real stack: a webhook flow drops items into a digest with *Add to
 * Digest*, and a *Digest Trigger* flow starts once per key with everything
 * collected. Each test builds and activates its own pair over the studio API,
 * fires real webhooks, and reads what the consumer run received.
 *
 * Covers each release rule — quiet period, "wait at most" under a steady
 * stream, "release after N items" — and the trigger panel's waiting keys with
 * *Release now* and *Release all now*.
 *
 * Fixture: `tamtree seed --dev`; needs `make dev` and `make worker` running the
 * digest code.
 */

import { expect, test, type APIRequestContext, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const API = process.env.TAMTREE_API_URL ?? 'http://localhost:8000';
const SHOT_DIR = process.env.SHOT_DIR;

test.describe.configure({ mode: 'serial' });
test.setTimeout(150_000);

type Release = {
  key: string;
  count: number;
  ids: string[];
  truncated: boolean;
};

async function login(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

/** Create → publish → activate a digest pair over the studio API. The
 *  consumer goes first: activating it registers the digest name the
 *  collector's Add to Digest step chooses. */
async function activatePair(
  page: Page,
  digest: string,
  rule: { quiet: number; maxWait: number; maxItems: number },
): Promise<{ hookPath: string; consumerId: string; collectorId: string }> {
  const hookPath = `e2e_${digest}`;
  const ids = await page.evaluate(
    async ({ digest, hookPath, rule }) => {
      const headers = {
        'Content-Type': 'application/json',
        'X-Tamtree-Client': 'studio',
      };
      async function activate(name: string, definition: unknown): Promise<string> {
        const created = await fetch('/api/flows', {
          method: 'POST',
          headers,
          body: JSON.stringify({ name, definition }),
        });
        if (!created.ok) throw new Error(`create ${name}: ${await created.text()}`);
        const { id } = await created.json();
        for (const step of ['publish', 'activate']) {
          const r = await fetch(`/api/flows/${id}/${step}`, {
            method: 'POST',
            headers,
          });
          if (!r.ok) throw new Error(`${step} ${name}: ${await r.text()}`);
        }
        return id as string;
      }
      const consumerId = await activate(`Digest e2e ${digest}`, {
        flow_type: 'pipeline',
        nodes: [
          {
            id: 'digest',
            type: 'tamtree.digest_trigger',
            position: [420, 260],
            params: {
              digest_name: digest,
              quiet_seconds: rule.quiet,
              max_wait_seconds: rule.maxWait,
              max_items: rule.maxItems,
              fire_mode: 'batch',
            },
          },
          {
            id: 'summary',
            type: 'tamtree.set',
            position: [760, 260],
            params: {
              keep_only_set: true,
              fields: {
                key: "{{ $json['key'] }}",
                count: "{{ $json['count'] }}",
                truncated: "{{ $json['truncated'] }}",
                items: "{{ $json['items'] }}",
              },
            },
          },
        ],
        connections: [{ from_node: 'digest', to_node: 'summary' }],
        nodes_in_order: ['digest', 'summary'],
      });
      const collectorId = await activate(`Digest e2e collect ${digest}`, {
        flow_type: 'pipeline',
        nodes: [
          {
            id: 'hook',
            type: 'tamtree.webhook_trigger',
            position: [420, 260],
            params: { path: hookPath, respond: 'immediately' },
          },
          {
            id: 'collect',
            type: 'tamtree.digest_add',
            position: [760, 260],
            params: {
              digest,
              key: "{{ $json['body']['share']['id'] }}",
              item: "{{ $json['body'] }}",
            },
          },
        ],
        connections: [{ from_node: 'hook', to_node: 'collect' }],
        nodes_in_order: ['hook', 'collect'],
      });
      return { consumerId, collectorId };
    },
    { digest, hookPath, rule },
  );
  return { hookPath, ...ids };
}

async function deactivate(page: Page, ...flowIds: string[]) {
  await page.evaluate(async (ids) => {
    const headers = {
      'Content-Type': 'application/json',
      'X-Tamtree-Client': 'studio',
    };
    for (const id of ids) await fetch(`/api/flows/${id}/deactivate`, { method: 'POST', headers });
  }, flowIds);
}

/** One comment on a share, as the webhook body t-asset would have sent. */
async function comment(request: APIRequestContext, hookPath: string, share: string, id: string) {
  const r = await request.post(`${API}/webhook/${hookPath}`, {
    data: { share: { id: share }, comment_id: id, text: `comment ${id}` },
  });
  expect(r.status(), await r.text()).toBe(202);
}

const pause = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/** The consumer's finished runs, each read back from its summary step. */
async function releases(page: Page, consumerId: string): Promise<Release[]> {
  return page.evaluate(async (flowId) => {
    const runs = (await fetch(`/api/runs?flow_id=${flowId}`).then((r) => r.json())).items as {
      id: string;
      status: string;
    }[];
    const out: Release[] = [];
    for (const run of runs.filter((r) => r.status === 'succeeded')) {
      const res = await fetch(`/api/runs/${run.id}/nodes/summary/output`);
      if (!res.ok) continue;
      const item = (await res.json()).ports.main[0];
      const json = item.json ?? item;
      out.push({
        key: json.key,
        count: Number(json.count),
        ids: (Array.isArray(json.items) ? json.items : []).map(
          (i: { comment_id: string }) => i.comment_id,
        ),
        truncated: json.truncated === true || json.truncated === 'True',
      });
    }
    return out;
  }, consumerId);
}

async function waitForReleases(page: Page, consumerId: string, n: number, timeout = 60_000) {
  await expect
    .poll(async () => (await releases(page, consumerId)).length, {
      timeout,
      intervals: [1000],
    })
    .toBeGreaterThanOrEqual(n);
  return releases(page, consumerId);
}

test('quiet period: a burst of comments on one share becomes one run', async ({
  page,
  request,
}) => {
  await login(page);
  const digest = `dgquiet${Date.now()}`;
  const pair = await activatePair(page, digest, {
    quiet: 5,
    maxWait: 120,
    maxItems: 100,
  });

  // three comments 2 s apart on share-1, one on share-2 — each well inside the
  // quiet period of the one before
  for (const id of ['c1', 'c2', 'c3']) {
    await comment(request, pair.hookPath, 'share-1', id);
    await pause(2000);
  }
  await comment(request, pair.hookPath, 'share-2', 'c4');

  const got = await waitForReleases(page, pair.consumerId, 2);
  // and nothing more trickles out afterwards
  await pause(8000);
  const settled = await releases(page, pair.consumerId);
  expect(settled).toHaveLength(2);
  const byKey = Object.fromEntries(settled.map((r) => [r.key, r]));
  expect(byKey['share-1']).toMatchObject({
    count: 3,
    ids: ['c1', 'c2', 'c3'],
    truncated: false,
  });
  expect(byKey['share-2']).toMatchObject({ count: 1, ids: ['c4'] });
  expect(got.length).toBe(2);

  await deactivate(page, pair.collectorId, pair.consumerId);
});

test('wait at most: a steady stream still goes out before it stops', async ({ page, request }) => {
  await login(page);
  const digest = `dgmaxwait${Date.now()}`;
  const pair = await activatePair(page, digest, {
    quiet: 5,
    maxWait: 8,
    maxItems: 100,
  });

  // a comment every 2 s for ~16 s: the quiet period never passes while it runs,
  // so only the 8 s cap can release the first batch mid-stream
  const sent: string[] = [];
  const started = Date.now();
  for (let i = 1; i <= 8; i++) {
    const id = `s${i}`;
    await comment(request, pair.hookPath, 'share-1', id);
    sent.push(id);
    await pause(2000);
  }
  const streamEnded = Date.now();

  const midStream = await releases(page, pair.consumerId);
  expect(midStream.length, 'the cap released while comments were still arriving').toBeGreaterThan(
    0,
  );
  expect(streamEnded - started).toBeGreaterThan(14_000);

  // after the stream stops, the rest go out on the quiet period; every comment
  // arrives exactly once, in order
  await expect
    .poll(async () => (await releases(page, pair.consumerId)).reduce((n, r) => n + r.count, 0), {
      timeout: 45_000,
      intervals: [1000],
    })
    .toBe(sent.length);
  const all = await releases(page, pair.consumerId);
  expect(all.length).toBeGreaterThanOrEqual(2);
  expect(all.flatMap((r) => r.ids).sort()).toEqual([...sent].sort());

  await deactivate(page, pair.collectorId, pair.consumerId);
});

test('release after N items: the third comment releases straight away', async ({
  page,
  request,
}) => {
  await login(page);
  const digest = `dgcount${Date.now()}`;
  // an hour of quiet: only the count rule can release inside the test
  const pair = await activatePair(page, digest, {
    quiet: 3600,
    maxWait: 3600,
    maxItems: 3,
  });

  for (const id of ['n1', 'n2', 'n3']) await comment(request, pair.hookPath, 'share-1', id);

  const got = await waitForReleases(page, pair.consumerId, 1, 30_000);
  expect(got).toHaveLength(1);
  expect(got[0]).toMatchObject({ key: 'share-1', count: 3 });
  expect([...got[0].ids].sort()).toEqual(['n1', 'n2', 'n3']);

  await deactivate(page, pair.collectorId, pair.consumerId);
});

test('the trigger panel lists waiting keys, and Release now sends them', async ({
  page,
  request,
}) => {
  await login(page);
  const digest = `dgpanel${Date.now()}`;
  const pair = await activatePair(page, digest, {
    quiet: 3600,
    maxWait: 3600,
    maxItems: 100,
  });

  await comment(request, pair.hookPath, 'share-a', 'p1');
  await comment(request, pair.hookPath, 'share-a', 'p2');
  await comment(request, pair.hookPath, 'share-b', 'p3');

  await page.goto(`/flows/${pair.consumerId}/edit`);
  // the tile carries its digest name and quiet period (tile tags)
  const trigger = page.locator('.react-flow__node', { hasText: 'quiet 1h' });
  await expect(trigger).toBeVisible();
  // selecting a tile no longer opens the inspector; its pencil does
  const openInspector = async () => {
    await trigger.click();
    await page.getByRole('button', { name: 'Edit digest' }).click();
  };
  await openInspector();
  await expect(page.getByText('Trigger activity')).toBeVisible();

  // the webhook runs add asynchronously; the panel polls, reload to hurry it
  await expect(async () => {
    await page.reload();
    await openInspector();
    await expect(page.getByText(`3 items waiting in ${digest}.`)).toBeVisible({
      timeout: 3000,
    });
  }).toPass({ timeout: 30_000 });

  const rowA = page.locator('li', { hasText: 'share-a' });
  await expect(rowA).toContainText('2 items');
  await expect(page.locator('li', { hasText: 'share-b' })).toContainText('1 item');
  if (SHOT_DIR) await page.screenshot({ path: `${SHOT_DIR}/digest-waiting.png` });

  // Release now on one key: that key's run starts, the other keeps waiting
  await rowA.getByRole('button', { name: 'Release now' }).click();
  await expect(page.getByText(`1 item waiting in ${digest}.`)).toBeVisible({
    timeout: 20_000,
  });
  await expect(rowA).toBeHidden();
  const first = await waitForReleases(page, pair.consumerId, 1, 30_000);
  expect(first).toHaveLength(1);
  expect(first[0]).toMatchObject({ key: 'share-a', count: 2 });

  // Release all now empties it
  await page.getByRole('button', { name: 'Release all now' }).click();
  await expect(page.getByText(`Nothing is waiting in ${digest}.`)).toBeVisible({
    timeout: 20_000,
  });
  const both = await waitForReleases(page, pair.consumerId, 2, 30_000);
  expect(both.map((r) => r.key).sort()).toEqual(['share-a', 'share-b']);
  // the releases count as the trigger's fires, without waiting for the 30 s poll
  await expect(page.getByText('This trigger is on but has not fired yet.')).toBeHidden({
    timeout: 10_000,
  });
  if (SHOT_DIR) await page.screenshot({ path: `${SHOT_DIR}/digest-released.png` });

  await deactivate(page, pair.collectorId, pair.consumerId);
});
