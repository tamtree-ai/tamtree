/**
 * The foundations page must not misreport the system it documents.
 *
 * Its type table prints a spec ("16px · 580") next to a sample rendered with a
 * Tailwind class (`text-lg`). Those are two independent statements of the same
 * fact, and they drift: the v3.0 sweep moved `text-lg` from 18px to 16px and
 * the printed label kept saying 18px, so the reference page was quietly
 * teaching a step that no longer exists.
 *
 * This ties the label to the token. Both are read from source, so a future
 * change to either has to change both.
 */

import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';

const read = (path: string) => readFileSync(resolve(process.cwd(), path), 'utf8');

/** `--text-lg: var(--t-lead);` plus `--t-lead: 16px;` → text-lg is 16px. */
function scaleFromTokens(): Record<string, number> {
  const css = read('src/index.css');
  const steps = Object.fromEntries(
    [...css.matchAll(/^\s*(--t-[a-z]+):\s*(\d+)px;/gm)].map((m) => [m[1], Number(m[2])]),
  );
  const utilities: Record<string, number> = {};
  for (const [, name, token] of css.matchAll(/^\s*--text-([a-z0-9]+):\s*var\((--t-[a-z]+)\);/gm)) {
    if (steps[token] !== undefined) utilities[`text-${name}`] = steps[token];
  }
  return utilities;
}

describe('foundations type specimens', () => {
  const scale = scaleFromTokens();
  const source = read('src/pages/foundations/sections/TypeSection.tsx');
  const rows = [...source.matchAll(/\{ spec: '([^']*)'.*?cls: '([^']*)'/g)].map((m) => ({
    spec: m[1],
    cls: m[2],
  }));

  it('reads the six steps out of index.css', () => {
    expect(Object.keys(scale).sort()).toEqual(
      ['text-2xl', 'text-base', 'text-lg', 'text-sm', 'text-xl', 'text-xs'].sort(),
    );
  });

  it('has specimens to check', () => {
    expect(rows.length).toBeGreaterThan(5);
  });

  it('prints a size that matches the class it renders with', () => {
    const wrong: string[] = [];
    for (const { spec, cls } of rows) {
      const claimed = /^(\d+)px/.exec(spec);
      const utility = cls.split(/\s+/).find((c) => c in scale);
      if (!claimed || !utility) continue;
      if (Number(claimed[1]) !== scale[utility]) {
        wrong.push(`"${spec}" rendered with ${utility} (${scale[utility]}px)`);
      }
    }
    expect(wrong, 'specimen label disagrees with its own class').toEqual([]);
  });
});
