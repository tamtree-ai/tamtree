/**
 * Measures the eight findings the sample pages reported, in a real browser.
 *
 * Every claim here about a size or a colour is taken with `getComputedStyle`
 * or `getBoundingClientRect` against the running app, never read off a
 * screenshot. That is not pedantry: F2 was originally recorded as "focus
 * overrides the error border" from a screenshot, and the border was fine all
 * along — the defect was the halo. A five-line measurement corrected it.
 *
 * Writing this pass produced three more of the same lesson, worth keeping:
 *
 *  - The field carries `transition-[border-color,box-shadow]`. Reading it the
 *    instant after `focus()` samples frame one of that transition — an
 *    0.004-alpha shadow at 0.02px spread — which looks exactly like no shadow
 *    at all. It reported a correct fix as broken.
 *  - `getComputedStyle` returns `rgb()`; the tokens are hex. Comparing the two
 *    as strings reported a correct danger border as wrong.
 *  - The 93-character record is one of ten hostile fixtures among 237 and the
 *    default sort does not put it on page 1, so "the longest name on screen"
 *    was 20 characters and F4 looked unfixed.
 *
 * All three failed *safe* — they cried wolf rather than passing something
 * broken. A measurement harness that can only err in that direction is worth
 * more than one you trust.
 *
 * Usage: node scripts/measure-samples.mjs
 *   Requires `make infra` + `make dev` (API on :8000, Vite on :5173).
 *   Registers a throwaway user; the sample pages are dev-only routes.
 */
import { chromium } from 'playwright-core';

const APP = 'http://localhost:5173';
const browser = await chromium.launch({ channel: 'chrome' });
let fails = 0;
const check = (name, pass, detail) => {
  if (!pass) fails += 1;
  console.log(`${pass ? 'PASS' : 'FAIL'}  ${name}${detail ? ` — ${detail}` : ''}`);
};

const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
const page = await context.newPage();
const email = `measure-${Date.now()}@example.com`;
await page.goto(`${APP}/register`, { waitUntil: 'networkidle' });
await page.fill('#name', 'Measure');
await page.fill('#email', email);
await page.fill('#password', 'correct horse ok');
await page.click('button[type=submit]');
await page.waitForURL('**/dashboard');

// ─── F1 · the detail grid ────────────────────────────────────────────────────
console.log('\n── F1 · detail grid, per viewport ──');
for (const width of [1440, 1280, 1024]) {
  await page.setViewportSize({ width, height: 900 });
  await page.goto(`${APP}/foundations/form`, { waitUntil: 'networkidle' });
  await page.waitForSelector('#f-name');
  const m = await page.evaluate(() => {
    const grid = document.querySelector('#f-name').closest('[class*="grid-cols-1"]');
    const tracks = getComputedStyle(grid).gridTemplateColumns.split(' ').map(parseFloat);
    return {
      tracks,
      input: document.querySelector('#f-name').getBoundingClientRect().width,
      pageScroll: document.documentElement.scrollWidth,
      pageClient: document.documentElement.clientWidth,
    };
  });
  const stacked = m.tracks.length === 1;
  console.log(
    `  ${width}px → ${stacked ? `stacked, ${Math.round(m.tracks[0])}px` : `${m.tracks.map(Math.round).join(' / ')}`}` +
      `, #f-name ${Math.round(m.input)}px`,
  );
  check(`  no horizontal page scroll at ${width}`, m.pageScroll === m.pageClient,
    `${m.pageScroll} vs ${m.pageClient}`);
  // The defect: an editor track narrower than the rail.
  if (!stacked) {
    check(`  editor track wider than rail at ${width}`, m.tracks[0] > m.tracks[1],
      `${Math.round(m.tracks[0])} vs ${Math.round(m.tracks[1])}`);
  }
  check(`  #f-name usable at ${width}`, m.input > 250, `${Math.round(m.input)}px`);
}

