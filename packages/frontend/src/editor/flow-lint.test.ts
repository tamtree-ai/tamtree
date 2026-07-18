import { describe, expect, it } from 'vitest';

import { CREW_LINT_COPY, crewLint, type LintNode } from './flow-lint';

/* Ported from the pytest crew matrix (test_graph.py) — the two must agree, so
 * these cases mirror those fixtures one-for-one. `test.llm` stands for a
 * single-call ai_root (LLM Chat/Classify/Extract/Embed): ai_root kind, not a
 * lead. Leads here are the real `tamtree.agent`. */
function n(id: string, type: string, kind: LintNode['kind']): LintNode {
  return { id, type, kind };
}

const AGENT = (id = 'lead') => n(id, 'tamtree.agent', 'ai_root');
const LLM = (id = 'chat') => n(id, 'tamtree.llm_chat', 'ai_root');
const TRIGGER = (id = 't') => n(id, 'tamtree.manual_trigger', 'trigger');
const ACTION = (id = 's') => n(id, 'tamtree.set', 'action');
const SUBTILE = (id = 'model') => n(id, 'tamtree.model', 'ai_sub');

describe('crewLint (mirror of graph.py _check_crew)', () => {
  it('a crew with one Agent lead is clean', () => {
    expect(crewLint('crew', [AGENT()])).toEqual([]);
  });

  it('a crew with no Agent flags the flow', () => {
    expect(crewLint('crew', [SUBTILE()])).toEqual([
      { nodeId: null, message: CREW_LINT_COPY.noLead },
    ]);
  });

  it('an LLM Chat as the only AI node is rejected as a dead step + no lead', () => {
    const issues = crewLint('crew', [LLM('chat')]);
    expect(issues).toContainEqual({ nodeId: 'chat', message: CREW_LINT_COPY.deadStep });
    expect(issues).toContainEqual({ nodeId: null, message: CREW_LINT_COPY.noLead });
  });

  it('a second Agent is flagged, only the extra', () => {
    const issues = crewLint('crew', [AGENT('a'), AGENT('b')]);
    expect(issues).toEqual([{ nodeId: 'b', message: CREW_LINT_COPY.secondLead }]);
  });

  it('a trigger is rejected', () => {
    const issues = crewLint('crew', [AGENT(), TRIGGER('t')]);
    expect(issues).toContainEqual({ nodeId: 't', message: CREW_LINT_COPY.trigger });
  });

  it('a dead action step is rejected', () => {
    const issues = crewLint('crew', [AGENT(), ACTION('s')]);
    expect(issues).toContainEqual({ nodeId: 's', message: CREW_LINT_COPY.deadStep });
  });

  it('an ai_sub cluster attachment on the lead is legal', () => {
    expect(crewLint('crew', [AGENT(), SUBTILE()])).toEqual([]);
  });

  it('a node with an unknown manifest is not double-reported', () => {
    // kind undefined → left to the server unknown-type issue; still needs a lead.
    const issues = crewLint('crew', [AGENT(), n('mystery', 'x.y', undefined)]);
    expect(issues).toEqual([]);
  });

  it('a pipeline gets no crew rules', () => {
    expect(crewLint('pipeline', [AGENT(), ACTION('s'), TRIGGER('t')])).toEqual([]);
  });
});
