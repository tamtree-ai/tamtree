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
// The dev-only native tool `tamtree seed --dev` installs for P10.11/CW6's
// crew-HiL fixture (`_ensure_hil_demo_crew` in `packages/server/tamtree_server/
// seed.py`/`dev_tools.py`): a harmless side-effecting echo action, approved and
// ready to gate on. T5.5(b) reuses this seeded tool but builds its OWN agent +
// scripted model profile + crew flow around it (below), rather than the seeded
// "Refund Assistant (crew, HiL demo)" crew itself — this dev database carries
// duplicate `model_profiles`/`tools` rows named identically to that seed's
// (leftover from repeated `tamtree seed --dev` runs across a flow that got
// deleted and recreated over time), and the worker resolves a crew's model
// profile *by name* (`agentresolver.py`'s `_HEAD_SQL`), so the seeded fixture
// non-deterministically resolves a stale, orphaned profile in this
// environment. A uniquely-named profile/agent per test run sidesteps that
// entirely and is arguably the more realistic path anyway (a builder-created
// crew, not a hand-seeded one) — still exercises the exact same real §6.8
// approval gate any untrusted-channel run (including a real widget
// conversation) parks on organically. No stubbing for T5.5(b).
const HIL_TOOL_QUERY = 'Send refund (demo)';
const HIL_TOOL_ARGS_TEXT = 'Refund order #4021 ($120) to the customer';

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
async function provisionWidget(crewName: string = CREW): Promise<string> {
  const api: APIRequestContext = await request.newContext({
    baseURL: API_BASE,
    extraHTTPHeaders: { 'X-Tamtree-Client': 'studio' },
  });
  const login = await api.post('/api/auth/login', { data: { email: EMAIL, password: PASSWORD } });
  expect(login.ok(), `login failed (${login.status()})`).toBeTruthy();

  const flows = await (await api.get('/api/flows')).json();
  const crew = (flows.items as { id: string; name: string }[]).find((f) => f.name === crewName);
  expect(crew, `seeded crew "${crewName}" not found — run \`tamtree seed --dev\``).toBeTruthy();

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

/** One §17.4 SSE frame, formatted exactly as `EventSource` expects
 * (`event:`/`data:` lines, blank-line terminated) — matches the shape
 * `chat.ts#applyWidgetEvent` parses on the real stream. */
function sseFrame(event: string, data: Record<string, unknown>): string {
  return `event: ${event}\ndata: ${JSON.stringify({ event, ...data })}\n\n`;
}

/** Build a standalone crew around the seeded `Send refund (demo)` dev tool
 * (P10.11/CW6): a fresh, uniquely-named scripted `fake` model profile that
 * emits one call to that tool then a final answer (`ScriptedToolModel`,
 * `providers.py`), a fresh agent bound to both, a crew flow wrapping the
 * agent, published, and a widget on it. Everything but the tool itself is
 * created fresh per run (see the `HIL_TOOL_QUERY` comment above for why),
 * entirely over the public studio API — the same seam `approval-gate.spec.ts`
 * uses to publish its own flow. Returns the widget id. */
async function provisionHilWidget(): Promise<string> {
  const api: APIRequestContext = await request.newContext({
    baseURL: API_BASE,
    extraHTTPHeaders: { 'X-Tamtree-Client': 'studio' },
  });
  const login = await api.post('/api/auth/login', { data: { email: EMAIL, password: PASSWORD } });
  expect(login.ok(), `login failed (${login.status()})`).toBeTruthy();

  const tools = await (await api.get('/api/tools', { params: { q: HIL_TOOL_QUERY } })).json();
  const tool = (tools.items as { id: string; name: string }[])[0];
  expect(tool, `seeded dev tool "${HIL_TOOL_QUERY}" not found — run \`tamtree seed --dev\``).toBeTruthy();

  const suffix = Date.now();
  const profile = await api.post('/api/models', {
    data: {
      name: `HiL scripted e2e ${suffix}`,
      provider: 'fake',
      model: 'fakemodel',
      params: {
        scripted_tool: {
          tool_name: tool.id,
          tool_input: { message: HIL_TOOL_ARGS_TEXT },
          prelude: "I'll send that refund now.",
          final_text: 'Done — the refund has been sent.',
          reject_text: "Understood — I won't send the refund without your approval.",
        },
      },
    },
  });
  expect(profile.ok(), `model profile create failed (${profile.status()})`).toBeTruthy();
  const profileId = (await profile.json()).id as string;

  const agent = await api.post('/api/agents', {
    data: {
      name: `HiL lead e2e ${suffix}`,
      instructions: 'You are a support agent. Use your tool to take the requested action.',
      model_profile_id: profileId,
      tool_ids: [tool.id],
    },
  });
  expect(agent.ok(), `agent create failed (${agent.status()})`).toBeTruthy();
  const agentId = (await agent.json()).id as string;

  const definition = {
    api_version: 'tamtree.dev/v1',
    flow_type: 'crew',
    nodes: [
      {
        id: 'lead',
        type: 'tamtree.agent',
        position: [80.0, 160.0],
        params: { agent_id: agentId, members: [] },
        settings: { on_error: 'stop', timeout_s: null, max_retries: 3, retry_on_fail: false },
        credentials: {},
        type_version: 1,
      },
    ],
    connections: [],
    variables: [],
    settings: { error_flow_id: null },
    pinned_data: {},
    nodes_in_order: ['lead'],
  };
  const created = await api.post('/api/flows', {
    data: { name: `HiL crew e2e ${suffix}`, definition },
  });
  expect(created.ok(), `flow create failed (${created.status()})`).toBeTruthy();
  const flowId = (await created.json()).id as string;
  const published = await api.post(`/api/flows/${flowId}/publish`);
  expect(published.ok(), `publish failed (${published.status()})`).toBeTruthy();

  const widget = await api.post('/api/widgets', {
    data: {
      name: `E2E HiL widget ${suffix}`,
      flow_id: flowId,
      allowed_origins: [EMBED_ORIGIN],
      config: { mode: 'bubble', greeting: 'Hi from Acme' },
    },
  });
  expect(widget.ok(), `widget create failed (${widget.status()})`).toBeTruthy();
  const widgetOut = await widget.json();
  await api.dispose();
  return widgetOut.id as string;
}

let widgetId: string;
let hilWidgetId: string;

test.beforeAll(async () => {
  widgetId = await provisionWidget();
  hilWidgetId = await provisionHilWidget();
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

test('cross-origin embed: an input-kind interrupt with choices resolves to a chosen chip', async ({
  page,
}) => {
  await openEmbed(page, widgetId);

  // `request_human_input(question, choices=[...])` (§6.8 `input` kind) has no
  // dev-stack seed path today: the seeded `ScriptedToolModel` (P10.11/CW6,
  // `providers.py`) always wraps its scripted call's args as
  // `{"input": {...}}` — the shape a *native managed* tool takes through
  // `runtime_tool`, not the plain `question`/`choices` kwargs
  // `request_human_input` itself declares (`harness.py`) — so it cannot
  // organically drive this tool without a code change outside this spec's
  // `e2e/`-only scope. The session/conversation/message calls below are still
  // real, genuinely cross-origin requests (SEC-E4 + `/v1` CORS, this spec's
  // whole point); only the `GET .../stream` SSE response is stubbed, so this
  // exercises the widget's real reducer + rendering reacting to a real
  // wire-shaped `awaiting_human` frame, not the crew's own decision to ask.
  const prompt = 'What flavor would you like?';
  const choices = ['Chocolate', 'Vanilla'];
  let interruptSent = false;
  await page.route(`${API_BASE}/v1/widgets/${widgetId}/stream**`, (route) => {
    if (interruptSent) {
      // A reconnect (or the second stream the chosen-answer turn opens) gets
      // an empty, event-less response — nothing left to say, and critically
      // nothing that would clear the `.tt-chosen` state below by reissuing a
      // fresh (unchosen) interrupt.
      return route.fulfill({
        contentType: 'text/event-stream',
        headers: { 'access-control-allow-origin': EMBED_ORIGIN },
        body: '',
      });
    }
    interruptSent = true;
    return route.fulfill({
      contentType: 'text/event-stream',
      headers: { 'access-control-allow-origin': EMBED_ORIGIN },
      body: sseFrame('awaiting_human', { kind: 'input', prompt, seq: 5, payload: { choices } }),
    });
  });

  await sendMessage(page, 'Order a pizza');

  // The prompt joins the transcript as an ordinary assistant bubble…
  await expect(page.locator('.tt-msg-assistant').last()).toContainText(prompt, { timeout: 20_000 });
  // …and the offered choices render as tappable buttons.
  const choiceButtons = page.locator('button.tt-choice');
  await expect(choiceButtons).toHaveCount(2);
  await expect(choiceButtons.nth(0)).toHaveText('Chocolate');
  await expect(choiceButtons.nth(1)).toHaveText('Vanilla');

  await choiceButtons.nth(0).click();

  // Tapping resolves the turn — the choice goes out as a real message on the
  // run, same as free text — and immediately collapses the button row to the
  // chosen chip.
  await expect(page.locator('.tt-choice')).toHaveCount(0);
  await expect(page.locator('.tt-chosen')).toHaveText('You chose: Chocolate');
});

test('cross-origin embed: an approval-kind interrupt never offers self-approval, and Cancel actually cancels the run (SEC-F3)', async ({
  page,
}) => {
  await openEmbed(page, hilWidgetId);

  // Any widget message is untrusted-channel by construction
  // (`route_conversation_message` in `v1.py`: `untrusted_channel =
  // row.end_user_id is not None or row.preview_untrusted`, and a widget
  // visitor always carries an `end_user_id`, P6.4) — so the seeded HiL
  // fixture's scripted tool call parks on the real §6.8 approval gate
  // organically. No stub: this is a genuine parked run, browser-verified.
  const messageResponse = page.waitForResponse(
    (res) =>
      res.url().includes(`/v1/widgets/${hilWidgetId}/message`) && res.request().method() === 'POST',
  );
  await sendMessage(page, 'Please refund my order');
  const { run_id: runId } = (await (await messageResponse).json()) as { run_id: string };

  const notice = page.locator('.tt-notice');
  await expect(notice).toBeVisible({ timeout: 30_000 });
  await expect(notice).toContainText('Checking with our team before going ahead');
  const cancelButton = page.locator('.tt-cancel');
  await expect(cancelButton).toContainText('Cancel this request');

  // The regression guard itself (SEC-F3): the widget must never offer the
  // visitor — the untrusted party whose own message triggered the parked
  // tool call — any approve/reject/deny/allow/edit affordance, at any
  // transparency tier. Sweep every rendered control's visible text AND
  // aria-label (not just the specific elements today's markup happens to
  // use), so a later "nice-looking approval card" fails this loudly.
  const panel = page.locator('.tt-panel');
  const forbidden = /\b(approve|reject|deny|allow|edit)\b/i;
  const controls = panel.locator('button, [role="button"], [aria-label]');
  const controlCount = await controls.count();
  for (let i = 0; i < controlCount; i += 1) {
    const control = controls.nth(i);
    const text = (await control.textContent())?.trim() ?? '';
    const ariaLabel = (await control.getAttribute('aria-label')) ?? '';
    expect(text, `rendered control text "${text}" looks like a self-approval affordance`).not.toMatch(
      forbidden,
    );
    expect(
      ariaLabel,
      `rendered control aria-label "${ariaLabel}" looks like a self-approval affordance`,
    ).not.toMatch(forbidden);
  }
  // Nor does the tool call's own operator-only detail (its name or
  // arguments) leak anywhere into the visitor's rendered transcript — the
  // `prompt` field is deliberately dropped for `approval` (`chat.ts`), and
  // this is the guard that a later change does not quietly restore it.
  const panelText = await panel.innerText();
  expect(panelText).not.toContain(HIL_TOOL_QUERY);
  expect(panelText).not.toContain(HIL_TOOL_ARGS_TEXT);

  await cancelButton.click();
  // The notice clears once the run actually stops — there is no
  // approve/reject/edit path the visitor could have taken to get here, only
  // their own withdrawal.
  await expect(notice).toHaveCount(0, { timeout: 30_000 });
  await expect(page.locator('.tt-error')).toHaveCount(0);

  // Confirm at the source of truth, not just the UI: the run itself reached
  // `cancelled` through the same shared `cancel_run` (`v1.py`) every
  // operator-side cancel uses.
  const studio: APIRequestContext = await request.newContext({
    baseURL: API_BASE,
    extraHTTPHeaders: { 'X-Tamtree-Client': 'studio' },
  });
  const login = await studio.post('/api/auth/login', { data: { email: EMAIL, password: PASSWORD } });
  expect(login.ok(), `login failed (${login.status()})`).toBeTruthy();
  await expect
    .poll(async () => (await (await studio.get(`/api/runs/${runId}`)).json()).status, {
      timeout: 20_000,
    })
    .toBe('cancelled');
  await studio.dispose();
});
