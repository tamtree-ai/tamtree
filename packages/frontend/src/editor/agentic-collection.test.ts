import { describe, expect, it } from 'vitest';

import {
  AGENTIC_CHAPTERS,
  AGENTIC_MEMBERS,
  agenticChapter,
  agenticSections,
  isAgentic,
} from './agentic-collection';

const manifest = (name: string) => ({ name });

describe('the Agentic AI collection', () => {
  /* It is a collection precisely because no category holds it: if every member
     shared one, the tab would be redundant with the category tab beside it. */
  it('spans more than one category by construction', () => {
    expect(Object.keys(AGENTIC_MEMBERS).length).toBeGreaterThan(4);
    expect(new Set(Object.values(AGENTIC_MEMBERS)).size).toBe(AGENTIC_CHAPTERS.length);
  });

  it('answers membership and chapter for a type name', () => {
    expect(isAgentic('tamtree.agent_step')).toBe(true);
    expect(isAgentic('tamtree.set')).toBe(false);
    expect(agenticChapter('tamtree.retrieve')).toBe('Grounding');
    expect(agenticChapter('tamtree.set')).toBeUndefined();
  });

  it('groups into chapters in narrative order', () => {
    const sections = agenticSections(Object.keys(AGENTIC_MEMBERS).map(manifest));
    expect(sections.map(([chapter]) => chapter)).toEqual([...AGENTIC_CHAPTERS]);
    expect(sections[0][1].map((m) => m.name)).toEqual([
      'tamtree.agent',
      'tamtree.agent_step',
      'tamtree.crew',
    ]);
  });

  /* The manifests decide what is real, not this list. A workspace without the
     AI plugin gets a shorter collection, not a broken one. */
  it('skips members with no registered manifest', () => {
    const sections = agenticSections([manifest('tamtree.agent'), manifest('tamtree.check')]);
    expect(sections.flatMap(([, items]) => items.map((i) => i.name))).toEqual([
      'tamtree.agent',
      'tamtree.check',
    ]);
  });

  it('drops a chapter left with no members rather than rendering an empty heading', () => {
    const sections = agenticSections([manifest('tamtree.agent')]);
    expect(sections.map(([chapter]) => chapter)).toEqual(['Agents']);
  });

  it('is empty, not broken, when nothing resolves', () => {
    expect(agenticSections([])).toEqual([]);
    expect(agenticSections([manifest('tamtree.set')])).toEqual([]);
  });
});
