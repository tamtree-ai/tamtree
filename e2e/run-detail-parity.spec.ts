/**
 * The parity harness for `/runs/:id` against `tamtreerundetail.html`.
 *
 * Written for `08-visual-parity-audit.md` (planning repo,
 * `changes/2026-08-19-run-detail-parity/`) and kept because that audit still
 * has open tasks — D5–D12 are the shared-component half, deferred by the owner
 * on 2026-08-23, and the way to check any of them is to put the two pages side
 * by side at the same width and read `getComputedStyle` off both rather than
 * off the source.
 *
 *   RUN_ID=<a run with a published version> npx playwright test run-detail-parity
 *
 * Writes screenshots and a `parity.json` of matched element measurements to
 * `SHOT_DIR` (default /tmp/parity). Nothing here asserts: it is a measuring
 * instrument, and what it measures is a design decision, not a regression.
 */

import { test } from '@playwright/test';
import fs from 'node:fs';

const EMAIL = 'dev@tamtree.local';
const PASSWORD = 'tamtree dev sandbox';
const DIR = process.env.SHOT_DIR ?? '/tmp/parity';
const RUN = process.env.RUN_ID;
const PROTO =
  process.env.PROTO_URL ??
  'file:///Users/prasad/sites/multiagent/changes/2026-08-19-run-detail-parity/tamtreerundetail.html';

/** Runs in the page. Matches elements by their *text*, because the two pages
 *  share no class names — that is the whole point of the comparison. */
function measure() {
  const cs = (e: Element | null | undefined, name: string): Record<string, unknown> => {
    if (!e) return { name, missing: true };
    const s = getComputedStyle(e);
    const r = e.getBoundingClientRect();
    return {
      name,
      text: (e.textContent ?? '').trim().slice(0, 50).replace(/\s+/g, ' '),
      font: `${s.fontSize}/${s.lineHeight} w${s.fontWeight} ls${s.letterSpacing} ${s.textTransform}`,
      color: s.color,
      bg: s.backgroundColor,
      border: `${s.borderTopWidth} ${s.borderTopColor} r${s.borderTopLeftRadius}`,
      pad: `${s.paddingTop} ${s.paddingRight} ${s.paddingBottom} ${s.paddingLeft}`.replace(/px/g, ''),
      gap: s.gap,
      maxW: s.maxWidth,
      box: `${Math.round(r.x)},${Math.round(r.y)} ${Math.round(r.width)}x${Math.round(r.height)}`,
    };
  };
  const leaf = (t: string) =>
    Array.from(document.querySelectorAll('*')).find(
      (e) => (e.textContent ?? '').trim() === t && e.children.length === 0,
    );
  const starts = (t: string) =>
    Array.from(document.querySelectorAll('p,div,span,h1,h2')).find((e) =>
      (e.textContent ?? '').trim().startsWith(t),
    );

  const wrapper =
    document.querySelector('.wrapper') ?? document.querySelector('[class*="max-w-[13"]');
  const kids = wrapper ? Array.from(wrapper.children) : [];
  const rhythm: string[] = [];
  for (let i = 1; i < kids.length; i++) {
    const prev = kids[i - 1].getBoundingClientRect();
    const here = kids[i].getBoundingClientRect();
    rhythm.push(
      `${(kids[i - 1].textContent ?? '').trim().slice(0, 18)} -> ` +
        `${(kids[i].textContent ?? '').trim().slice(0, 18)}: ${Math.round(here.y - prev.bottom)}`,
    );
  }

  const statLabel = leaf('Result') ?? leaf('RESULT');
  return {
    rhythm,
    elements: [
      cs(document.querySelector('h1'), 'h1'),
      cs(starts('All ') ?? starts('4 of '), 'lede'),
      cs(statLabel, 'stat-label'),
      cs(statLabel?.nextElementSibling, 'stat-value'),
      cs(statLabel?.parentElement, 'stat-card'),
      cs(starts('The run, start to finish'), 'section-title'),
      cs(starts('The same picture as the flow editor'), 'section-desc'),
      cs(leaf('Start')?.parentElement, 'map-node'),
      cs(leaf('The whole run'), 'tree-root-name'),
      cs(leaf('What it cost') ?? leaf('WHAT IT COST'), 'fold-cell-label'),
    ],
  };
}

test('run detail — the shipped page', async ({ page }) => {
  test.skip(!RUN, 'set RUN_ID to a run whose flow has a published version');
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
  await page.goto(`/runs/${RUN}`);
  // React Flow's `fitView` settles a frame after the definition arrives.
  await page.waitForTimeout(4000);
  fs.mkdirSync(DIR, { recursive: true });
  await page.screenshot({ path: `${DIR}/live.png` });
  fs.writeFileSync(`${DIR}/parity-live.json`, JSON.stringify(await page.evaluate(measure), null, 2));
});

test('run detail — the design', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto(PROTO);
  await page.waitForTimeout(1200);
  fs.mkdirSync(DIR, { recursive: true });
  await page.screenshot({ path: `${DIR}/design.png` });
  fs.writeFileSync(
    `${DIR}/parity-design.json`,
    JSON.stringify(await page.evaluate(measure), null, 2),
  );
});
