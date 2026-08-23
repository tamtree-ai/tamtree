/**
 * The two banner states of `/runs/:id`, measured against the design.
 *
 * Written for `08-visual-parity-audit.md` §I (planning repo,
 * `changes/2026-08-19-run-detail-parity/`). Nothing here is a regression test —
 * it reads `getComputedStyle` off the running page and prints it, because every
 * finding in §I was a number no unit test could see: a heading rendering 14px
 * because `text-base` is remapped, a banner 44px below the hero because a
 * component carried `mt-6` into a `gap-5` flex column.
 *
 *   FAILED_RUN=<a failed run with error.node_id> npx playwright test run-banner-parity
 *
 * The parked run is created here (the shipped `examples/approval-gate.flow.json`,
 * as `approval-gate.spec.ts` does it) because a gate answered by an earlier
 * verification is no longer parked.
 */

import { readFileSync } from 'node:fs';
import { expect, type Page, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOT_DIR = process.env.SHOT_DIR ?? '/tmp/banner-parity';
const FAILED_RUN = process.env.FAILED_RUN ?? '';

const DEFINITION = JSON.parse(
  readFileSync(new URL('../examples/approval-gate.flow.json', import.meta.url), 'utf8'),
);
const STUDIO = { 'X-Tamtree-Client': 'studio' };

async function login(page: Page): Promise<void> {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

async function parkedRun(page: Page): Promise<string> {
  const created = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `banner parity ${Date.now()}`, definition: DEFINITION },
  });
  expect(created.status(), await created.text()).toBe(201);
  const flowId = (await created.json()).id;
  const run = await page.request.post(`/api/flows/${flowId}/test-run`, { headers: STUDIO, data: {} });
  expect(run.status(), await run.text()).toBe(202);
  return (await run.json()).id;
}

/** Runs in the page. The banner, the strip, and where each sits in the stack. */
function measure() {
  const rect = (e: Element | null) => {
    if (!e) return null;
    const r = e.getBoundingClientRect();
    return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height) };
  };
  const css = (e: Element | null) => {
    if (!e) return null;
    const s = getComputedStyle(e);
    return {
      pad: `${s.paddingTop} ${s.paddingRight} ${s.paddingBottom} ${s.paddingLeft}`.replace(/px/g, ''),
      border: `${s.borderTopWidth} ${s.borderTopColor}`,
      radius: s.borderTopLeftRadius,
      bg: s.backgroundColor,
    };
  };
  const font = (e: Element | null) => {
    if (!e) return null;
    const s = getComputedStyle(e);
    return { size: s.fontSize, weight: s.fontWeight, color: s.color, family: s.fontFamily.split(',')[0] };
  };

  const wrapper = document.querySelector('[class*="max-w-[1320px]"]');
  const kids = wrapper ? Array.from(wrapper.children) : [];
  /* The failure banner is a wrapper child; the approval banner is one level in,
     inside the `bannerRef` div — so match the *child that contains* it. */
  const inner =
    document.querySelector('[data-testid="run-failure-banner"]') ??
    document.querySelector('.bg-warn-soft[class*="border-warn-ink"]');
  const banner = kids.find((k) => k === inner || k.contains(inner)) ?? null;
  const strip = kids.find((k) => k.className.includes('grid')) ?? null;

  /* The stack's own rhythm: top-to-top of consecutive children, which is the
     only way to see a `mt-6` that adds to a container's gap. */
  const order = kids.map((k, i) => {
    const r = k.getBoundingClientRect();
    const prev = i > 0 ? kids[i - 1].getBoundingClientRect() : null;
    return {
      i,
      tag: k.tagName.toLowerCase(),
      is:
        k === banner ? 'BANNER' : k === strip ? 'STAT STRIP' : (k.querySelector('h2,h3')?.textContent ?? '').trim().slice(0, 28),
      y: Math.round(r.y),
      gapAbove: prev ? Math.round(r.y - (prev.y + prev.height)) : null,
    };
  });

  const h2 = inner?.querySelector('h2') ?? null;
  const lead = h2?.nextElementSibling ?? null;
  const ident = inner?.querySelector('p[class*="font-mono"]') ?? null;
  const acts = inner?.querySelector('a[class*="h-\\[34px\\]"], button[class*="h-\\[34px\\]"]') ?? null;

  /* The four stat values: `StatTile` puts the number second in the tile. */
  const tiles = strip
    ? Array.from(strip.children).map((tile) => {
        const label = tile.querySelector('span')?.textContent?.trim();
        const value = tile.children[1] as Element | undefined;
        return { label, value: value?.textContent?.trim(), color: value ? getComputedStyle(value).color : null };
      })
    : [];

  return {
    order,
    banner: { rect: rect(inner), ...css(inner) },
    h2: { text: h2?.textContent?.trim().slice(0, 40), ...font(h2) },
    lead: { ...font(lead) },
    ident: { text: ident?.textContent?.trim().slice(0, 70), ...font(ident) },
    action: { text: acts?.textContent?.trim(), rect: rect(acts) },
    /* The design right-aligns `.acts` inside the banner. Measured off the
       *cluster*, not one button: the last child's right edge against the
       banner's own padding box. */
    actsInset:
      inner && acts?.parentElement
        ? Math.round(
            inner.getBoundingClientRect().right - acts.parentElement.getBoundingClientRect().right,
          )
        : null,
    tiles,
  };
}

async function shoot(page: Page, runId: string, name: string) {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto(`/runs/${runId}`);
  await page.waitForTimeout(2500);
  const data = await page.evaluate(measure);
  await page.screenshot({ path: `${SHOT_DIR}/${name}.png` });
  console.log(`\n===== ${name} (${runId}) =====`);
  console.log(JSON.stringify(data, null, 2));
  return data;
}

test('the failed run: banner above the strip, red tiles, the action top-right', async ({ page }) => {
  test.skip(!FAILED_RUN, 'set FAILED_RUN to a failed run id');
  await login(page);
  const d = await shoot(page, FAILED_RUN, 'failed');
  const banner = d.order.find((o) => o.is === 'BANNER');
  const strip = d.order.find((o) => o.is === 'STAT STRIP');
  expect(banner, 'a failure banner is on the page').toBeTruthy();
  expect(banner!.i, 'the banner comes before the stat strip').toBeLessThan(strip!.i);
});

test('the parked run: the ask above the strip, amber on Result alone', async ({ page }) => {
  await login(page);
  const runId = await parkedRun(page);
  await page.goto(`/runs/${runId}`);
  await expect(page.getByRole('heading', { name: /^Refund 240 to ada@example\.com\?$/ })).toBeVisible({
    timeout: 30_000,
  });
  const d = await shoot(page, runId, 'parked');
  const banner = d.order.find((o) => o.is === 'BANNER');
  const strip = d.order.find((o) => o.is === 'STAT STRIP');
  expect(banner!.i).toBeLessThan(strip!.i);
});
