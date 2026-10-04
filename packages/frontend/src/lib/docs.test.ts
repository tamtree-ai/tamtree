/**
 * Every `docs` slug in the app points at a documentation page that exists.
 *
 * `PageHeader`'s "Learn more" is the first thing in this product that links out
 * on *every* page, which changes what a broken link costs: one dead URL is now
 * on twenty-eight screens. The slugs are also the kind of string nothing else
 * checks — they are not imports, not routes, and not typed beyond `string`, so
 * a renamed or deleted `.md` file breaks them silently and the only symptom is
 * a 404 nobody clicks through to find.
 *
 * The docs live in the same repo two directories up, so this is a file-exists
 * check rather than a network one: no server to start, and it fails on the
 * commit that renames the page rather than whenever someone next clicks.
 *
 * It reads the slugs out of source for the same reason `page-conformance` does
 * — a hand-maintained list of "slugs we use" is a list that goes stale, and a
 * page added with a slug nobody registered would ship green.
 */

import { existsSync } from 'node:fs';
import { globSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';

import { docsUrl } from './docs';

const DOCS_DIR = resolve(process.cwd(), '../../docs');

/** `docs="user-guide/workflows"` in JSX and `docs: 'developer-guide/connect/api'` in an object literal. */
const SLUG = /\bdocs(?:=|:\s*)["'{]?["']([^"']+)["']/g;

function usedSlugs(): { slug: string; file: string }[] {
  const found: { slug: string; file: string }[] = [];
  for (const file of globSync('src/**/*.tsx')) {
    const src = readFileSync(file, 'utf8');
    for (const [, slug] of src.matchAll(SLUG)) found.push({ slug, file });
  }
  return found;
}

describe('docs slugs', () => {
  it('finds the slugs at all', () => {
    // A regex that silently matches nothing would make every assertion below
    // vacuously true — the failure mode this whole file exists to avoid.
    expect(usedSlugs().length).toBeGreaterThan(20);
  });

  it.each(usedSlugs())('$slug is a real page ($file)', ({ slug }) => {
    // MkDocs serves a directory or a file: `package` is `package/index.md`.
    const asFile = join(DOCS_DIR, `${slug}.md`);
    const asIndex = join(DOCS_DIR, slug, 'index.md');
    expect(existsSync(asFile) || existsSync(asIndex)).toBe(true);
  });

  it('builds a directory URL, because use_directory_urls is on', () => {
    expect(docsUrl('user-guide/agents-and-ai/tools-and-mcp')).toMatch(/\/user-guide\/agents-and-ai\/tools-and-mcp\/$/);
  });
});
