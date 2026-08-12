/**
 * The foundations pages must not reach production.
 *
 * They are design-system references, not product surface: they ship specimen
 * copy, invented agent names, a full palette dump and 237 fixture records. The
 * guard is a static `import.meta.env.DEV` in both App.tsx and AppShell.tsx,
 * which Vite replaces with a literal `false` at build time so Rollup can drop
 * the subtree.
 *
 * That is the theory. This asserts it, because a tree-shake nobody checked is a
 * tree-shake that did not happen — and the failure is silent: the page simply
 * rides along in the bundle, reachable by anyone who guesses the URL.
 *
 * **Adding a page here means adding its fingerprint below.** The check can only
 * see strings it has been given, so a new page with no entry is a new page with
 * no guard — and it would ship green.
 */

import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { describe, expect, it } from 'vitest';

const ROOT = process.cwd();
const DIST = resolve(ROOT, 'dist/assets');

/**
 * A string that appears only on the named page, and nowhere in shipped code.
 * Keep these odd enough that nobody writes one by accident in a product page.
 */
const FINGERPRINTS: Record<string, string> = {
  '/foundations': 'instrument-panel calm',
  '/foundations/list': 'deliberately hostile fixture data',
  '/foundations/form': 'one field of every kind',
};

/** Every dev-only route, and the source that must guard each one. */
const ROUTES = Object.keys(FINGERPRINTS);

describe('foundations pages are dev-only', () => {
  const app = readFileSync(resolve(ROOT, 'src/App.tsx'), 'utf8');
  const shell = readFileSync(resolve(ROOT, 'src/layouts/AppShell.tsx'), 'utf8');

  it.each(ROUTES)('guards the %s route with a static DEV check', (route) => {
    // Static, not a variable: `const dev = import.meta.env.DEV` defeats the
    // substitution and the subtree survives into the bundle.
    const path = route.replace(/\//g, '\\/');
    expect(app).toMatch(
      new RegExp(`\\{import\\.meta\\.env\\.DEV && \\(?\\s*<Route path="${path}"`),
    );
  });

  it.each(ROUTES)('guards the %s nav link with a static DEV check', (route) => {
    const path = route.replace(/\//g, '\\/');
    // Whitespace-tolerant on purpose: this pins the *guard* and the route it
    // wraps, not the formatter's line breaks. Adding an `excludes` array to a
    // link should not be able to fail a tree-shaking test.
    expect(shell).toMatch(
      new RegExp(
        `\\{import\\.meta\\.env\\.DEV && \\(?\\s*<SidebarLink\\s+item=\\{\\{\\s*to: '${path}'`,
      ),
    );
  });

  it('fingerprints every dev-only page it guards', () => {
    // Guards without a fingerprint prove nothing about the bundle; the two
    // lists exist to be checked against each other, so check them.
    for (const [route, fingerprint] of Object.entries(FINGERPRINTS)) {
      expect(fingerprint, `${route} has no fingerprint`).toBeTruthy();
    }
    expect(Object.keys(FINGERPRINTS)).toEqual(ROUTES);
  });

  it('leaves no trace in a production build', () => {
    // Reuse an existing dist/ when there is one so the common case is fast;
    // build on demand otherwise.
    if (!existsSync(DIST)) {
      // NODE_ENV must be forced. Vitest sets it to `test`, Vite reads that as
      // the user's intent and leaves `isProduction` false, and the on-demand
      // build then emits a *dev* bundle in which every dev-only page is
      // present — a false leak that fails this test whenever dist/ happens to
      // be absent. The check was silently order-dependent on a stale dist/
      // built by some earlier `pnpm build`.
      execFileSync('npx', ['vite', 'build'], {
        cwd: ROOT,
        stdio: 'ignore',
        env: { ...process.env, NODE_ENV: 'production' },
      });
    }
    const bundles = readdirSync(DIST).filter((f) => f.endsWith('.js') || f.endsWith('.css'));
    expect(bundles.length, 'no production bundle to check').toBeGreaterThan(0);

    const contents = bundles.map((f) => ({
      file: f,
      text: readFileSync(join(DIST, f), 'utf8'),
    }));

    const offenders = Object.entries(FINGERPRINTS).flatMap(([route, fingerprint]) =>
      contents.filter((b) => b.text.includes(fingerprint)).map((b) => `${route} in ${b.file}`),
    );
    expect(offenders, 'a dev-only page shipped to production').toEqual([]);
  });
});
