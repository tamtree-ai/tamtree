/**
 * The one place this app names its documentation site.
 *
 * The base used to be a bare literal in two files — `AppShell.tsx`'s Help
 * button and `FlowEditorPage.tsx`'s overflow item — both pointing at
 * `tamtree.dev/docs`, which is a domain nobody owns (`README.md`'s own
 * domain-availability table: "RDAP 404", "available") and which `mkdocs.yml`
 * has no `site_url` for. Every one of those links 404s. With `PageHeader` now
 * carrying a "Learn more" on every page, that stopped being survivable.
 *
 * The docs are hosted at `https://docs.tamtree.io/` (decided 2026-11-16), which
 * is the production default. In dev the default is `mkdocs serve` on
 * `127.0.0.1:8001` (`make serve` in the tamtree-docs repo). `VITE_DOCS_BASE` overrides it, which is how a
 * deployed instance points at a hosted copy without a code change — and when
 * the domain is registered, that value is all that has to be set.
 *
 * Where an exact, checkable repo path serves better than any URL — an operator
 * on an air-gapped instance, or reading a fork — prefer the path.
 * `ExtensionsPage.tsx`'s Develop tab does, and should keep doing so.
 */
export const DOCS_BASE: string =
  import.meta.env.VITE_DOCS_BASE ??
  (import.meta.env.PROD ? 'https://docs.tamtree.io' : 'http://127.0.0.1:8001');

/**
 * The docs page for one topic.
 *
 * `slug` is the MkDocs page path without its `.md` — `agents`, `extend/mcp`,
 * `package/templates` — and the trailing slash is `use_directory_urls`, which
 * is on by default and is why the served URL is `/agents/` and not `/agents`.
 * Every slug passed anywhere in this app resolves to a file under `docs/`;
 * `docs-slugs.test.ts` is what keeps that true.
 */
export function docsUrl(slug: string): string {
  return `${DOCS_BASE}/${slug}/`;
}
