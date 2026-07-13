/**
 * P8.8 / WS6 — the embeddable chat widget, verified cross-origin in a real
 * browser.
 *
 * A bare host page on a *different* origin (`http://embed.tamtree.test`, served
 * here by Playwright request routing) loads the built `@tamtree/widget` IIFE and
 * points it at the live API (`data-api-base`). Every widget call
 * (`config`/`session`/`conversation`/`message`/`stream`/`upload`) is therefore a
 * genuine cross-origin request against the SEC-E4 origin allowlist + the `/v1`
 * widget CORS reflection — the piece the vitest suite (same-origin, mock
 * `EventSource`) cannot exercise.
 *
 * Covers: open → converse → stream a crew reply (on the seeded FakeModel crew) →
 * attach a file (P8.7) and send it → reload and confirm the visitor identity
 * persists (localStorage), so a returning visitor keeps one thread.
 *
 * Drives a running dev stack: `make infra`, a fresh API (`uv run tamtree api`)
 * carrying the widget routes + migrations `tamtree db upgrade`, and a worker on
 * `tq-crew`. Provisioning (publish the crew, create the widget) runs over the
 * studio `/api` with a session cookie; the crew answers on the `fake` provider,
 * so no model keys are needed.
 */

import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import { expect, request, test, type APIRequestContext, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const API_BASE = process.env.TAMTREE_API_URL ?? 'http://localhost:8000';
// A distinct origin from the API (host + port differ → genuinely cross-origin,
// exercising SEC-E4 + `/v1` CORS) but still loopback, so Chrome's Private
// Network Access policy doesn't block the page→localhost API calls (a
// non-loopback page reaching `localhost` is refused as a private-network jump).
const EMBED_ORIGIN = 'http://127.0.0.1:9123';
const CREW = 'Support Assistant (crew)';

// Chrome's Local/Private Network Access blocks a page reaching `localhost` over
// plain http (the dev-stack shape). This is a localhost-http artifact, not a
// widget defect — a real embed is a customer site → the API, both public over
// https, where LNA does not apply. Disable the check for this cross-origin spec.
test.use({
  launchOptions: {
    args: [
      '--disable-features=LocalNetworkAccessChecks,PrivateNetworkAccessSendPreflights,PrivateNetworkAccessRespectPreflightResults,BlockInsecurePrivateNetworkRequests',
    ],
  },
});

const HERE = dirname(fileURLToPath(import.meta.url));
const WIDGET_IIFE = readFileSync(
  resolve(HERE, '../packages/widget/dist/tamtree-widget.iife.js'),
  'utf8',
);

/** The bare customer host page: nothing but the one embed <script>, exactly the
 * copy-paste snippet a customer pastes (bundle from the API, id + api-base as
 * data-attributes). Served from EMBED_ORIGIN so the widget runs cross-origin. */
function hostPage(widgetId: string): string {
  return `<!doctype html><html><head><meta charset="utf-8"><title>Acme Shop</title></head>
<body><h1>Acme Shop — a bare host page</h1>
<script src="/tamtree-widget.iife.js" data-widget-id="${widgetId}" data-api-base="${API_BASE}"></script>
</body></html>`;
}

/** Provision (or reuse) a published crew widget over the studio API, returning
 * its id. Uses its own cookie jar — independent of the embed page context. */
async function provisionWidget(): Promise<string> {
  const api: APIRequestContext = await request.newContext({
    baseURL: API_BASE,
    extraHTTPHeaders: { 'X-Tamtree-Client': 'studio' },
  });
  const login = await api.post('/api/auth/login', { data: { email: EMAIL, password: PASSWORD } });
  expect(login.ok(), `login failed (${login.status()})`).toBeTruthy();

  const flows = await (await api.get('/api/flows')).json();
  const crew = (flows.items as { id: string; name: string }[]).find((f) => f.name === CREW);
  expect(crew, `seeded crew "${CREW}" not found — run \`tamtree seed --dev\``).toBeTruthy();

  // Chats route to the published version (§6.9); publishing an unchanged crew is
  // harmless (no eval gate attached → publishes straight through).
  await api.post(`/api/flows/${crew!.id}/publish`);

  const created = await api.post('/api/widgets', {
    data: {
      name: `E2E embed widget ${Date.now()}`,
      flow_id: crew!.id,
      allowed_origins: [EMBED_ORIGIN],
      config: { mode: 'bubble', greeting: 'Hi from Acme' },
    },
  });
  expect(created.ok(), `widget create failed (${created.status()})`).toBeTruthy();
  const widget = await created.json();
  await api.dispose();
  return widget.id as string;
}

async function openEmbed(page: Page, widgetId: string): Promise<void> {
  await page.route(`${EMBED_ORIGIN}/`, (route) =>
    route.fulfill({ contentType: 'text/html', body: hostPage(widgetId) }),
  );
  await page.route('**/tamtree-widget.iife.js', (route) =>
    route.fulfill({ contentType: 'application/javascript', body: WIDGET_IIFE }),
  );
  await page.goto(`${EMBED_ORIGIN}/`);
  // The launcher only renders after the cross-origin config fetch resolves.
  await expect(page.locator('.tt-launcher')).toBeVisible({ timeout: 20_000 });
  await page.locator('.tt-launcher').click();
  await expect(page.locator('.tt-panel')).toBeVisible();
  await expect(page.locator('.tt-greeting')).toHaveText('Hi from Acme');
}

async function sendMessage(page: Page, text: string): Promise<void> {
  const input = page.locator('.tt-input');
  await input.fill(text);
  const send = page.locator('.tt-send');
  await expect(send).toBeEnabled();
  await send.click();
}

let widgetId: string;

test.beforeAll(async () => {
  widgetId = await provisionWidget();
});

test('cross-origin embed: open, converse, and stream a crew reply', async ({ page }) => {
  await openEmbed(page, widgetId);

  await sendMessage(page, 'Where is my order?');

  // The optimistic user turn shows immediately…
  await expect(page.locator('.tt-msg-user')).toContainText('Where is my order?');
  // …and the crew's streamed reply (seeded FakeModel) lands cross-origin.
  await expect(page.locator('.tt-msg-assistant')).toContainText('FakeModel reply', {
    timeout: 30_000,
  });
});

test('cross-origin embed: attach a file (P8.7) and send it with a message', async ({ page }) => {
  await openEmbed(page, widgetId);

  await page.locator('.tt-file-input').setInputFiles({
    name: 'order.txt',
    mimeType: 'text/plain',
    buffer: Buffer.from('order 12345, two items'),
  });
  // The upload resolves cross-origin and shows a removable chip in the composer.
  await expect(page.locator('.tt-attachments .tt-file-chip')).toContainText('order.txt', {
    timeout: 20_000,
  });

  await sendMessage(page, 'here is my order');

  // The sent turn shows the file chip, and the crew replies.
  await expect(page.locator('.tt-msg-user .tt-file-chip')).toContainText('order.txt');
  await expect(page.locator('.tt-msg-assistant').last()).toContainText('FakeModel reply', {
    timeout: 30_000,
  });
});

test('cross-origin embed: the visitor identity persists across a reload', async ({ page }) => {
  await openEmbed(page, widgetId);
  await sendMessage(page, 'first visit');
  await expect(page.locator('.tt-msg-assistant')).toContainText('FakeModel reply', {
    timeout: 30_000,
  });

  const key = `tamtree-widget:${widgetId}:visitor`;
  const before = await page.evaluate((k) => window.localStorage.getItem(k), key);
  expect(before, 'a visitor id should be persisted after the first session').toBeTruthy();

  await page.reload();
  await expect(page.locator('.tt-launcher')).toBeVisible({ timeout: 20_000 });
  const after = await page.evaluate((k) => window.localStorage.getItem(k), key);
  // Same visitor id → the next session reuses the same end_user identity and
  // thread (cross-session memory), not a fresh anonymous visitor.
  expect(after).toBe(before);
});
