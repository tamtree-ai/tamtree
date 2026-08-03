import { describe, expect, it } from 'vitest';

import { isKnowledgeBound, knowledgeSubtitle } from './knowledge-nodes';

const NAMES = new Map([
  ['kb-1', 'Support docs'],
  ['kb-2', 'Handbook'],
]);

describe('knowledgeSubtitle (P9.3)', () => {
  it('says what each KB-bound step does to the base it names', () => {
    // Verbs, not labels: the card's tile already says what kind of step it is,
    // and the question its second line answers is "on which base, doing what".
    expect(knowledgeSubtitle('tamtree.knowledge_search', 'kb-1', NAMES)).toBe(
      'searches Support docs',
    );
    expect(knowledgeSubtitle('tamtree.knowledge_upsert', 'kb-2', NAMES)).toBe(
      'indexes into Handbook',
    );
    // The P6.2 retrieve node binds the same way and belongs to the group.
    expect(knowledgeSubtitle('tamtree.retrieve', 'kb-1', NAMES)).toBe('searches Support docs');
  });

  it('leaves a step that names no knowledge base alone', () => {
    // `knowledge_chunk` splits text and never names a base — which is exactly
    // what lets it sit between two that do.
    expect(knowledgeSubtitle('tamtree.knowledge_chunk', 'kb-1', NAMES)).toBeNull();
    expect(knowledgeSubtitle('tamtree.code', 'kb-1', NAMES)).toBeNull();
    expect(isKnowledgeBound('tamtree.knowledge_chunk')).toBe(false);
    expect(isKnowledgeBound('tamtree.knowledge_upsert')).toBe(true);
  });

  it('falls back to nothing while the base is unchosen or unresolved', () => {
    // A canvas is read at a glance, so a line that flickers through "no
    // knowledge base" on every open, or reads over a stale name, costs more
    // than the category it replaced. The inspector says all three states out
    // loud instead — that is where someone configuring the step is looking.
    expect(knowledgeSubtitle('tamtree.knowledge_upsert', '', NAMES)).toBeNull();
    expect(knowledgeSubtitle('tamtree.knowledge_upsert', '   ', NAMES)).toBeNull();
    expect(knowledgeSubtitle('tamtree.knowledge_upsert', undefined, NAMES)).toBeNull();
    // Loading, or deleted — indistinguishable here and treated the same.
    expect(knowledgeSubtitle('tamtree.knowledge_upsert', 'kb-gone', NAMES)).toBeNull();
    expect(knowledgeSubtitle('tamtree.knowledge_upsert', 'kb-1', new Map())).toBeNull();
  });

  it('ignores a kb_id that is an expression rather than an id', () => {
    // An unresolved `{{ ... }}` is not a knowledge base, and rendering it as
    // one would put template syntax on the card.
    expect(knowledgeSubtitle('tamtree.knowledge_upsert', "{{ $json['kb'] }}", NAMES)).toBeNull();
  });
});
