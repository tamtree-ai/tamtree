/**
 * The benchmark retrofit, verified in a real browser (W2/W3/W5).
 *
 * The unit suite can say a `PageHeader` is rendered; it cannot say the shell bar
 * shows a breadcrumb beside it, that a sticky hero actually stays put while the
 * rail scrolls past, or that the grid stacks at the width the container query
 * names. Those are layout facts, and the samples handover's own lesson applies:
 * looking at the app beats the test suite, and **measuring** the app beats
 * looking at it — one finding in that pass was recorded wrong off a screenshot
 * and corrected by a five-line `getComputedStyle` probe. So this measures.
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';

/** Every listing the `listing-shell-header` rule governs, by route. */
const LISTINGS = [
  ['/agents', 'Agents'],
  ['/flows', 'Workflows'],
  ['/skills', 'Skills'],
  ['/tools', 'Tools & MCP'],
  ['/knowledge', 'Knowledge'],
  ['/runs', 'Runs'],
  ['/extensions', 'Extensions'],
  ['/assets', 'Assets'],
  ['/credentials', 'Credentials'],
  ['/models', 'Models'],
  ['/personas', 'Personas'],
  ['/memories', 'Memory'],
  ['/widgets', 'Widgets'],
  ['/evals', 'Evaluations'],
  ['/templates', 'Templates'],
  ['/proposals', 'Suggested fixes'],
  ['/budgets', 'Budgets'],
  ['/feedback', 'Feedback'],
  ['/model-collections', 'Model collections'],
  ['/settings/observability', 'Observability'],
  ['/trust', 'Trust'],
] as const;

