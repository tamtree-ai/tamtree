/**
 * The capability strip (Task 2.3, widened W3): a compact row of read-through
 * tiles shown under the selected node, each opening the section that edits
 * it — since Task 3.2 in a drawer over the canvas. Two callers: the crew
 * lead's Agent root node, and (W3) a pipeline `agent_step`, which is an
 * ordinary node with the same `agent_id` param, not crew-gated. This
 * component only wires the data (same react-query keys the agent detail page
 * uses, so editing the agent refreshes the strip for free); the tiles are
 * derived by the pure `agent-readthrough` module and rendered by the shared
 * `ReadthroughStrip`.
 */

import { useQuery } from '@tanstack/react-query';

import { getAgent } from '../lib/agents';
import { listModelCollections } from '../lib/model-collections';
import {
  agentReadthrough,
  READTHROUGH_EMPTY_MESSAGE,
  type ReadthroughTile,
} from './agent-readthrough';
import {
  ReadthroughNotice,
  ReadthroughStrip,
  type ReadthroughPositionProps,
} from './ReadthroughStrip';

/**
 * The read-through strip for a crew lead or an `agent_step`. `agentId` is the
 * selected node's own `agent_id` param (null before one is chosen → the
 * single empty-state tile). While the agent loads (or if the fetch fails) the
 * strip renders nothing — the inspector owns error/loading surfacing for the
 * node.
 */
export function AgentReadthrough({
  agentId,
  onOpenFacet,
  leftInset,
  rightInset,
}: {
  agentId: string | null;
  /** Configure this facet in place — the canvas opens `AgentConfigDrawer` at the
   *  matching section. Omitted (or a modified click) leaves the tile a link. */
  onOpenFacet?: (kind: ReadthroughTile['kind']) => void;
} & ReadthroughPositionProps) {
  const agentQuery = useQuery({
    queryKey: ['agent', agentId],
    queryFn: () => getAgent(agentId!),
    enabled: Boolean(agentId),
  });
  /* Names for the collection an agent routes through — the agent row carries
     only the slug, and the tile should read "Deep", not "deep". Still loading
     (or deleted) degrades to the slug rather than to a wrong name. */
  const collections = useQuery({
    queryKey: ['model-collections'],
    queryFn: listModelCollections,
  });
  if (!agentId)
    return (
      <ReadthroughNotice leftInset={leftInset} rightInset={rightInset}>
        {READTHROUGH_EMPTY_MESSAGE}
      </ReadthroughNotice>
    );

  const agent = agentQuery.data;
  if (!agent) return null;

  // The approval count comes from the agent's own D-AI4 attachment summaries,
  // which already carry `side_effecting` for exactly the tools it has attached.
  // This used to fetch the entire workspace tool catalog to look up three ids.
  const tiles = agentReadthrough(agent, {
    tools: agent.tools,
    collections: collections.data?.items,
  });
  return (
    <ReadthroughStrip
      tiles={tiles}
      onActivate={onOpenFacet ? (tile) => onOpenFacet(tile.kind) : undefined}
      leftInset={leftInset}
      rightInset={rightInset}
    />
  );
}
