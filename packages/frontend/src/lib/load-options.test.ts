import { afterEach, describe, expect, it, vi } from 'vitest';

import { loadOptionsMethod } from '../components/fields/paramFields';

import './load-options';

function mockFetch(body: unknown) {
  const spy = vi.fn(
    async () =>
      new Response(JSON.stringify(body), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
  );
  vi.stubGlobal('fetch', spy);
  return spy;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('load_options_method registry', () => {
  it('knowledge_bases offers each knowledge base by name', async () => {
    const ready = { status: 'active', backing: 'vector_store', document_count: 3, chunk_count: 30 };
    mockFetch({
      items: [
        { id: 'kb-1', name: 'Support docs', ...ready },
        // 5.3: one with nothing in it says so; a draft is not offered at all.
        { id: 'kb-2', name: 'Policies', ...ready, document_count: 0, chunk_count: 0 },
        { id: 'kb-3', name: 'Half set up', ...ready, status: 'draft' },
      ],
    });

    const loader = loadOptionsMethod('knowledge_bases');
    expect(loader).toBeDefined();
    await expect(loader!()).resolves.toEqual([
      { value: 'kb-1', label: 'Support docs' },
      { value: 'kb-2', label: 'Policies — no documents yet' },
    ]);
  });

  it('guardrail_detectors offers plain-language names, not slugs', async () => {
    mockFetch({ items: [{ detector: 'pii' }, { detector: 'injection' }] });

    const options = await loadOptionsMethod('guardrail_detectors')!();

    expect(options.map((option) => option.value)).toEqual(['pii', 'injection']);
    // The slug is what the node stores; the label is what an author reads.
    expect(options[0].label).toBe('Hide personal data');
    expect(options[0].label).not.toBe('pii');
  });

  it("a plugin's own detector appears, labelled by its slug", async () => {
    // This is why the param is dynamic rather than a static option list: an
    // installed plugin's check has to show up with no frontend change, and
    // degrade to something readable rather than vanishing.
    mockFetch({ items: [{ detector: 'vendor_secret_scanner' }] });

    const options = await loadOptionsMethod('guardrail_detectors')!();

    expect(options).toEqual([
      { value: 'vendor_secret_scanner', label: 'vendor_secret_scanner' },
    ]);
  });

  it('an unknown method still resolves to undefined', async () => {
    // A manifest naming a loader this bundle does not have degrades to an empty
    // select rather than throwing — which is what makes the registry additive.
    expect(loadOptionsMethod('no_such_loader')).toBeUndefined();
    expect(loadOptionsMethod(null)).toBeUndefined();
    expect(loadOptionsMethod(undefined)).toBeUndefined();
  });
});