async function signIn(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

/**
 * The seeded dev workspace has flows but no agents, and a listing with nothing
 * in it renders its empty-workspace state — no toolbar, no filters, no pager,
 * which is most of what this file is here to look at. So provision enough rows
 * to reach the loaded state.
 *
 * Idempotent against the persistent dev DB: it counts first and tops up, and
 * `X-Tamtree-Client: studio` is SEC-A4's CSRF gate, which 403s any mutating
 * `/api/*` call that is not the real frontend.
 */
async function ensureAgents(page: Page, atLeast: number) {
  const list = await page.request.get('/api/agents');
  const existing = (await list.json()).items as { name: string }[];
  for (let i = existing.length; i < atLeast; i++) {
    await page.request.post('/api/agents', {
      headers: { 'X-Tamtree-Client': 'studio' },
      data: {
        name: `Retrofit fixture ${String(i + 1).padStart(2, '0')}`,
        description: 'Created by benchmark-retrofit.spec.ts to reach the loaded list state.',
        instructions: 'Answer briefly and cite the handbook.',
      },
    });
  }
}

test.describe('the retrofit, in the browser', () => {
  test.beforeEach(async ({ page }) => {
    await signIn(page);
    await ensureAgents(page, 26); // > one 24-row page, so the pager has two
  });

  test('W2 — every listing shows exactly one <h1>, and the shell bar keeps a breadcrumb', async ({
    page,
  }) => {
    const problems: string[] = [];

    for (const [route, title] of LISTINGS) {
      await page.goto(route);
      await page.getByRole('heading', { level: 1 }).first().waitFor();

      const headings = await page.getByRole('heading', { level: 1 }).allTextContents();
      if (headings.length !== 1) {
        problems.push(`${route}: ${headings.length} <h1>s — ${JSON.stringify(headings)}`);
        continue;
      }
      if (!headings[0]!.includes(title)) {
        problems.push(`${route}: <h1> is ${JSON.stringify(headings[0])}, expected ${title}`);
      }

      // The shell bar's fallback: a breadcrumb, in `text-sm text-ink-3`, not a
      // heading. Four routes carry a crumb that differs from the page title on
      // purpose (the crumb is the nav label), so this asserts it is *present and
      // not a heading* rather than asserting the words.
      const crumb = page.locator('header nav[aria-label="Breadcrumb"] b').first();
      if ((await crumb.count()) === 0) problems.push(`${route}: no breadcrumb in the shell bar`);
    }

    expect(problems, problems.join('\n')).toEqual([]);
  });

  test('W3 — filters sit in the toolbar, always in view', async ({ page }) => {
    await page.goto('/agents');
    await page.getByRole('heading', { level: 1, name: 'Agents' }).waitFor();

    // No disclosure: the chips share the toolbar row with search and sort.
    await expect(page.getByRole('button', { name: /^Filters/ })).toHaveCount(0);
    const group = page.getByRole('group', { name: 'Filters' });
    await expect(group).toBeVisible();
    await expect(group.getByRole('button', { name: /Model/ })).toBeVisible();
    await expect(group.getByRole('button', { name: /Capabilities/ })).toBeVisible();
  });

  test('W3 — a filtered-empty listing is visibly not an empty workspace', async ({ page }) => {
    await page.goto('/agents');
    await page.getByRole('heading', { level: 1, name: 'Agents' }).waitFor();

    await page.getByLabel('Search agents').fill('zzz-no-such-agent-zzz');

    const empty = page.locator('text=/No agents match/').first();
    await expect(empty).toBeVisible();

    // `variant="results"` is a solid border; `variant="empty"` is dashed. That
    // is the whole visual distinction, so measure it rather than trust the prop.
    const panel = page.locator('div.rounded.border').filter({ hasText: 'No agents match' }).last();
    const style = await panel.evaluate((el) => getComputedStyle(el).borderStyle);
    expect(style, 'the no-results panel must not wear the empty-workspace dashes').toBe('solid');

    await page.getByRole('button', { name: 'Clear filters' }).click();
    await expect(page.getByLabel('Search agents')).toHaveValue('');
  });

  test('W3 — the pager is honest, and the view choice survives a reload', async ({ page }) => {
    await page.goto('/agents');
    await page.getByRole('heading', { level: 1, name: 'Agents' }).waitFor();

    // 26 fixtures over a 24-row page: "Showing 1–24 of N" and a second page.
    const pager = page.getByRole('navigation', { name: 'Pagination' });
    await expect(pager).toBeVisible();
    const summary = await pager.locator('p').first().textContent();
    const [, from, to, total] = summary!.match(/Showing (\d+)–(\d+) of (\d+)/)!;
    expect(Number(from)).toBe(1);
    expect(Number(to)).toBe(24);
    expect(Number(total)).toBeGreaterThanOrEqual(26);

    await pager.getByRole('button', { name: 'Page 2' }).click();
    await expect(pager.locator('p').first()).toContainText('Showing 25–');

    /* The defect `listPipeline` exists to prevent: narrowing the set while
       standing on page 2 used to leave an empty panel over a non-empty list.
       The pipeline returns the clamped page, so the rows come back. */
    await page.getByLabel('Search agents').fill('Retrofit fixture 01');
    await expect(page.getByText('Retrofit fixture 01').first()).toBeVisible();
    await page.getByLabel('Search agents').fill('');

    // The view choice is persisted per kind (`tamtree.agents.view`).
    await page.getByRole('radio', { name: /Table/ }).click();
    await expect(page.locator('table')).toBeVisible();
    await page.reload();
    await expect(page.locator('table')).toBeVisible();
    await page.getByRole('radio', { name: /Cards/ }).click(); // leave it as found
  });

  test('W5 — the hero pins, the rail scrolls past it, and Save stays reachable', async ({
    page,
  }) => {
    await page.goto('/agents');
    await page.getByRole('heading', { level: 1, name: 'Agents' }).waitFor();
    await page.locator('a[href^="/agents/"]').first().click();
    await page.waitForURL(/\/agents\/[0-9a-f-]+$/);

    // Exact: the usage popover's trigger ("… edits apply everywhere after you
    // save") is a button whose name also contains the word.
    const save = page.getByRole('button', { name: 'Save', exact: true });
    await expect(save).toBeVisible();
    await expect(save).toBeDisabled(); // on screen before the first edit, not after

    const hero = page.locator('header').filter({ has: page.getByRole('heading', { level: 1 }) });
    await expect(hero).toHaveCSS('position', 'sticky');

    /* The page does not scroll — `AppShell`'s `<main>` does, and `top-0` pins to
       *that*, not the window. So the fact to measure is "the hero comes to rest
       flush with its scroll container's top edge and stays there", not "the hero
       never moves": a sticky element first travels the frame's 32px of padding,
       and an assertion that forbade that failed here on correct behaviour. */
    const measure = (scrollTo: number) =>
      page.evaluate(async (target) => {
        const heading = document.querySelector('h1')!;
        const el = heading.closest('header')!;
        let node: HTMLElement | null = el.parentElement;
        while (
          node &&
          !(node.scrollHeight > node.clientHeight + 10 &&
            ['auto', 'scroll'].includes(getComputedStyle(node).overflowY))
        ) {
          node = node.parentElement;
        }
        const scroller = node ?? (document.scrollingElement as HTMLElement);
        scroller.scrollTop = target;
        await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
        // The rail is the grid's second child — a real handle, not a class guess.
        const rail = document.querySelector('[class*="@container/detail"] > div.grid')!
          .children[1] as HTMLElement;
        return {
          hero: el.getBoundingClientRect().top,
          scroller: scroller.getBoundingClientRect().top,
          rail: rail.getBoundingClientRect().top,
          scrolled: scroller.scrollTop,
        };
      }, scrollTo);

    const rest = await measure(0);
    const deep = await measure(900);
    const deeper = await measure(1800);

    expect(deep.scrolled, 'the page has room to scroll').toBeGreaterThan(200);
    expect(
      Math.abs(deep.hero - deep.scroller),
      'the hero comes to rest flush with the top of the scrolling region',
    ).toBeLessThan(2);
    expect(deeper.hero, 'and stays there as the page keeps moving').toBeCloseTo(deep.hero, 0);

    // The rail is the column that travels: two sticky columns would fight over
    // the same strip of viewport, so `DETAIL_RAIL_SCROLLING` gives that up.
    expect(deep.rail, 'the rail scrolls past the pinned hero').toBeLessThan(rest.rail);
    expect(await save.isVisible(), 'the primary travels with the hero').toBe(true);

    // Dirtying the form brings the bar — with the warning and Discard, and no
    // second Save anywhere on the page.
    const instructions = page.getByRole('textbox', { name: 'Instructions' });
    await instructions.click();
    await instructions.press('End');
    await instructions.pressSequentially(' Be brief.');

    const bar = page.getByRole('region', { name: /Unsaved/ });
    await expect(bar).toBeVisible();
    await expect(bar).toContainText('unsaved changes');
    await expect(bar.getByRole('button', { name: 'Discard' })).toBeVisible();
    await expect(bar.getByRole('button', { name: /Sav/ })).toHaveCount(0);
    await expect(save).toBeEnabled();
    await expect(page.getByRole('button', { name: /^Sav/ })).toHaveCount(1);
  });

  test('W5 — the detail grid stacks on the wrapper’s width, not the viewport’s', async ({
    page,
  }) => {
    await page.goto('/agents');
    await page.getByRole('heading', { level: 1, name: 'Agents' }).waitFor();
    await page.locator('a[href^="/agents/"]').first().click();
    await page.waitForURL(/\/agents\/[0-9a-f-]+$/);

    // The detail grid itself — a bare `div.grid` also matches icon tiles in the
    // shell and hero, which sit earlier in the document.
    const grid = page.locator('[class*="@container/detail"] > div.grid').first();
    const columnsAt = async () =>
      grid.evaluate((el) => getComputedStyle(el).gridTemplateColumns.split(' ').length);

    // Wide: two tracks. The shell rail (232px) and the page frame (64px) come
    // off the viewport before the wrapper sees it, which is exactly why this is
    // a container query — so the numbers below are viewport widths chosen to put
    // the *wrapper* either side of 880px, and the assertion is on the outcome.
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.waitForTimeout(200);
    expect(await columnsAt(), 'two columns at 1440px').toBe(2);

    await page.setViewportSize({ width: 1100, height: 900 });
    await page.waitForTimeout(200);
    const wrapperWidth = await page
      .locator('[class*="@container/detail"]')
      .first()
      .evaluate((el) => el.getBoundingClientRect().width);

    const columns = await columnsAt();
    // The rule is about the wrapper, so state the wrapper's width in the failure.
    expect(
      columns,
      `wrapper is ${Math.round(wrapperWidth)}px, so it should be ${wrapperWidth < 880 ? 1 : 2} column(s)`,
    ).toBe(wrapperWidth < 880 ? 1 : 2);
  });
});
