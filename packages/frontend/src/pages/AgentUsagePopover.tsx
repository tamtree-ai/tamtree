/**
 * Task 3.2 — the header subtitle's usage fact. Deliberately a *different*
 * number from the insights rail's "Used by" widget: this is the active-graph
 * reference count (`GET /api/agents/{id}/usage`), independent of whether any
 * of those workflows have ever run, while the rail widget is run-attributed
 * (task 5.4). A workflow that references this agent but has zero runs shows up
 * here and not there — both are correct, they answer different questions
 * (see `agents_api.py`'s D-AI26 note).
 *
 * "Workflow", not "crew": `_AGENT_ID_REFS` counts any node carrying an
 * `agent_id`, so a pipeline with an Agent step is in this list too.
 */

import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router';

import { Popover, PopoverContent, PopoverTrigger } from '../components/ui/popover';
import { getAgentUsage } from '../lib/agents';

export function AgentUsagePopover({ agentId }: { agentId: string }) {
  const query = useQuery({
    queryKey: ['agent', agentId, 'usage'],
    queryFn: () => getAgentUsage(agentId),
    enabled: Boolean(agentId),
  });

  if (query.isLoading || !query.data) return null;
  const { items } = query.data;

  if (items.length === 0) {
    return <span>Not used by any workflow yet.</span>;
  }

  return (
    <Popover>
      <PopoverTrigger className="hover:text-ink hover:underline">
        Used by {items.length} workflow{items.length === 1 ? '' : 's'} · edits apply everywhere
        after you save
      </PopoverTrigger>
      <PopoverContent align="start">
        <div className="flex max-h-72 flex-col overflow-y-auto py-1">
          {items.map((flow) => (
            <Link
              key={flow.flow_id}
              to={`/flows/${flow.flow_id}/edit`}
              className="flex items-center justify-between gap-2 px-4 py-2 text-[13px] text-ink hover:bg-hover"
            >
              <span className="min-w-0 truncate">{flow.name}</span>
              <span className="shrink-0 text-ink-3">{flow.flow_type}</span>
            </Link>
          ))}
        </div>
      </PopoverContent>
    </Popover>
  );
}
