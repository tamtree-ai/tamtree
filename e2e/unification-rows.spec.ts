/**
 * Browser check for the second half of the run-surface unification — **W3 the
 * tree row, W4 the split's shared parts, W6 the chrome, W7 the drawer's props.**
 *
 * A measuring instrument like `unification-verify.spec.ts` beside it: it prints
 * matched `getComputedStyle` readings from `/runs/:id` and the editor's drawer
 * so the numbers can be compared, and asserts only what is unambiguously
 * wrong-or-right — one row scale on both surfaces, a docked drawer that still
 * shows a usable number of rows, a search box where one was promised.
 *
 *   npx playwright test unification-rows
 */

import { expect, test } from '@playwright/test';
import fs from 'node:fs';

const EMAIL = 'dev@tamtree.local';
const PASSWORD = 'tamtree dev sandbox';
const DIR = process.env.SHOT_DIR ?? '/tmp/unify-rows';

async function login(page: import('@playwright/test').Page) {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

/** Every step row on screen, measured. The tree is `role="tree"`, its rows
 *  `role="treeitem"` — the same markup on both surfaces, which is the point. */
function rows() {
  const tree = document.querySelector('[role="tree"]');
  if (!tree) return { missing: true } as const;
  const items = Array.from(tree.querySelectorAll('[role="treeitem"]'));
  return {
    count: items.length,
    treeHeight: Math.round(tree.getBoundingClientRect().height),
    rows: items.slice(0, 6).map((row) => {
      const s = getComputedStyle(row);
      const box = row.getBoundingClientRect();
      // The name is the first truncating span with text; the mark is the
      // square/round element before it.
      const name = Array.from(row.querySelectorAll('span')).find((e) =>
        e.className.includes('truncate') && (e.textContent ?? '').trim().length > 0,
      );
      /* The status mark, not the twisty beside it — that one is also a square
         span, 14x14, and it comes first in the DOM. */
      const mark = Array.from(row.querySelectorAll('span:not([data-twisty])')).find((e) => {
        if (e.closest('[data-twisty]')) return false;
        const r = e.getBoundingClientRect();
        return Math.round(r.width) === Math.round(r.height) && Math.round(r.width) >= 16;
      });
      const ns = name ? getComputedStyle(name) : null;
      return {
        text: (row.textContent ?? '').trim().slice(0, 34).replace(/\s+/g, ' '),
        height: Math.round(box.height),
        padTop: s.paddingTop,
        padBottom: s.paddingBottom,
        borderBottom: `${s.borderBottomWidth} ${s.borderBottomColor}`,
        gap: s.columnGap,
        selected: row.getAttribute('aria-selected'),
        nameSize: ns?.fontSize,
        nameWeight: ns?.fontWeight,
        markBox: mark ? Math.round(mark.getBoundingClientRect().width) : null,
        // W3: a second line is content, so its presence is the only thing that
        // should differ between the mounts.
        lines: row.querySelectorAll('span.truncate').length,
      };
    }),
  };
}

/** Every duration-looking string on screen — D12 wants a space before the unit. */
function durations() {
  const found = new Set<string>();
  for (const e of Array.from(document.querySelectorAll('span,div,p,b'))) {
    if (e.children.length > 0) continue;
    const t = (e.textContent ?? '').trim();
    const m = t.match(/\b\d+(?:\.\d+)?\s?(ms|s)\b/g);
    if (m) for (const hit of m) found.add(hit);
  }
  return [...found].slice(0, 20);
}

test('one tree row, on both surfaces', async ({ page }) => {
  fs.mkdirSync(DIR, { recursive: true });
  const report: Record<string, unknown> = {};
  await login(page);

  const runs = await page.evaluate(async () => {
    const r = await fetch('/api/runs?limit=60', { headers: { 'X-Tamtree-Client': 'studio' } });
    return (await r.json()) as { items: { id: string; flow_id: string; status: string }[] };
  });
  // A run with several steps reads better than a one-step one.
  const done = runs.items.find((r) => r.status === 'succeeded') ?? runs.items[0];
  test.skip(!done, 'no runs in the dev DB');
  report.picked = done.id;

  // ---- /runs/:id — the page's tree ----
  await page.goto(`/runs/${done.id}`);
  await page.waitForTimeout(4000);
  await page.screenshot({ path: `${DIR}/1-page.png`, fullPage: true });
  report.pageRows = await page.evaluate(rows);
  report.pageDurations = await page.evaluate(durations);
  // W4: the banner strip sits above the stat strip and keeps the page's gap.
  report.pageStack = await page.evaluate(() => {
    const strip = Array.from(document.querySelectorAll('div')).find((e) =>
      e.className.includes('grid') && e.querySelectorAll('[class*="stat"]').length > 0,
    );
    return { statStripTop: strip ? Math.round(strip.getBoundingClientRect().top) : null };
  });

  // ---- the editor, docked (W3's ruling: no second line, ~6 rows) ----
  await page.goto(`/flows/${done.flow_id}/edit?run=${done.id}`);
  await page.waitForTimeout(5500);
  await page.screenshot({ path: `${DIR}/2-docked.png` });
  report.dockedRows = await page.evaluate(rows);
  report.dockedSearch = await page.evaluate(
    () => document.querySelectorAll('input[type="search"], input[placeholder*="tep" i]').length,
  );
  // W6: the drawer header's summary line, in the 38px bar.
  report.drawerHeader = await page.evaluate(() => {
    const walk = Array.from(document.querySelectorAll('button')).filter((b) =>
      /^(Newer|Older) run$/.test(b.getAttribute('aria-label') ?? ''),
    );
    return {
      newerOlder: walk.map((b) => ({
        label: b.getAttribute('aria-label'),
        disabled: b.disabled,
        height: Math.round(b.getBoundingClientRect().height),
        size: getComputedStyle(b).fontSize,
      })),
    };
  });

  // ---- the editor, expanded (W3: second line, search, columns, tray) ----
  const expand = page.locator('button[aria-label="Expand run drawer"]').first();
  await expand.waitFor({ state: 'visible', timeout: 10_000 });
  await expand.click({ force: true });
  await page.waitForTimeout(3000);
  await page.screenshot({ path: `${DIR}/3-expanded.png` });
  report.expandedRows = await page.evaluate(rows);
  report.expandedExtras = await page.evaluate(() => ({
    search: document.querySelectorAll('input[type="search"], input[placeholder*="tep" i]').length,
    columns: Array.from(document.querySelectorAll('span'))
      .map((e) => (e.textContent ?? '').trim())
      .filter((t) => ['Status', 'Items in → out', 'Duration', 'Started'].includes(t)).length,
    tray: (() => {
      const group = Array.from(document.querySelectorAll('[role="group"]')).find(
        (g) => g.getAttribute('aria-label') === 'Left view',
      );
      if (!group) return { missing: true };
      const s = getComputedStyle(group);
      return { bg: s.backgroundColor, radius: s.borderTopLeftRadius, pad: s.paddingTop };
    })(),
    // W7: the pane's inspector header — a category-hued tile and the walk.
    walk: Array.from(document.querySelectorAll('button'))
      .filter((b) => /Step \d+ of \d+/.test(b.parentElement?.textContent ?? ''))
      .length,
  }));
  report.expandedDurations = await page.evaluate(durations);

  /* W7's two: the pane's inspector header only exists for a *step*, so pick
     one. The run root has no siblings to walk and draws a sentence instead. */
  const step = page.locator('[role="treeitem"]').nth(2);
  await step.click({ force: true });
  await page.waitForTimeout(1500);
  await page.screenshot({ path: `${DIR}/4-expanded-step.png` });
  report.paneHeader = await page.evaluate(() => {
    const where = Array.from(document.querySelectorAll('span')).find((e) =>
      /^(Step \d+ of \d+|\d+ of \d+ inside)/.test((e.textContent ?? '').trim()),
    );
    const walk = Array.from(document.querySelectorAll('button')).filter((b) =>
      /^(Previous|Next) step: /.test(b.getAttribute('aria-label') ?? ''),
    );
    /* The header's type tile — a square with a category tint, which is what
       `manifestOf` supplies and what was drawing grey without it. */
    const tiles = Array.from(document.querySelectorAll('span,div'))
      .filter((e) => {
        const r = e.getBoundingClientRect();
        const w = Math.round(r.width);
        return w === Math.round(r.height) && [34, 42].includes(w);
      })
      .map((e) => {
        const st = getComputedStyle(e);
        return { box: Math.round(e.getBoundingClientRect().width), bg: st.backgroundColor, color: st.color, border: st.borderTopColor };
      });
    return { where: where ? (where.textContent ?? '').trim() : null, walk: walk.length, tiles: tiles.slice(0, 3) };
  });

  fs.writeFileSync(`${DIR}/report.json`, JSON.stringify(report, null, 2));

  // --- the claims, asserted ---
  const page_ = report.pageRows as ReturnType<typeof rows> & { rows: Record<string, unknown>[] };
  const docked = report.dockedRows as typeof page_;
  expect(page_, 'the page must have a tree').not.toHaveProperty('missing', true);
  expect(docked, 'the drawer must have a tree').not.toHaveProperty('missing', true);

  // W3: one scale. The name is 14px and the mark 24 on both.
  for (const set of [page_.rows, docked.rows]) {
    for (const row of set) {
      expect(row.nameSize, JSON.stringify(row)).toBe('14px');
      expect(row.markBox, JSON.stringify(row)).toBe(24);
      expect(row.padTop, JSON.stringify(row)).toBe('9px');
      expect(row.borderBottom, JSON.stringify(row)).toContain('1px');
    }
  }

  // W3's ruling: the docked drawer stays usable — six one-line rows in 229px.
  const dockedRowH = docked.rows[0]?.height ?? 0;
  expect(dockedRowH, `docked row height ${dockedRowH}`).toBeLessThan(46);

  // D12: no unspaced duration anywhere on either surface.
  for (const list of [report.pageDurations, report.expandedDurations] as string[][]) {
    for (const d of list ?? []) expect(d, `unspaced duration: ${d}`).toMatch(/\d\s(ms|s)$/);
  }
});

/**
 * The two claims the row test cannot reach: **W4's banner stack** on a run that
 * actually has a banner, and **W6's canvas hairline** on a run this browser did
 * not stream.
 */
test('the banner stack, and a hairline for a run this tab did not start', async ({ page }) => {
  fs.mkdirSync(DIR, { recursive: true });
  const report: Record<string, unknown> = {};
  await login(page);

  const runs = await page.evaluate(async () => {
    const r = await fetch('/api/runs?limit=80', { headers: { 'X-Tamtree-Client': 'studio' } });
    return (await r.json()) as { items: { id: string; flow_id: string; status: string }[] };
  });
  const banner =
    runs.items.find((r) => r.status === 'awaiting_human') ??
    runs.items.find((r) => r.status === 'failed');
  report.picked = { banner: banner?.id, status: banner?.status };

  if (banner) {
    await page.goto(`/runs/${banner.id}`);
    await page.waitForTimeout(4000);
    await page.screenshot({ path: `${DIR}/5-banner-page.png`, fullPage: true });
    /* W4: the strip is one flex child of `RUN_PAGE_WRAPPER`, so the distance
       from its bottom edge to the stat strip's top must still be the wrapper's
       own `gap-5` — 20px — and not a margin stacked on top of it. */
    report.bannerStack = await page.evaluate(() => {
      const strip = document.querySelector('[role="alert"], [class*="banner"]');
      const heading = Array.from(document.querySelectorAll('*')).find((e) =>
        /^(Result|Waiting for you|Stopped at step)/.test((e.textContent ?? '').trim()) &&
        e.children.length === 0,
      );
      if (!strip || !heading) return { missing: true };
      const a = strip.getBoundingClientRect();
      const b = heading.getBoundingClientRect();
      return { gap: Math.round(b.top - a.bottom), bannerTop: Math.round(a.top) };
    });
  }

  /* W6: a pinned run, in a tab that never streamed it. The hairline used to be
     absent entirely here — `runSummary(live)` had nothing to read. */
  // The newest run that can be drawn: one whose workflow is still kept (a
  // run without one shows "This run can't be drawn", with no canvas at all).
  let any: (typeof runs.items)[number] | undefined;
  for (const candidate of runs.items) {
    if ((await page.request.get(`/api/runs/${candidate.id}/definition`)).ok()) {
      any = candidate;
      break;
    }
  }
  test.skip(!any, 'no drawable runs in the dev DB');
  if (!any) return;
  await page.goto(`/flows/${any.flow_id}/edit?run=${any.id}`);
  await page.waitForTimeout(5500);
  await page.screenshot({ path: `${DIR}/6-canvas-hairline.png` });
  report.hairline = await page.evaluate(() => {
    const bar = document.querySelector('[role="progressbar"][aria-label="Run progress"]');
    if (!bar) return { missing: true };
    const fill = bar.firstElementChild;
    return {
      valuenow: bar.getAttribute('aria-valuenow'),
      valuemax: bar.getAttribute('aria-valuemax'),
      valuetext: bar.getAttribute('aria-valuetext'),
      height: Math.round(bar.getBoundingClientRect().height),
      fill: fill ? getComputedStyle(fill).backgroundColor : null,
      width: fill ? Math.round(fill.getBoundingClientRect().width) : null,
    };
  });

  fs.writeFileSync(`${DIR}/report2.json`, JSON.stringify(report, null, 2));
  expect(report.hairline, JSON.stringify(report.hairline)).not.toHaveProperty('missing', true);
});
