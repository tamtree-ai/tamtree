import { describe, expect, it } from 'vitest';

import type { Agent } from '../../lib/agents';
import { NONE, isAgentFormDirty, toForm, toUpdate, toggleFormId } from './agent-form';

const AGENT: Agent = {
  id: 'a1',
  name: 'Support Lead',
  description: null,
  version: 2,
  instructions: 'Help customers.',
  model_profile_id: 'mp1',
  model_profile_name: 'Claude Sonnet',
  persona_id: null,
  persona_name: null,
  policy_ids: ['p1'],
  allow_general_subagents: false,
  memory_mode: 'long_term',
  model_tier: null,
  skill_version_ids: [],
  tool_ids: ['t1', 't2'],
  knowledge_base_ids: [],
  tools: [],
  skills: [],
  knowledge: [],
  created_at: '',
  updated_at: '',
};

describe('agent form conversions', () => {
  it('round-trips an agent through the form back to an update', () => {
    const update = toUpdate(toForm(AGENT));
    expect(update.instructions).toBe('Help customers.');
    expect(update.model_profile_id).toBe('mp1');
    expect(update.tool_ids).toEqual(['t1', 't2']);
    // Unset fields carry the server's detach sentinels, not the UI's.
    expect(update.persona_id).toBe('');
    expect(update.model_tier).toBeNull();
  });

  it('maps unset select values to the NONE sentinel', () => {
    const form = toForm(AGENT);
    expect(form.persona_id).toBe(NONE);
    expect(form.model_tier).toBe(NONE);
  });

  it('trims the name on the way out', () => {
    expect(toUpdate({ ...toForm(AGENT), name: '  Lead  ' }).name).toBe('Lead');
  });

  it('toggles an id on and off a list field', () => {
    const form = toForm(AGENT);
    expect(toggleFormId(form, 'tool_ids', 't3').tool_ids).toEqual(['t1', 't2', 't3']);
    expect(toggleFormId(form, 'tool_ids', 't1').tool_ids).toEqual(['t2']);
    // Untouched fields keep their identity — the patch is shallow by design.
    expect(toggleFormId(form, 'tool_ids', 't3').policy_ids).toBe(form.policy_ids);
  });
});

describe('isAgentFormDirty', () => {
  it('is clean for an untouched form', () => {
    expect(isAgentFormDirty(toForm(AGENT), AGENT)).toBe(false);
  });

  it('sees a scalar edit', () => {
    expect(isAgentFormDirty({ ...toForm(AGENT), instructions: 'Be brief.' }, AGENT)).toBe(true);
  });

  it('sees an attachment added or removed', () => {
    const form = toForm(AGENT);
    expect(isAgentFormDirty(toggleFormId(form, 'tool_ids', 't3'), AGENT)).toBe(true);
    expect(isAgentFormDirty(toggleFormId(form, 'tool_ids', 't1'), AGENT)).toBe(true);
  });

  it('is clean when a toggle is undone, whatever the resulting order', () => {
    // Off-then-on reverses the list; that must not prompt "unsaved changes".
    const form = toForm(AGENT);
    const undone = toggleFormId(toggleFormId(form, 'tool_ids', 't1'), 'tool_ids', 't1');
    expect(undone.tool_ids).toEqual(['t2', 't1']);
    expect(isAgentFormDirty(undone, AGENT)).toBe(false);
  });
});
