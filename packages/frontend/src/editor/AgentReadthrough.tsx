/**
 * The crew lead's capability strip (Task 2.3): a compact row of read-through
 * tiles shown under the selected Agent root node, each opening the section that
 * edits it — since Task 3.2 in a drawer over the canvas. This component only
 * wires the data (same react-query keys the agent detail page uses, so editing
 * the agent refreshes the strip for free); the tiles are derived by the pure
 * `agent-readthrough` module and rendered by the shared `ReadthroughStrip`.
 */

import { useQuery } from '@tanstack/react-query';

import { getAgent } from '../lib/agents';
import { listTools } from '../lib/tools';
import {
  agentReadthrough,
  READTHROUGH_EMPTY_MESSAGE,
  type ReadthroughTile,
} from './agent-readthrough';
import { ReadthroughNotice, ReadthroughStrip } from './ReadthroughStrip';

/**
 * The read-through strip for a crew lead. `agentId` is the lead's `agent_id`
 * (null before one is chosen → the single empty-state tile). While the agent
 * loads (or if the fetch fails) the strip renders nothing — the inspector owns
 * error/loading surfacing for the lead node.
 */
export function AgentReadthrough({
  agentId,
  onOpenFacet,
}: {
  agentId: string | null;
  /** Configure this facet in place — the canvas opens `AgentConfigDrawer` at the
   *  matching section. Omitted (or a modified click) leaves the tile a link. */
  onOpenFacet?: (kind: ReadthroughTile['kind']) => void;
}) {
  const agentQuery = useQuery({
    queryKey: ['agent', agentId],
    queryFn: () => getAgent(agentId!),
    enabled: Boolean(agentId),
  });
  const toolsQuery = useQuery({
    queryKey: ['tools'],
    queryFn: () => listTools(),
    enabled: Boolean(agentId),
  });

  if (!agentId) return <ReadthroughNotice>{READTHROUGH_EMPTY_MESSAGE}</ReadthroughNotice>;

  const agent = agentQuery.data;
  if (!agent) return null;

  const tiles = agentReadthrough(agent, { tools: toolsQuery.data?.items });
  return (
    <ReadthroughStrip
      tiles={tiles}
      onActivate={onOpenFacet ? (tile) => onOpenFacet(tile.kind) : undefined}
    />
  );
}