// ─── F2 · one hue per state ──────────────────────────────────────────────────
console.log('\n── F2 · invalid field, focused ──');
await page.setViewportSize({ width: 1440, height: 900 });
await page.goto(`${APP}/foundations/form`, { waitUntil: 'networkidle' });
await page.fill('#f-name', '');
await page.focus('#f-name');
// The field transitions border-color and box-shadow. Reading it the instant
// after focus samples frame one of that transition — the first pass here
// measured an 0.004-alpha shadow at 0.02px spread and called it empty.
await page.waitForTimeout(600);
const f2 = await page.evaluate(() => {
  const el = document.querySelector('#f-name');
  const cs = getComputedStyle(el);
  const root = getComputedStyle(document.documentElement);
  return {
    invalid: el.getAttribute('aria-invalid'),
    border: cs.borderTopColor,
    shadow: cs.boxShadow,
    danger: root.getPropertyValue('--danger').trim(),
    dangerRing: root.getPropertyValue('--danger-ring').trim(),
    brandRing: root.getPropertyValue('--brand-ring').trim(),
  };
});
console.log(`  aria-invalid=${f2.invalid} border=${f2.border} shadow=${f2.shadow}`);
console.log(`  --danger-ring=${f2.dangerRing}  --brand-ring=${f2.brandRing}`);
const norm = (s) => s.replace(/\s/g, '');
/** #rrggbb or rgb(...) → "r,g,b". Comparing the two forms as strings reports a
 *  correct colour as a failure, which is how the first pass here read a
 *  perfectly good danger border as wrong. */
