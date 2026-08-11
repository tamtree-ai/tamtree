/**
 * The foundations page must not reach production.
 *
 * It is a design-system reference, not product surface: it ships specimen copy,
 * invented agent names and a full palette dump. The guard is a static
 * `import.meta.env.DEV` in both App.tsx and AppShell.tsx, which Vite replaces
 * with a literal `false` at build time so Rollup can drop the subtree.
 *
 * That is the theory. This asserts it, because a tree-shake nobody checked is a
 * tree-shake that did not happen — and the failure is silent: the page simply
 * rides along in the bundle, reachable by anyone who guesses the URL.
 */

import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { describe, expect, it } from 'vitest';

const ROOT = process.cwd();
const DIST = resolve(ROOT, 'dist/assets');

/** A string that appears only on the foundations page. */
const FINGERPRINT = 'instrument-panel calm';

describe('foundations page is dev-only', () => {
  it('guards both the route and the nav link with a static DEV check', () => {
    const app = readFileSync(resolve(ROOT, 'src/App.tsx'), 'utf8');
    const shell = readFileSync(resolve(ROOT, 'src/layouts/AppShell.tsx'), 'utf8');
    // Static, not a variable: `const dev = import.meta.env.DEV` defeats the
    // substitution and the subtree survives into the bundle.
    expect(app).toMatch(/\{import\.meta\.env\.DEV && \(?\s*<Route path="\/foundations"/);
    expect(shell).toMatch(/\{import\.meta\.env\.DEV && \(?\s*<SidebarLink item=\{\{ to: '\/foundations'/);
  });

  it('leaves no trace in a production build', () => {
    // Reuse an existing dist/ when there is one so the common case is fast;
    // build on demand otherwise.
    if (!existsSync(DIST)) {
      execFileSync('npx', ['vite', 'build'], { cwd: ROOT, stdio: 'ignore' });
    }
    const bundles = readdirSync(DIST).filter((f) => f.endsWith('.js') || f.endsWith('.css'));
    expect(bundles.length, 'no production bundle to check').toBeGreaterThan(0);

    const offenders = bundles.filter((f) =>
      readFileSync(join(DIST, f), 'utf8').includes(FINGERPRINT),
    );
    expect(offenders, 'foundations page shipped to production').toEqual([]);
  });
});
