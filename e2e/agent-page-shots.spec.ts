/**
 * CP-A1 review shots: the redesigned agent page (Task 1.5) and its attachment
 * picker (Task 1.4), in light and dark, at whatever catalog scale the workspace
 * currently holds. Drives the running dev stack; writes to $SHOT_DIR.
 *
 * The checkpoint asks for three scales, and the catalog is the thing that
 * changes between them, not the spec — so the run is:
 *
 *   SHOT_SCALE=empty  …                                    # a fresh workspace
 *   SHOT_SCALE=normal …                                    # `tamtree seed --dev`
 *   uv run python scripts/seed_agent_ui_scale.py
 *   SHOT_SCALE=scale  …                                    # 40 servers x 15 tools
 *
 * `empty` registers its own account, so the empty states are the real thing
 * (no tools to offer, no agents yet) rather than a dev workspace with the rows
 * hidden. The other two sign in as the dev user and open the same agent, so the
 * only difference between those two sets is how big the catalog behind the
 * picker is — which is exactly what the checkpoint is looking at.
 *
 * Not an assertion suite except for the latency probe at the end, which is the
 * phase file's stated bar: search p50 < 300 ms against the dev stack.
 */

import { expect, test, type Browser, type Locator, type Page } from '@playwright/test';

const DEV = { email: 'dev@tamtree.local', password: 'tamtree dev sandbox' };
const SHOTS = process.env.SHOT_DIR ?? '/tmp/agent-ui-w1';
const SCALE = process.env.SHOT_SCALE ?? 'normal';
const EMPTY = SCALE === 'empty';

/** `screenshot` does not wait for animations the way `toHaveScreenshot` does, so
 *  shooting on `toBeVisible` alone catches the dialog mid-fade. */
async function settled(dialog: Locator) {
  await dialog.evaluate((element) =>
    Promise.all(
      element.getAnimations({ subtree: true }).map((animation) => animation.finished.catch(() => {})),
    ),
  );
}

