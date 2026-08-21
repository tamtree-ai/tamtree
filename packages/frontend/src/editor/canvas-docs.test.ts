import { describe, expect, it } from 'vitest';

import {
  buildRegistry,
  dirtyDocs,
  docsSnapshot,
  markSaved,
  withDocEdit,
  EMPTY_REGISTRY,
  type DocRegistry,
} from './canvas-docs';
import type { FlowDefinition } from './types';

function definition(marker: string): FlowDefinition {
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes: [{ id: 'a', type: 'tamtree.set', position: [0, 0], params: { marker } }],
    connections: [],
    nodes_in_order: ['a'],
  } as unknown as FlowDefinition;
}

const parent = definition('parent');
const child = definition('child');

const seed = (): DocRegistry =>
  buildRegistry(
    [
      { flowId: 'flow-1', definition: parent, open: true },
      { flowId: 'child-1', definition: child, open: true },
    ],
    EMPTY_REGISTRY,
  );

describe('buildRegistry', () => {
  it('seeds a document per source, clean', () => {
    const registry = seed();
    expect([...registry.keys()].sort()).toEqual(['child-1', 'flow-1']);
    expect(registry.get('child-1')).toEqual({
      flowId: 'child-1',
      definition: child,
      dirty: false,
    });
  });

  it('skips a source whose definition is still loading', () => {
    const registry = buildRegistry(
      [{ flowId: 'child-1', definition: undefined, open: true }],
      EMPTY_REGISTRY,
    );
    // Not an empty draft — no entry at all, so nothing can be edited into a
    // document the canvas has not actually got yet.
    expect(registry.size).toBe(0);
  });

  it('keeps the same objects — and the same registry — when nothing changed', () => {
    /* Load-bearing. The `useQueries` `combine` in FlowCanvas exists so a raw
       result array cannot make every dependent memo rebuild forever; a registry
       that minted fresh objects would throw that away one layer up. */
    const first = seed();
    const second = buildRegistry(
      [
        { flowId: 'flow-1', definition: parent, open: true },
        { flowId: 'child-1', definition: child, open: true },
      ],
      first,
    );
    expect(second).toBe(first);
  });

  it('does not let a refetch overwrite edits the canvas has made', () => {
    const edited = withDocEdit(seed(), 'child-1', definition('child-edited'));
    const rebuilt = buildRegistry(
      [
        { flowId: 'flow-1', definition: parent, open: true },
        // The server's copy comes back around; the canvas's draft must stand.
        { flowId: 'child-1', definition: child, open: true },
      ],
      edited,
    );
    expect(rebuilt.get('child-1')!.definition).toEqual(definition('child-edited'));
    expect(rebuilt.get('child-1')!.dirty).toBe(true);
  });

  it('evicts a clean document once its frame closes', () => {
    const rebuilt = buildRegistry([{ flowId: 'flow-1', definition: parent, open: true }], seed());
    expect(rebuilt.has('child-1')).toBe(false);
  });

  it('keeps a dirty document through its frame closing', () => {
    /* Collapsing is a *view* action — `subflow-expansion.ts` is explicit that
       expansion is a view preference, not a property of the workflow — so it
       must never throw away edits. */
    const edited = withDocEdit(seed(), 'child-1', definition('child-edited'));
    const collapsed = buildRegistry(
      [{ flowId: 'flow-1', definition: parent, open: true }],
      edited,
    );
    expect(collapsed.get('child-1')!.definition).toEqual(definition('child-edited'));
    expect(collapsed.get('child-1')!.dirty).toBe(true);
  });
});

describe('editing and saving', () => {
  it('marks only the edited document dirty, and leaves the others by reference', () => {
    const registry = seed();
    const edited = withDocEdit(registry, 'child-1', definition('child-edited'));
    expect(edited.get('child-1')!.dirty).toBe(true);
    // The untouched document keeps its object, which is what makes the history
    // snapshot a shallow map of references rather than a copy of the canvas.
    expect(edited.get('flow-1')).toBe(registry.get('flow-1'));
  });

  it('is a no-op when the definition is the one already held', () => {
    const registry = seed();
    expect(withDocEdit(registry, 'child-1', child)).toBe(registry);
  });

  it('lists what one Save press has to persist', () => {
    const edited = withDocEdit(
      withDocEdit(seed(), 'child-1', definition('child-edited')),
      'flow-1',
      definition('parent-edited'),
    );
    expect(dirtyDocs(edited).map((doc) => doc.flowId).sort()).toEqual(['child-1', 'flow-1']);
  });

  it('clears dirty only on the documents that actually saved', () => {
    /* A partial failure has to leave exactly the unsaved ones marked, rather
       than declaring the whole canvas clean. */
    const edited = withDocEdit(
      withDocEdit(seed(), 'child-1', definition('child-edited')),
      'flow-1',
      definition('parent-edited'),
    );
    const after = markSaved(edited, ['flow-1']);
    expect(after.get('flow-1')!.dirty).toBe(false);
    expect(after.get('child-1')!.dirty).toBe(true);
    expect(dirtyDocs(after).map((doc) => doc.flowId)).toEqual(['child-1']);
  });

  it('returns the same registry when there was nothing to mark saved', () => {
    const registry = seed();
    expect(markSaved(registry, ['flow-1'])).toBe(registry);
  });

  it('hands the undo stack the definitions, keyed by flow', () => {
    expect(docsSnapshot(seed())).toEqual({ 'flow-1': parent, 'child-1': child });
    // By reference, so the snapshot stays shallow.
    expect(docsSnapshot(seed())['flow-1']).toBe(parent);
  });
});
