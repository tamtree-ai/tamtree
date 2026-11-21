/**
 * Task 7.3, thinned at P-TOOLS.2 into a wrapper over `IdentityTile`: the
 * only agent-specific thing left here is the warning override sourced from
 * `agentAttentionTone` — a true problem (a tool needing review, a
 * quarantined skill) outranks the derived hue.
 *
 * Shared by the listing (cards + table) and the agent detail page header so
 * the same agent reads the same everywhere. Neutral, one letter (D3,
 * enterprise-ui-polish T7): the hashed hue carried no meaning. A user-chosen
 * avatar can replace it later.
 */

import { agentAttentionTone } from '../../lib/agent-card';
import type { Agent } from '../../lib/agents';
import { IdentityTile } from '../ui';

export function AgentInitialTile({
  agent,
  size,
  className,
}: {
  agent: Agent;
  size?: 'md' | 'sm';
  className?: string;
}) {
  const tone = agentAttentionTone(agent);
  return (
    <IdentityTile
      id={agent.id}
      label={agent.name}
      tone={tone === 'warn' ? 'warn' : undefined}
      neutral
      size={size}
      className={className}
    />
  );
}