async function signIn(page: Page) {
  await page.goto('/login');
  await page.fill('#email', DEV.email);
  await page.fill('#password', DEV.password);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

/** A brand-new account, and therefore a workspace with nothing in it at all. */
async function registerFresh(page: Page) {
  const email = `cpa1-${Date.now()}-${Math.floor(Math.random() * 1e6)}@example.com`;
  await page.goto('/register');
  await page.getByLabel('Name').fill('CP-A1 Reviewer');
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password').fill('cp-a1-password-long-1');
  await page.getByRole('button', { name: 'Create account' }).click();
  await page.waitForURL('**/dashboard');
}

/** Land on `/agents/:id` — the first agent there, or a new one in an empty
 *  workspace (where the list is the empty state and worth a shot of its own). */
async function openAgent(page: Page, scheme: string) {
  await page.goto('/agents');
  if (EMPTY) {
    await expect(page.getByText('No agents yet.')).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/${SCALE}-0-agents-empty-${scheme}.png` });
    await page.getByRole('button', { name: 'Create your first agent' }).click();
    await page.getByLabel('Name').fill('Support Lead');
    await page
      .getByLabel('What should this agent do?')
      .fill('Answer customer questions about orders, refunds and delivery.');
    await page.getByRole('button', { name: 'Create agent' }).click();
  } else {
    await page.getByRole('cell', { name: /./ }).first().click();
  }
  await page.waitForURL('**/agents/*');
  await expect(page.getByRole('heading', { name: 'Tools', exact: true })).toBeVisible();
}

async function shootSequence(page: Page, scheme: 'light' | 'dark') {
  if (EMPTY) await registerFresh(page);
  else await signIn(page);
  await openAgent(page, scheme);

  // 1 — the page: attached rows with their badges, the job description, and the
  //     one "Model & behaviour" card on the right.
  await page.screenshot({ path: `${SHOTS}/${SCALE}-1-agent-page-${scheme}.png`, fullPage: true });

  // 2 — the picker in browse mode: one row per source, nothing loaded until a
  //     group is expanded. This is the shot that shows what 40 servers look like.
  const tools = page
    .locator('div.scroll-mt-20', {
      has: page.getByRole('heading', { name: 'Tools', exact: true }),
    })
    .first();
  await tools.getByRole('button', { name: /Add tool/ }).click();
  const picker = page.getByRole('dialog', { name: 'Add tools' });
  await expect(picker).toBeVisible();
  await expect(picker.getByText('Looking…')).toHaveCount(0);
  await settled(picker);
  await page.screenshot({ path: `${SHOTS}/${SCALE}-2-picker-browse-${scheme}.png` });

  // 3 — one group expanded: the lazy fetch that keeps browse cheap.
  const groups = picker.locator('button[aria-expanded]');
  if (await groups.count()) {
    await groups.first().click();
    await expect(picker.getByText('Looking…')).toHaveCount(0);
    await page.screenshot({ path: `${SHOTS}/${SCALE}-3-picker-expanded-${scheme}.png` });
  }

  // 4 — search: server-side, capped, with the honest "first N of M" line when
  //     the match set is bigger than the page.
  await picker.getByRole('searchbox').fill('e');
  // The query is debounced, so "no spinner" is true before the search has even
  // been issued — browse is still on screen. Search mode drops the group
  // headers, so their absence is what says the switch actually happened.
  await expect(picker.locator('button[aria-expanded]')).toHaveCount(0);
  await expect(picker.getByText('Looking…')).toHaveCount(0);
  await page.screenshot({ path: `${SHOTS}/${SCALE}-4-picker-search-${scheme}.png` });

  // 5 — an attachment staged but not saved: the sticky dirty bar (D-AI6).
  const option = picker.locator('label:has(input[type=checkbox]:not([disabled]))').first();
  if (await option.count()) {
    await option.locator('input').check();
    await picker.getByRole('button', { name: /^Add 1 tool$/ }).click();
    await expect(picker).toBeHidden();
    await expect(page.getByText('You have unsaved changes')).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/${SCALE}-5-dirty-bar-${scheme}.png` });
    // Leave the shared agent as we found it — Discard, never Save.
    await page.getByRole('button', { name: 'Discard' }).click();
    await expect(page.getByText('You have unsaved changes')).toHaveCount(0);
  } else {
    await picker.getByRole('button', { name: 'Cancel' }).click();
    await page.screenshot({ path: `${SHOTS}/${SCALE}-5-no-tools-${scheme}.png` });
  }
}

test('CP-A1 agent-page shots — light', async ({ page }) => {
  await shootSequence(page, 'light');
});

test('CP-A1 agent-page shots — dark', async ({ browser }: { browser: Browser }) => {
  const context = await browser.newContext({ colorScheme: 'dark' });
  const page = await context.newPage();
  await shootSequence(page, 'dark');
  await context.close();
});

/**
 * The phase file's sanity bar for D-AI3. Measures what the picker's debounced
 * keystroke actually costs — one `GET /api/tools?q=…&limit=50` through the same
 * session the browser holds — rather than the round trip including the 250 ms
 * debounce, which would measure the constant, not the query.
 */
test('picker search stays under the latency bar', async ({ page }) => {
  test.skip(EMPTY, 'an empty workspace has nothing to search');
  await signIn(page);

  const queries = ['e', 'a', 'is', 'create', 'issue', 'sea', 'up', 'doc', 'me', 'list'];
  const samples: number[] = [];
  for (let round = 0; round < 3; round++) {
    for (const q of queries) {
      const started = Date.now();
      const response = await page.request.get(
        `/api/tools?status=approved&limit=50&q=${encodeURIComponent(q)}`,
      );
      expect(response.ok()).toBe(true);
      samples.push(Date.now() - started);
    }
  }
  samples.sort((a, b) => a - b);
  const at = (p: number) => samples[Math.min(samples.length - 1, Math.floor(samples.length * p))];
  console.log(
    `[${SCALE}] tools search over ${samples.length} calls:` +
      ` p50 ${at(0.5)}ms, p95 ${at(0.95)}ms, max ${samples[samples.length - 1]}ms`,
  );
  expect(at(0.5)).toBeLessThan(300);
});
