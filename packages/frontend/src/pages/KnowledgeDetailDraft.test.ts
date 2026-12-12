/** Knowledge indexing 4.8: the name and description join the page's draft. */

import { describe, expect, it } from 'vitest';

import type { KnowledgeBase } from '../lib/knowledge';
import { dirtySections, draftFromKb, draftIsValid, patchFromDraft } from './KnowledgeDetailPage';

const kb = {
  id: 'kb-1',
  name: 'Handbook',
  description: 'Policies',
  retriever_mode: 'hybrid',
  retriever_top_k: 5,
  retriever_min_score: null,
  retriever_hybrid_alpha: null,
  retriever_neighbor_radius: 0,
  retriever_filters: {},
  rerank_profile: '',
  rerank_top_n: null,
  distance_metric: 'cosine',
  chunk_strategy: 'auto',
  chunk_target_tokens: 800,
  chunk_overlap_pct: 15,
  embed_profile: '',
  backing: 'vector_store',
  vector_store: 'memory',
  vector_store_connection_id: 'c1',
  sync_frequency: 'manual',
  prep: {},
  restricted: false,
} as unknown as KnowledgeBase;

describe('the knowledge base page draft (4.8)', () => {
  it('sends only a changed name and description, trimmed', () => {
    const draft = { ...draftFromKb(kb), name: ' Staff handbook ', description: 'HR policies ' };
    expect(patchFromDraft(kb, draft)).toEqual({
      name: 'Staff handbook',
      description: 'HR policies',
    });
    expect(dirtySections(kb, draft)).toContain('About');
    expect(patchFromDraft(kb, draftFromKb(kb))).toEqual({});
  });

  it('refuses to save without a name', () => {
    expect(draftIsValid({ ...draftFromKb(kb), name: '  ' })).toBe(false);
    expect(draftIsValid(draftFromKb(kb))).toBe(true);
  });
});
