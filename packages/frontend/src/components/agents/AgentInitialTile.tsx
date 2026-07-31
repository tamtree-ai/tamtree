/**
 * Task 7.3 (revises D-AI23): a stable, derived, theme-aligned hue per agent
 * — colour + monogram becomes the thing users recognise, replacing the old
 * neutral-initial tile. The warning override still wins over the derived
 * hue: a true problem (`agentAttentionTone`) outranks decoration.
 *
 * Shared by the listing (cards + table) and the agent detail page header so
 * the same agent reads the same everywhere.
 */

import { agentAttentionTone, agentInitial } from '../../lib/agent-card';
import { agentIdentityClasses } from '../../lib/agent-identity';
import type { Agent } from '../../lib/agents';
import { cn } from '../../lib/utils';

export function AgentInitialTile({ agent, className }: { agent: Agent; className?: string }) {
  const tone = agentAttentionTone(agent);
  const identity = agentIdentityClasses(agent.id);
  return (
    <span
      aria-hidden
      className={cn(
        'grid h-10 w-10 shrink-0 place-items-center rounded-[10px] border text-[15px] font-semibold',
        tone === 'warning'
          ? 'border-warning-ink/35 bg-warning-soft text-warning-ink'
          : `${identity.bg} ${identity.text} ${identity.border}`,
        className,
      )}
    >
      {agentInitial(agent)}
    </span>
  );
}
