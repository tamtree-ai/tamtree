/**
 * `tokens.css` is plain CSS — jsdom doesn't run Tailwind and can't resolve a
 * custom property that was never applied to a document, so these assert the
 * *source*, which is where the real failure modes live: a token defined in
 * light and forgotten in dark (the mock was light-only by scope cut; the
 * product is not), or a reduced-motion block that drifts from the token names
 * it is supposed to zero.
 */

import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';

// Resolved from the package root (vitest's cwd), not `import.meta.url` — under
// the jsdom environment that is an http:// URL, not a file one.
const read = (path: string) => readFileSync(resolve(process.cwd(), path), 'utf8');
const css = read('src/editor/tokens.css');
const indexCss = read('src/index.css');

const MOTION_DURATIONS = [
  '--motion-duration-micro',
  '--motion-duration-short',
  '--motion-duration-moderate',
  '--motion-duration-slow',
];

/** The declarations inside the first block matching `selector`. */
function block(source: string, selector: string): string {
  const start = source.indexOf(selector);
  expect(start, `no ${selector} block`).toBeGreaterThan(-1);
  const open = source.indexOf('{', start);
  let depth = 0;
  for (let i = open; i < source.length; i++) {
    if (source[i] === '{') depth++;
    if (source[i] === '}' && --depth === 0) return source.slice(open + 1, i);
  }
  throw new Error(`unterminated ${selector} block`);
}

describe('motion tokens', () => {
  it('defines all four durations and all three easings', () => {
    for (const token of MOTION_DURATIONS) expect(css).toContain(`${token}:`);
    for (const token of ['standard', 'enter', 'exit']) {
      expect(css).toMatch(new RegExp(`--motion-easing-${token}:\\s*cubic-bezier`));
    }
  });

  it('zeroes every duration under prefers-reduced-motion', () => {
    const reduced = block(css, '@media (prefers-reduced-motion: reduce)');
    for (const token of MOTION_DURATIONS) {
      expect(reduced, token).toMatch(new RegExp(`${token}:\\s*0ms`));
    }
  });

  /* `--duration-*` is not a Tailwind v4 theme namespace and silently produces
     no utility at all; `--transition-duration-*` is. Easy to "fix" wrongly. */
  it('maps the durations onto Tailwind through --transition-duration-*', () => {
    for (const token of MOTION_DURATIONS) {
      const name = token.replace('--motion-duration-', '');
      expect(indexCss).toContain(`--transition-duration-${name}: var(${token});`);
    }
  });

  /* `@theme inline` is what makes each utility emit `var(--motion-…)` rather
     than the resolved number — without it the reduced-motion block above
     zeroes variables nothing reads. */
  it('maps them from an inline theme block', () => {
    expect(indexCss).toMatch(/@theme inline\b/);
  });
});

describe('edge tokens', () => {
  it('defines colour and the three weights in the light root', () => {
    const root = block(css, ':root {');
    for (const token of ['--edge:', '--edge-done:', '--edge-w:', '--edge-w-done:', '--edge-w-hot:']) {
      expect(root, token).toContain(token);
    }
  });

  /* The two dark blocks (OS preference and the forced `data-theme`) must stay
     identical — the same copy-paste rule index.css states for every token it
     owns, and the same one that makes a forgotten dark value invisible until
     someone toggles the theme. */
  it('overrides both edge colours in both dark blocks, identically', () => {
    const media = block(css, "@media (prefers-color-scheme: dark)");
    const forced = block(css, ":root[data-theme='dark']");
    const declarations = (source: string) =>
      [...source.matchAll(/--edge(?:-done)?:\s*([^;]+);/g)].map((m) => m[0].trim());
    expect(declarations(media)).toHaveLength(2);
    expect(declarations(media)).toEqual(declarations(forced));
  });

  it('is exposed to Tailwind as a colour', () => {
    expect(indexCss).toContain('--color-edge: var(--edge);');
    expect(indexCss).toContain('--color-edge-done: var(--edge-done);');
  });
});
