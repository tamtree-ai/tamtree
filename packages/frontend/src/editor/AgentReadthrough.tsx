/**
 * The crew lead's capability strip (Task 2.3): a compact row of read-only
 * read-through tiles shown under the selected Agent root node, each a
 * click-through into the agent-detail section that edits it. The tile content
 * is derived by the pure `agent-readthrough` module; this component only wires
 * the data (same react-query keys the agent detail page uses, so editing the
 * agent refreshes the canvas for free) and renders the sub-tile look.
 */

import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router';

import { getAgent } from '../lib/agents';
import { listTools } from '../lib/tools';
import { cn } from '../lib/utils';
import { opensInCanvas } from './agent-config-drawer';
import {
  agentReadthrough,
  READTHROUGH_EMPTY_MESSAGE,
  type ReadthroughTile,
} from './agent-readthrough';
import { KIND_TILE } from './tiles';

const subTile = KIND_TILE.ai_sub;

function TileCard({
  tile,
  onOpen,
}: {
  tile: ReadthroughTile;
  onOpen?: (kind: ReadthroughTile['kind']) => void;
}) {
  return (
    <Link
      to={tile.href}
      onClick={(event) => {
        // Default click configures in place (Task 3.2); ⌘/middle/shift-click
        // still open the agent page, so the tiles stay real links.
        if (!onOpen || !opensInCanvas(event)) return;
        event.preventDefault();
        onOpen(tile.kind);
      }}
      title={`${tile.label}: ${tile.detail}`}
      aria-label={`${tile.label}: ${tile.detail}`}
      className={cn(
        'flex items-center gap-2 rounded-[10px] border border-hairline bg-surface px-2.5 py-1.5 shadow-card',
        'hover:border-brand hover:shadow-card-lg',
        tile.empty && 'opacity-60',
      )}
    >
      <span
        aria-hidden
        className={cn(
          'flex h-[22px] w-[22px] shrink-0 items-center justify-center rounded-[6px] text-[11px]',
          subTile.className,
        )}
      >
        {tile.glyph}
      </span>
      <span className="min-w-0 leading-tight">
        <span className="block text-[11px] font-[650] text-ink">{tile.label}</span>
        <span className="block truncate text-[10.5px] text-ink-3">{tile.detail}</span>
      </span>
    </Link>
  );
}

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

  if (!agentId) {
    return (
      <div className="pointer-events-none absolute inset-x-0 bottom-0 z-10 flex justify-center px-4 pb-4">
        <div className="rounded-[10px] border border-dashed border-hairline-2 bg-surface/95 px-3 py-2 text-[11.5px] text-ink-3 shadow-card backdrop-blur">
          {READTHROUGH_EMPTY_MESSAGE}
        </div>
      </div>
    );
  }

  const agent = agentQuery.data;
  if (!agent) return null;

  const tiles = agentReadthrough(agent, { tools: toolsQuery.data?.items });
  return (
    <div className="pointer-events-none absolute inset-x-0 bottom-0 z-10 flex justify-center px-4 pb-4">
      <div className="pointer-events-auto flex max-w-full flex-wrap items-center justify-center gap-1.5 rounded-[12px] border border-hairline bg-surface/90 p-1.5 shadow-card backdrop-blur">
        {tiles.map((tile) => (
          <TileCard key={tile.kind} tile={tile} onOpen={onOpenFacet} />
        ))}
      </div>
    </div>
  );
}
