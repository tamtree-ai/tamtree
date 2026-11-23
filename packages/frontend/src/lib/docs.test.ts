/**
 * `docsUrl` builds links into the docs site (docs.tamtree.io).
 *
 * The check that every `docs` slug in the app is a real page moved to the
 * docs repo (tamtree-ai/tamtree-docs, `make check-app-links`) when the docs
 * left this repo. Its CI checks out this repo's main, so a renamed or deleted
 * page, or a new slug that names no page, fails there.
 */

import { describe, expect, it } from 'vitest';

import { docsUrl } from './docs';

describe('docsUrl', () => {
  it('builds a directory URL, because use_directory_urls is on', () => {
    expect(docsUrl('user-guide/agents-and-ai/tools-and-mcp')).toMatch(/\/user-guide\/agents-and-ai\/tools-and-mcp\/$/);
  });
});
