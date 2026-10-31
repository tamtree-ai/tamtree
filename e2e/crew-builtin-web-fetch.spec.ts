/**
 * CE5/CE7 — a built-in tool switched on in the editor, then used by a crew.
 *
 * The seeded "Release Notes Reader (crew, web fetch demo)" lead runs a
 * scripted `fake` profile (`ScriptedToolModel`) that calls `web_fetch` on
 * `http://127.0.0.1:4599/release-notes.html`, then answers. The lead is seeded
 * with no built-ins, so the spec switches "Read web pages" on on the agent
 * page first, and serves that page itself (dev egress allows private
 * addresses; the port matches `WEB_FETCH_FIXTURE_URL` in `seed.py`).
 *
 * Asserts the switch persists across a reload, the crew's chat answers, and
 * the run page shows the `web_fetch` call with the page's title in its result.
 *
 * Drives a running dev stack (`make infra`, API + Vite, `tamtree worker`)
 * seeded with `tamtree seed --dev`; the worker must poll `tq-crew` and be
 * restarted after CE5 (it has no hot reload, and the runtimes are new).
 */

import http from 'node:http';

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const CREW = 'Release Notes Reader (crew, web fetch demo)';
const LEAD = `${CREW} lead`;
const FIXTURE_PORT = 4599;
const PAGE_TITLE = 'Acme 4.2 release notes';
const PAGE_HTML = `<!doctype html><html><head><title>${PAGE_TITLE}</title></head>
<body><h1>Acme 4.2</h1><p>Version 4.2 adds dark mode.</p></body></html>`;

let fixture: http.Server;
let hits = 0;

test.beforeAll(async () => {
  fixture = http.createServer((req, res) => {
    hits += 1;
    if (req.url !== '/release-notes.html') {
      res.writeHead(404).end();
      return;
    }
    res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }).end(PAGE_HTML);
  });
  await new Promise<void>((resolve) => fixture.listen(FIXTURE_PORT, '127.0.0.1', resolve));
});

test.afterAll(async () => {
  await new Promise<void>((resolve) => fixture.close(() => resolve()));
});

async function login(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

const saveBar = (page: Page) => page.getByRole('region', { name: 'Unsaved changes' });
const webFetchSwitch = (page: Page) =>
  page.getByRole('switch', { name: 'Read web pages: let this agent use web_fetch' });

async function save(page: Page) {
  await expect(saveBar(page)).toBeVisible();
  // Exact: a used-by agent's bar also carries a "…edits apply everywhere
  // after you save" button.
  await page.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(saveBar(page)).toBeHidden();
}

/** Switch `web_fetch` on for the lead, through the editor. A rerun finds it
 *  already on, so it goes off and back on, and the save path runs each time. */
async function switchOnWebFetch(page: Page) {
  const agents = (await (await page.request.get('/api/agents')).json()) as {
    items: { id: string; name: string }[];
  };
  const lead = agents.items.find((agent) => agent.name === LEAD);
  expect(lead, `seeded agent "${LEAD}" — run tamtree seed --dev`).toBeTruthy();
  await page.goto(`/agents/${lead!.id}`);

  await expect(page.getByText('Built-in tools', { exact: true })).toBeVisible();
  const toggle = webFetchSwitch(page);
  if ((await toggle.getAttribute('aria-checked')) === 'true') {
    await toggle.click();
    await save(page);
  }
  await expect(toggle).toHaveAttribute('aria-checked', 'false');
  await toggle.click();
  await expect(toggle).toHaveAttribute('aria-checked', 'true');
  await save(page);

  await page.reload();
  await expect(webFetchSwitch(page)).toHaveAttribute('aria-checked', 'true');
}

async function openCrew(page: Page) {
  await page.goto('/flows');
  const card = page.getByRole('link', { name: CREW, exact: true });
  await expect(card).toBeVisible();
  await card.click();
  await page.waitForURL('**/flows/*/edit');

  const publishButton = page.getByRole('button', { name: 'Publish', exact: true });
  if (await publishButton.isEnabled()) {
    await publishButton.click();
    await page.getByRole('button', { name: 'Publish now' }).click();
    await expect(page.getByRole('button', { name: 'Publishing…' })).toHaveCount(0);
  }

  await page.getByRole('button', { name: 'Test chat' }).click();
  const panel = page.getByRole('complementary').filter({ hasText: 'Test your crew' });
  await expect(panel).toBeVisible();
  return panel;
}

test('built-in web_fetch: switched on in the editor, then read by the crew', async ({ page }) => {
  await login(page);
  await switchOnWebFetch(page);

  const panel = await openCrew(page);
  hits = 0;
  await panel.getByRole('button', { name: 'Send a test message' }).click();
  await expect(panel.getByText(/version 4\.2 adds dark mode/i)).toBeVisible({ timeout: 30_000 });
  expect(hits, 'the worker fetched the fixture page').toBeGreaterThanOrEqual(1);

  await page.goto('/runs');
  await page.locator('tr', { hasText: CREW }).first().click();
  await page.waitForURL('**/runs/*');

  const trace = page.getByTestId('agent-trace');
  // The act row; the scripted profile also reports the tool's name as its
  // model on each "Model call" row.
  await expect(trace.locator('p', { hasText: /^Used\s*web_fetch$/ })).toBeVisible({
    timeout: 15_000,
  });
  await expect(trace).toContainText(PAGE_TITLE);
});
