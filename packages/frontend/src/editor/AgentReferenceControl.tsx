/**
 * Agent-reference param (P-AGENTS): pick a reusable agent, with a shortcut to
 * open it in a new tab (edit once, every crew updates).
 *
 * Extracted from `ParamPanel` unchanged (CW-MC 2.2) so the crew-member
 * inspector can offer the same control for a member's `agent_id` — building
 * "Billing Specialist" once and dropping it into any crew is the same gesture
 * whether the target is the lead or a member.
 */

import { useId } from 'react';
import { useQuery } from '@tanstack/react-query';
import { SquarePen } from 'lucide-react';

import { listAgents } from '../lib/agents';
import { buttonClass } from '../components/ui/button';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../components/ui';
import { cn } from '../lib/utils';

export function AgentReferenceControl({
  value,
  onChange,
  label = 'Agent',
  description,
}: {
  value: unknown;
  onChange: (value: unknown) => void;
  /** Accessible name — the member inspector labels its own copy. */
  label?: string;
  /** One-line helper — shown to screen readers, not as a second row. */
  description?: string | null;
}) {
  const descriptionId = useId();
  const agents = useQuery({ queryKey: ['agents'], queryFn: listAgents });
  const items = agents.data?.items ?? [];
  const selectedId = value == null ? '' : String(value);

  return (
    <div className="flex items-center gap-2">
      {description && (
        <span id={descriptionId} className="sr-only">
          {description}
        </span>
      )}
      <div className="min-w-0 flex-1">
        <Select value={selectedId || undefined} onValueChange={onChange}>
          <SelectTrigger
            aria-label={label}
            aria-describedby={description ? descriptionId : undefined}
            className="h-[34px] py-0 text-sm"
          >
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
      </div>
      {/* Its instructions, skills & model define the call — worth an edit
          shortcut beside the picker rather than a second full-width row: the
          verb belongs next to what it acts on. Opens in a new tab because it
          navigates away from an unsaved flow draft. */}
      {selectedId && (
        <a
          href={`/agents/${selectedId}`}
          target="_blank"
          rel="noreferrer"
          aria-label="Edit this agent"
          title="Edit this agent"
          className={buttonClass(
            { variant: 'secondary' },
            cn(
              'size-[34px] shrink-0 rounded-[9px] border-brand-soft-2 bg-brand-soft px-0 text-brand-ink hover:bg-brand-soft-2',
            ),
          )}
        >
          <SquarePen className="size-[18px]" aria-hidden />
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
