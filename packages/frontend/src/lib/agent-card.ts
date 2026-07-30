/**
 * Pure, tested derived values for the agents listing card (task 6.6) — no
 * JSX, so the branching (zero-suppression, singular/plural, attention) is
 * unit-testable without mounting anything.
 */

import type { Agent } from './agents';

export interface AgentCapabilityChip {
  count: number;
  label: string;
  tone?: 'warning';
}

function plural(count: number, singular: string, pluralForm = `${singular}s`): string {
  return count === 1 ? singular : pluralForm;
}

/**
 * Chips in display order, omitting any that would read as zero. The last
 * chip ("in N workflows") only appears when a rollup entry is passed —
 * `referenced_by_flows` (D-AI26) lives on `AgentRollupEntry`, not `Agent`,
 * so callers without rollup data (yet) simply get the first five chips.
 */
export function agentCapabilityChips(agent: Agent, referencedByFlows?: number): AgentCapabilityChip[] {
  const chips: AgentCapabilityChip[] = [];

  if (agent.tool_ids.length > 0) {
    chips.push({ count: agent.tool_ids.length, label: plural(agent.tool_ids.length, 'tool') });
  }
  if (agent.skill_version_ids.length > 0) {
    chips.push({
      count: agent.skill_version_ids.length,
      label: plural(agent.skill_version_ids.length, 'skill'),
    });
  }
  if (agent.knowledge_base_ids.length > 0) {
    chips.push({ count: agent.knowledge_base_ids.length, label: 'knowledge' });
  }
  if (agent.policy_ids.length > 0) {
    chips.push({ count: agent.policy_ids.length, label: plural(agent.policy_ids.length, 'rule') });
  }
  if (agent.persona_name) {
    chips.push({ count: 1, label: 'persona' });
  }
  if (referencedByFlows) {
    chips.push({
      count: referencedByFlows,
      label: plural(referencedByFlows, 'workflow'),
    });
  }

  return chips;
}

/**
 * `warning` iff something *true* needs attention (D-AI23: colour earns its
 * meaning by being rare) — a tool whose `review_status` needs review or is
 * suspended, or a quarantined skill. Enum values read from
 * `attachment-items.ts`'s `toolBadge`/`skillBadge` (lines 60-72) — not
 * invented here.
 */
export function agentAttentionTone(agent: Agent): 'neutral' | 'warning' {
  const toolNeedsAttention = agent.tools.some(
    (t) => t.review_status === 'suspended' || t.review_status === 'pending_review',
  );
  const skillQuarantined = agent.skills.some((s) => s.scan_status === 'quarantined');
  return toolNeedsAttention || skillQuarantined ? 'warning' : 'neutral';
}

/**
 * First grapheme of the name, uppercased. A code-point/`name[0]` split
 * would tear a surrogate pair or a combined emoji in half — `Intl.Segmenter`
 * finds the actual first user-perceived character.
 */
export function agentInitial(agent: Agent): string {
  const name = agent.name.trim();
  if (!name) return '?';
  const segmenter = new Intl.Segmenter(undefined, { granularity: 'grapheme' });
  const [first] = Array.from(segmenter.segment(name));
  return first.segment.toUpperCase();
}
