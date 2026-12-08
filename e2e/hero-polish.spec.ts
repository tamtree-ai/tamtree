/**
 * run-detail-usefulness, hero polish: the eyebrow spans the hero above the
 * action cluster (so a run's facts stop wrapping beside four buttons), and a
 * `MetaBar` that does wrap never starts a line with a `·`.
 */
import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const TURN = process.env.N_TURN ?? '01a1d9b6-d607-71da-89ae-f579d986d464';
const SHOTS = process.env.SHOT_DIR ?? 'test-results';

/** Every visible separator in the hero's eyebrow, and whether the fact after it
 *  starts a new line — a visible `·` there is the stray this fixes. */
async function strays(page: Page) {
  return page.evaluate(() =>
    Array.from(document.querySelectorAll<HTMLElement>('header [data-sep]'))
      .filter((sep) => getComputedStyle(sep).visibility === 'visible')
      .filter((sep) => {
        const fact = sep.parentElement!;
        const next = fact.nextElementSibling as HTMLElement | null;
        return !!next && next.getBoundingClientRect().top >= fact.getBoundingClientRect().bottom;
      }).length,
  );
}

async function toTop(page: Page) {
  await page.evaluate(() =>
    document.querySelectorAll('*').forEach((el) => {
      if (el.scrollTop > 0) el.scrollTop = 0;
    }),
  );
  await page.waitForTimeout(500);
}

/** The hero's box and its title row's, for the condensed bar's height. */
async function bar(page: Page) {
  return page.evaluate(() => {
    const header = document.querySelector('header:has(h1)')!.getBoundingClientRect();
    const title = document.querySelector('header h1')!.parentElement!.getBoundingClientRect();
    return { height: Math.round(header.height), titleTop: Math.round(title.top - header.top) };
  });
}

async function eyebrowLines(page: Page) {
  // The run's own eyebrow row (the trust badge nests a MetaBar of its own),
  // counted the way MetaBar decides a wrap: a fact starting below the bottom
  // of the one before it. Raw tops differ by a pixel or two between a badge
  // and plain text on the same line.
  return page.evaluate(() => {
    const started = Array.from(document.querySelectorAll<HTMLElement>('header span')).find((s) =>
      s.textContent?.startsWith('Started by'),
    );
    const row = started?.parentElement;
    if (!row) return 0;
    const facts = Array.from(row.children) as HTMLElement[];
    let lines = facts.length ? 1 : 0;
    facts.forEach((fact, i) => {
      const prev = facts[i - 1];
      if (prev && fact.getBoundingClientRect().top >= prev.getBoundingClientRect().bottom) lines += 1;
    });
    return lines;
  });
}

test('the eyebrow spans the hero and never leads a line with a separator', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  await page.goto(`/runs/${TURN}`);
  await expect(page.getByText(/steps? ran in/).first()).toBeVisible({ timeout: 30_000 });
  await toTop(page);
  console.log('rest |', JSON.stringify(await bar(page)));
  expect(await eyebrowLines(page)).toBe(1);
  expect(await strays(page)).toBe(0);
  await page.screenshot({ path: `${SHOTS}/37-hero-eyebrow-wide.png`, clip: { x: 0, y: 0, width: 1440, height: 420 } });

  // Narrow enough that the eyebrow itself has to wrap.
  await page.setViewportSize({ width: 760, height: 900 });
  await toTop(page);
  expect(await eyebrowLines(page)).toBeGreaterThan(1);
  expect(await strays(page)).toBe(0);
  await page.screenshot({ path: `${SHOTS}/38-hero-eyebrow-narrow.png`, clip: { x: 0, y: 0, width: 760, height: 520 } });

  // Condensed: the eyebrow folds away and the bar is title + cluster as before.
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.evaluate(() => {
    const main = document.querySelector('main');
    if (main) main.scrollTop = 900;
  });
  await page.waitForTimeout(600);
  console.log('condensed |', JSON.stringify(await bar(page)));
  await page.screenshot({ path: `${SHOTS}/39-hero-condensed.png`, clip: { x: 0, y: 0, width: 1440, height: 200 } });
});
