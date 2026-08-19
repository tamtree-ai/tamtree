/**
 * A selected crew member's capability strip (Task 3.3, G5/DoD-4) — the same
 * bottom-anchored row the lead has had since Task 2.3, so selecting *any* node
 * in a crew answers "what can this thing do?" without opening a panel.
 *
 * Two kinds of tile, and the difference is where they lead (IM4 — every tile
 * reaches an edit surface, none of them navigate away):
 *
 * - **inline** — the member sets this facet itself. There is no page behind it,
 *   so the tile scrolls the member inspector to that control and flashes it.
 * - **inherited** — a published agent (`agent_id`) supplies it. The tile opens
 *   the agent config drawer at that section, exactly as a lead tile does, and
 *   stays a real link so ⌘-click still opens the agent page.
 *
 * Data wiring only: the tiles themselves are derived by the pure
 * `member-readthrough` module. Catalogs come from `useAttachmentCatalogs` and
 * the referenced agent from the `['agent', id]` key the drawer invalidates on
 * save — so editing the based-on agent refreshes this strip for free, the same
 * trick the lead strip uses.
 */

import { useQuery } from '@tanstack/react-query';

import { useAttachedTools } from '../components/attachments/useAttachedTools';
import { useAttachmentCatalogs } from '../components/attachments/useAttachmentCatalogs';
import { getAgent } from '../lib/agents';
import { listModelCollections } from '../lib/model-collections';
import { memberAgentId, memberToolIds } from './member-capabilities';
import {
  MEMBER_READTHROUGH_EMPTY_MESSAGE,
  memberIsBare,
  memberReadthrough,
  type MemberReadthroughTile,
} from './member-readthrough';
import type { MemberRecord } from './members-projection';
import {
  ReadthroughNotice,
  ReadthroughStrip,
  type ReadthroughPositionProps,
} from './ReadthroughStrip';

export interface MemberReadthroughProps extends ReadthroughPositionProps {
  member: MemberRecord;
  /** Focus this facet's control in the member inspector (an inline tile). */
  onFocusFacet?: (tile: MemberReadthroughTile) => void;
  /** Open the based-on agent's config drawer at this facet (an inherited tile). */
  onOpenAgentFacet?: (agentId: string, tile: MemberReadthroughTile) => void;
}

export function MemberReadthrough({
  member,
  onFocusFacet,
  onOpenAgentFacet,
  leftInset,
  rightInset,
}: MemberReadthroughProps) {
  const { personas } = useAttachmentCatalogs();
  // Only the member's own tool ids, not the workspace catalog: the tile needs
  // `side_effecting` for the handful it has attached, nothing more.
  const { tools } = useAttachedTools(memberToolIds(member));
  const agentId = memberAgentId(member);
  /* Same reason as `AgentReadthrough`: the member's JSON and the agent row both
     carry a collection *slug*, and the tile should name it. */
  const collections = useQuery({
    queryKey: ['model-collections'],
    queryFn: listModelCollections,
  });
  const agentQuery = useQuery({
    queryKey: ['agent', agentId],
    queryFn: () => getAgent(agentId!),
    enabled: Boolean(agentId),
  });

  /* A based-on agent that is still loading (or gone) simply contributes no
     inherited tiles — the member's own facets are already true and waiting for
     the fetch would blank the strip on every selection. */
  const agent = agentQuery.data ?? null;

  // A member with nothing of its own and no agent behind it gets the sentence
  // instead of five muted tiles — the strip should teach, not accuse (IM6).
  if (memberIsBare(member, agent)) {
    return (
      <ReadthroughNotice leftInset={leftInset} rightInset={rightInset}>
        {MEMBER_READTHROUGH_EMPTY_MESSAGE}
      </ReadthroughNotice>
    );
  }

  const tiles = memberReadthrough(
    member,
    { tools, personas: personas.data?.items, collections: collections.data?.items },
    agent,
  );

  return (
    <ReadthroughStrip
      tiles={tiles}
      onActivate={(tile) => {
        if (tile.source === 'inherited' && agentId) onOpenAgentFacet?.(agentId, tile);
        else onFocusFacet?.(tile);
      }}
      leftInset={leftInset}
      rightInset={rightInset}
    />
  );
}