const rgb = (v) => {
  const hex = v.trim().match(/^#([0-9a-f]{6})$/i);
  if (hex) return [0, 2, 4].map((i) => parseInt(hex[1].slice(i, i + 2), 16)).join(',');
  return (v.match(/\d+(\.\d+)?/g) ?? []).slice(0, 3).map(Number).join(',');
};
check('  invalid border is danger', rgb(f2.border) === rgb(f2.danger),
  `${f2.border} vs --danger ${f2.danger}`);
check('  focus halo is danger, not brand',
  norm(f2.shadow).includes(norm(f2.dangerRing)) && !norm(f2.shadow).includes(norm(f2.brandRing)));

await page.fill('#f-name', 'Valid name');
await page.focus('#f-name');
await page.waitForTimeout(600);
const f2ok = await page.evaluate(() => {
  const cs = getComputedStyle(document.querySelector('#f-name'));
  const brand = getComputedStyle(document.documentElement).getPropertyValue('--brand-ring').trim();
  return { shadow: cs.boxShadow, brand };
});
check('  a valid field still focuses brand', norm(f2ok.shadow).includes(norm(f2ok.brand)),
  f2ok.shadow);

// ─── F6 · switch row label ───────────────────────────────────────────────────
console.log('\n── F6 · switch row ──');
const f6 = await page.evaluate(() => {
  const label = document.querySelector('label[for="f-auto"]');
  const cs = getComputedStyle(label);
  return { text: label.textContent, transform: cs.textTransform, size: cs.fontSize };
});
console.log(`  "${f6.text}" text-transform=${f6.transform} ${f6.size}`);
check('  switch row is not shouted', f6.transform === 'none');

// ─── the listing ─────────────────────────────────────────────────────────────
console.log('\n── F8 · sort chip at rest ──');
await page.goto(`${APP}/foundations/list`, { waitUntil: 'networkidle' });
await page.waitForSelector('article, [class*="EntityCard"], a[href="/foundations/form"]');
const f8 = await page.evaluate(() => {
  const chip = [...document.querySelectorAll('button')].find((b) => b.textContent.startsWith('Sort:'));
  const soft = getComputedStyle(document.documentElement).getPropertyValue('--brand-soft').trim();
  return { text: chip.textContent, bg: getComputedStyle(chip).backgroundColor, soft };
});
console.log(`  "${f8.text}" background=${f8.bg}  --brand-soft=${f8.soft}`);
check('  sort chip rests neutral', norm(f8.bg) !== norm(f8.soft));

// ─── F3 / F4 · the card ──────────────────────────────────────────────────────
console.log('\n── F3/F4 · cards at the grid minimum ──');
await page.setViewportSize({ width: 1024, height: 900 });
// The 93-character record is one of ten hostile fixtures among 237, and the
// default sort does not put it on page 1. Search for it rather than hoping.
await page.getByRole('searchbox').or(page.getByLabel('Search records')).fill('Quarterly');
await page.waitForTimeout(400);
const cards = await page.evaluate(() => {
  const links = [...document.querySelectorAll('a[href="/foundations/form"]')].filter(
    (a) => a.className.includes('line-clamp-2'),
  );
  const longest = links.reduce((a, b) => (b.textContent.length > a.textContent.length ? b : a));
  const card = longest.closest('.group');
  // ModelChip is the span whose first child is the aria-hidden provider mark.
  const model = [...card.querySelectorAll('span.truncate')].find(
    (s) => s.previousElementSibling?.getAttribute('aria-hidden') === 'true',
  );
  const cs = getComputedStyle(longest);
  return {
    count: links.length,
    cardWidth: card.getBoundingClientRect().width,
    name: longest.textContent,
    nameLen: longest.textContent.length,
    titleAttr: longest.getAttribute('title'),
    lines: Math.round(longest.getBoundingClientRect().height / parseFloat(cs.lineHeight)),
    visibleName: longest.getBoundingClientRect().height,
    modelText: model?.textContent ?? null,
    modelClipped: model ? model.scrollWidth > model.clientWidth + 1 : null,
    tags: [...card.querySelectorAll('span')].filter((s) => s.className.includes('rounded-full') && s.className.includes('bg-nested')).length,
    overflow: card.textContent.match(/\+\d+/)?.[0] ?? null,
  };
});
console.log(`  card ${Math.round(cards.cardWidth)}px · title "${cards.name.slice(0, 44)}…" (${cards.nameLen} chars)`);
console.log(`  title lines=${cards.lines} title-attr=${cards.titleAttr ? 'yes' : 'no'}`);
console.log(`  model chip "${cards.modelText}" clipped=${cards.modelClipped}`);
console.log(`  tag chips on card: ${cards.tags} overflow=${cards.overflow}`);
check('  F4 long name gets two lines', cards.lines >= 2, `${cards.lines}`);
check('  F4 long name has a tooltip', cards.titleAttr !== null);
check('  F3 model chip is not clipped', cards.modelClipped === false);
check('  F7 tags render on the card', cards.tags > 0, `${cards.tags} chips`);
check('  F7 fourteen tags collapse rather than fill the card', cards.overflow !== null,
  `${cards.tags} shown, overflow ${cards.overflow}`);

// ─── F5 · the table ──────────────────────────────────────────────────────────
console.log('\n── F5 · wide table ──');
await page.getByRole('searchbox').or(page.getByLabel('Search records')).fill('');
await page.waitForTimeout(300);
await page.getByRole('radio', { name: 'Table' }).click();
await page.waitForSelector('table');
await page.waitForTimeout(300);
const f5 = await page.evaluate(() => {
  const table = document.querySelector('table');
  const scroller = table.closest('[class*="overflow-x-auto"]');
  const frame = scroller.parentElement;
  const fades = [...frame.children].filter((c) => c.className.includes('bg-gradient-to'));
  return {
    scrollWidth: scroller.scrollWidth,
    clientWidth: scroller.clientWidth,
    fades: fades.length,
    fadeSides: fades.map((f) => (f.className.includes('right-px') ? 'end' : 'start')),
    tabIndex: scroller.tabIndex,
  };
});
console.log(`  scroller ${f5.scrollWidth} / ${f5.clientWidth}  fades=[${f5.fadeSides}]  tabindex=${f5.tabIndex}`);
const overflows = f5.scrollWidth > f5.clientWidth + 1;
check('  overflowing table shows an edge cue', !overflows || f5.fades > 0);
check('  overflowing table is keyboard reachable', !overflows || f5.tabIndex === 0);

// ─── dark theme ──────────────────────────────────────────────────────────────
console.log('\n── dark theme ──');
const darkCtx = await browser.newContext({ viewport: { width: 1280, height: 900 }, colorScheme: 'dark' });
const dark = await darkCtx.newPage();
await dark.goto(`${APP}/register`, { waitUntil: 'networkidle' });
await dark.fill('#name', 'Dark');
await dark.fill('#email', `dark-${email}`);
await dark.fill('#password', 'correct horse ok');
await dark.click('button[type=submit]');
await dark.waitForURL('**/dashboard');
await dark.goto(`${APP}/foundations/form`, { waitUntil: 'networkidle' });
await dark.fill('#f-name', '');
await dark.focus('#f-name');
await dark.waitForTimeout(600);
const d = await dark.evaluate(() => {
  const cs = getComputedStyle(document.querySelector('#f-name'));
  const root = getComputedStyle(document.documentElement);
  const box = document.querySelector('input[type="checkbox"]');
  return {
    shadow: cs.boxShadow,
    dangerRing: root.getPropertyValue('--danger-ring').trim(),
    checkboxBorder: getComputedStyle(box).borderTopColor,
    checkboxBg: getComputedStyle(box).backgroundColor,
    checked: box.checked,
  };
});
console.log(`  invalid focus shadow: ${d.shadow}`);
console.log(`  --danger-ring: ${d.dangerRing}`);
console.log(`  checkbox (checked=${d.checked}) border=${d.checkboxBorder} bg=${d.checkboxBg}`);
check('  --danger-ring resolves in dark', d.dangerRing !== '');
check('  dark invalid halo is danger', norm(d.shadow).includes(norm(d.dangerRing)));

await browser.close();
console.log(`\n${fails === 0 ? 'all measurements pass' : `${fails} FAILURE(S)`}`);
process.exit(fails === 0 ? 0 : 1);
