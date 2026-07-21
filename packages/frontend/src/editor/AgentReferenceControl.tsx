/**
 * Agent-reference param (P-AGENTS): pick a reusable agent, with a shortcut to
 * open it in a new tab (edit once, every crew updates).
 *
 * Extracted from `ParamPanel` unchanged (CW-MC 2.2) so the crew-member
 * inspector can offer the same control for a member's `agent_id` — building
 * "Billing Specialist" once and dropping it into any crew is the same gesture
 * whether the target is the lead or a member.
 */

import { useQuery } from '@tanstack/react-query';

import { listAgents } from '../lib/agents';
import { cn } from '../lib/utils';
import { CONTROL_CLASS } from './controls';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '../components/ui/select';

export function AgentReferenceControl({
  value,
  onChange,
  label = 'Agent',
}: {
  value: unknown;
  onChange: (value: unknown) => void;
  /** Accessible name — the member inspector labels its own copy. */
  label?: string;
}) {
  const agents = useQuery({ queryKey: ['agents'], queryFn: listAgents });
  const items = agents.data?.items ?? [];
  const selectedId = value == null ? '' : String(value);

  return (
    <div className="flex flex-col gap-2">
      <Select value={selectedId || undefined} onValueChange={onChange}>
        <SelectTrigger aria-label={label}>
          <SelectValue placeholder="Choose an agent" />
        </SelectTrigger>
        <SelectContent>
          {items.map((agent) => (
            <SelectItem key={agent.id} value={agent.id}>
              {agent.name}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      {selectedId && (
        <a
          href={`/agents/${selectedId}`}
          target="_blank"
          rel="noreferrer"
          className={cn(CONTROL_CLASS, 'text-left text-brand hover:bg-surface-2')}
        >
          Edit this agent →
        </a>
      )}
    </div>
  );
}

/** The referenced agent's display name, for read-through copy. */
export function useAgentName(agentId: unknown): string | null {
  const agents = useQuery({ queryKey: ['agents'], queryFn: listAgents });
  if (!agentId) return null;
  const id = String(agentId);
  return agents.data?.items.find((agent) => agent.id === id)?.name ?? null;
}
