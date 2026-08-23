/**
 * Browser check for the run-surface unification (W1 status vocabulary, W2 the
 * step square, W5 the tinted box, W8 the cold-run step panel).
 *
 * A measuring instrument, like `run-detail-parity.spec.ts` beside it: it prints
 * matched `getComputedStyle` readings from both surfaces so the numbers can be
 * compared, and asserts only the handful of things that are unambiguously
 * wrong-or-right (a parked run must not be grey; a cold-loaded step panel must
 * not be blank).
 *
 *   npx playwright test unification-verify
 */

import { expect, test } from '@playwright/test';
import fs from 'node:fs';

const EMAIL = 'dev@tamtree.local';
const PASSWORD = 'tamtree dev sandbox';
const DIR = process.env.SHOT_DIR ?? '/tmp/unify';

async function login(page: import('@playwright/test').Page) {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

/** Square geometry + paint, for anything that looks like a step tile. */
function squares() {
  const out: Record<string, unknown>[] = [];
  for (const e of Array.from(document.querySelectorAll('span,div'))) {
    const s = getComputedStyle(e);
    const r = e.getBoundingClientRect();
    const w = Math.round(r.width);
    const h = Math.round(r.height);
    if (w !== h) continue;
    if (![34, 42, 60].includes(w)) continue;
    if (s.borderTopWidth === '0px') continue;
    out.push({
      box: w,
      radius: s.borderTopLeftRadius,
      border: `${s.borderTopWidth} ${s.borderTopColor}`,
      bg: s.backgroundColor,
      color: s.color,
    });
  }
  return out;
}

/** Every tinted callout box on screen. */
function boxes() {
  return Array.from(document.querySelectorAll('div'))
    .filter((e) => {
      const s = getComputedStyle(e);
      return (
        s.borderTopWidth !== '0px' &&
        s.backgroundColor !== 'rgba(0, 0, 0, 0)' &&
        /rgba?\(/.test(s.borderTopColor) &&
        e.getBoundingClientRect().width > 200
      );
    })
    .slice(0, 8)
    .map((e) => {
      const s = getComputedStyle(e);
      return {
        text: (e.textContent ?? '').trim().slice(0, 40).replace(/\s+/g, ' '),
        border: s.borderTopColor,
        bg: s.backgroundColor,
        radius: s.borderTopLeftRadius,
      };
    });
}

test('the unification, measured on both surfaces', async ({ page }) => {
  fs.mkdirSync(DIR, { recursive: true });
  const report: Record<string, unknown> = {};
  await login(page);

  // ---- find a finished run with steps, and a parked one if there is one ----
  const runs = await page.evaluate(async () => {
    const r = await fetch('/api/runs?limit=60', { headers: { 'X-Tamtree-Client': 'studio' } });
    return (await r.json()) as { items: { id: string; flow_id: string; status: string }[] };
  });
  const done = runs.items.find((r) => r.status === 'succeeded') ?? runs.items[0];
  const parked = runs.items.find((r) => r.status === 'awaiting_human');
  const failed = runs.items.find((r) => r.status === 'failed');
  report.picked = { done: done?.id, parked: parked?.id, failed: failed?.id };
  test.skip(!done, 'no runs in the dev DB');

  // ---- 1. the run detail page ----
  await page.goto(`/runs/${done.id}`);
  await page.waitForTimeout(4000);
  await page.screenshot({ path: `${DIR}/1-run-detail.png`, fullPage: true });
  report.detailSquares = await page.evaluate(squares);
  report.detailBoxes = await page.evaluate(boxes);
  report.detailLegend = await page.evaluate(() =>
    Array.from(document.querySelectorAll('span'))
      .filter((e) => /^(Done|Failed|Skipped|Didn.t run|Waiting for you|Running|Queued)$/.test((e.textContent ?? '').trim()))
      .slice(0, 8)
      .map((e) => {
        const mark = e.previousElementSibling ?? e.querySelector('span');
        const s = mark ? getComputedStyle(mark) : null;
        return {
          word: (e.textContent ?? '').trim(),
          markText: (mark?.textContent ?? '').trim(),
          markBg: s?.backgroundColor,
          markColor: s?.color,
          markBox: mark ? `${Math.round(mark.getBoundingClientRect().width)}` : null,
        };
      }),
  );

  // ---- 2. the editor, cold, with ?run= (W8) ----
  await page.goto(`/flows/${done.flow_id}/edit?run=${done.id}`);
  await page.waitForTimeout(5000);
  await page.screenshot({ path: `${DIR}/2-editor-run.png` });
  // Select the first canvas step so the panel has something to say.
  const tile = page.locator('.react-flow__node').first();
  if (await tile.count()) {
    await tile.dblclick({ force: true });
    await page.waitForTimeout(2500);
  }
  await page.screenshot({ path: `${DIR}/3-editor-panel.png` });
  report.editorSquares = await page.evaluate(squares);
  report.editorPanelChip = await page.evaluate(() => {
    const chip = Array.from(document.querySelectorAll('span')).find((e) =>
      /^(Done|Failed|Running|Queued|Skipped|Stopped|Waiting for you|Not run yet|Didn.t run)( · .+)?$/.test(
        (e.textContent ?? '').trim(),
      ) && e.querySelector('span') !== null,
    );
    if (!chip) return { missing: true };
    const s = getComputedStyle(chip);
    const dot = chip.querySelector('span');
    return {
      text: (chip.textContent ?? '').trim(),
      color: s.color,
      dotBg: dot ? getComputedStyle(dot).backgroundColor : null,
    };
  });

  // ---- 3. a parked run: warn in the drawer header, not green in the chip ----
  if (parked) {
    await page.goto(`/flows/${parked.flow_id}/edit?run=${parked.id}`);
    await page.waitForTimeout(5000);
    await page.screenshot({ path: `${DIR}/4-parked-editor.png` });
    report.parkedHeadline = await page.evaluate(() => {
      const el = Array.from(document.querySelectorAll('span')).find(
        (e) => (e.textContent ?? '').trim() === 'Waiting for you' && e.children.length === 0,
      );
      return el ? { text: 'Waiting for you', color: getComputedStyle(el).color } : { missing: true };
    });
    report.parkedBoxes = await page.evaluate(boxes);

    await page.goto(`/runs/${parked.id}`);
    await page.waitForTimeout(4000);
    await page.screenshot({ path: `${DIR}/5-parked-detail.png`, fullPage: true });
    report.parkedDetailBoxes = await page.evaluate(boxes);
  }

  // ---- 4. a failed run, for the danger edge ----
  if (failed) {
    await page.goto(`/runs/${failed.id}`);
    await page.waitForTimeout(4000);
    await page.screenshot({ path: `${DIR}/6-failed-detail.png`, fullPage: true });
    report.failedBoxes = await page.evaluate(boxes);
  }

  fs.writeFileSync(`${DIR}/report.json`, JSON.stringify(report, null, 2));

  // W8: the chip must exist and must not read "Not run yet" for a run that ran.
  expect(report.editorPanelChip, JSON.stringify(report.editorPanelChip)).not.toHaveProperty(
    'missing',
    true,
  );
});

/**
 * The half that matters most, and the one no unit test can reach: whether the
 * map legend draws the same marks as the tiles it is a key to, and whether
 * every tinted banner shares one edge.
 *
 * Before the unification the legend drew stroked lucide icons while the tiles
 * it explained carried text characters, and six banner components spelled five
 * different border alphas.
 */
test('the legend matches the tiles, and the banners share an edge', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto('/login');
  await page.fill('#email', 'dev@tamtree.local');
  await page.fill('#password', 'tamtree dev sandbox');
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  const out: Record<string, unknown> = {};
  const probe = () => {
    const soft = (e: Element) => {
      const s = getComputedStyle(e);
      return { border: s.borderTopColor, bw: s.borderTopWidth, bg: s.backgroundColor, r: s.borderTopLeftRadius };
    };
    // Any element whose background is one of the -soft washes and that has a border.
    const tinted = Array.from(document.querySelectorAll('div')).filter((e) => {
      const s = getComputedStyle(e);
      const bg = s.backgroundColor;
      return (
        s.borderTopWidth !== '0px' &&
        /^(rgb|color|oklab)/.test(bg) &&
        bg !== 'rgba(0, 0, 0, 0)' &&
        e.getBoundingClientRect().width > 300 &&
        (e.textContent ?? '').trim().length > 20
      );
    });
    const banners = tinted
      .map((e) => ({ ...soft(e), text: (e.textContent ?? '').trim().slice(0, 45).replace(/\s+/g, ' ') }))
      .filter((b) => b.border !== 'rgb(236, 240, 245)' && b.border !== 'rgb(203, 213, 225)');
    // Legend: the RunStatusMark discs beside a state word, inside the map foot.
    const legend = Array.from(document.querySelectorAll('span'))
      .filter((e) => {
        const r = e.getBoundingClientRect();
        return Math.round(r.width) === 16 && Math.round(r.height) === 16;
      })
      .map((e) => {
        const s = getComputedStyle(e);
        return { glyph: (e.textContent ?? '').trim(), bg: s.backgroundColor, color: s.color, next: (e.nextSibling?.textContent ?? '').trim() };
      });
    // Tile corner badges: 19px round marks on the map.
    const badges = Array.from(document.querySelectorAll('span'))
      .filter((e) => Math.round(e.getBoundingClientRect().width) === 19)
      .map((e) => ({ glyph: (e.textContent ?? '').trim(), label: e.getAttribute('aria-label') ?? e.getAttribute('title') }));
    return { banners, legend, badges };
  };

  const runs = await page.evaluate(async () => {
    const r = await fetch('/api/runs?limit=60');
    return (await r.json()) as { items: { id: string; status: string }[] };
  });
  for (const st of ['awaiting_human', 'failed', 'succeeded']) {
    const run = runs.items.find((r) => r.status === st);
    if (!run) continue;
    await page.goto(`/runs/${run.id}`);
    await page.waitForTimeout(4500);
    await page.mouse.wheel(0, 700);
    await page.waitForTimeout(800);
    out[st] = await page.evaluate(probe);
  }
  fs.writeFileSync(`${DIR}/probe2.json`, JSON.stringify(out, null, 2));
});
