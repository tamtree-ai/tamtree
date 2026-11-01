/**
 * Agent-reference param (P-AGENTS): pick a reusable agent, with a shortcut to
 * open it in a new tab (edit once, every crew updates).
 *
 * Extracted from `ParamPanel` unchanged (CW-MC 2.2) so the crew-member
 * inspector can offer the same control for a member's `agent_id` — building
 * "Billing Specialist" once and dropping it into any crew is the same gesture
 * whether the target is the lead or a member.
 */

import { createContext, useContext, useId } from 'react';
import { useQuery } from '@tanstack/react-query';
import { SquarePen } from 'lucide-react';

import { listAgents } from '../lib/agents';
import type { AgentDrift } from '../lib/flows';
import { buttonClass, Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../components/ui';
import { cn } from '../lib/utils';

/**
 * CE18: how the canvas edits an agent in place — the agent drawer over the
 * editor, rather than the agent page in a new tab. Provided by the canvas
 * around its side panels, so every agent picker in them (a crew lead, a
 * member's base, a pipeline Agent step) gets it without a prop through each
 * field renderer between.
 */
export const AgentEditContext = createContext<((agentId: string) => void) | null>(null);

/**
 * CE20: the agents the live version pinned that have a newer version, from the
 * editor page. A picker naming one says so under itself: the draft (and Try
 * it) already uses the newer version, and the live workflow will once it is
 * published.
 */
export const AgentDriftContext = createContext<readonly AgentDrift[]>([]);

/** The note under a picker whose agent the live workflow runs an older
 *  version of. */
function DriftNote({ agentId }: { agentId: string }) {
  const drift = useContext(AgentDriftContext).find((item) => item.agent_id === agentId);
  if (!drift) return null;
  return (
    <p className="text-sm text-warn-ink" role="status">
      {drift.agent_name} has a newer version (v{drift.current_version}). The live workflow runs
      v{drift.pinned_version} until you publish.
    </p>
  );
}

const EDIT_CLASS = buttonClass(
  { variant: 'secondary' },
  cn(
    'size-[34px] shrink-0 rounded-btn border-brand-soft-2 bg-brand-soft px-0 text-brand-ink hover:bg-brand-soft-2',
  ),
);

export function AgentReferenceControl({
  value,
  onChange,
  label = 'Agent',
  description,
  onEdit,
}: {
  value: unknown;
  onChange: (value: unknown) => void;
  /** CE18: edit the agent in place. Defaults to `AgentEditContext`; with
   *  neither, the pencil opens the agent page in a new tab. */
  onEdit?: (agentId: string) => void;
  /** Accessible name — the member inspector labels its own copy. */
  label?: string;
  /** One-line helper — shown to screen readers, not as a second row. */
  description?: string | null;
}) {
  const descriptionId = useId();
  const fromCanvas = useContext(AgentEditContext);
  const editInPlace = onEdit ?? fromCanvas;
  const agents = useQuery({ queryKey: ['agents'], queryFn: listAgents });
  const items = agents.data?.items ?? [];
  const selectedId = value == null ? '' : String(value);

  return (
    <div className="flex flex-col gap-1.5">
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
          verb belongs next to what it acts on. On the canvas it opens the
          agent drawer in place (CE18); elsewhere the page, in a new tab, since
          leaving would drop an unsaved flow draft. */}
      {selectedId &&
        (editInPlace ? (
          <button
            type="button"
            onClick={() => editInPlace(selectedId)}
            aria-label="Edit this agent"
            title="Edit this agent — changes apply everywhere it's used"
            className={EDIT_CLASS}
          >
            <SquarePen className="size-[18px]" aria-hidden />
          </button>
        ) : (
          <a
            href={`/agents/${selectedId}`}
            target="_blank"
            rel="noreferrer"
            aria-label="Edit this agent"
            title="Edit this agent"
            className={EDIT_CLASS}
          >
            <SquarePen className="size-[18px]" aria-hidden />
          </a>
        ))}
    </div>
      {selectedId && <DriftNote agentId={selectedId} />}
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
