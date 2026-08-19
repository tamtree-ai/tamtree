/**
 * Which chat model extracts a knowledge base's graph (P10.1, D-K13).
 *
 * Chat profiles only — extraction is one chat call returning strict JSON, so an
 * embedding or re-ranking profile is not a slower choice here, it is a broken
 * one. That is the difference from `RerankProfileSelect`, which deliberately
 * offers chat models beside dedicated re-rankers because its fallback tier
 * really does run on either.
 *
 * The empty value is "the workspace default" rather than "off": whether the
 * graph is built at all is the toggle beside this, and folding the two into one
 * dropdown would make "on, with whatever model you already have" — far and away
 * the common case — the hardest thing to express.
 */

import { useQuery } from '@tanstack/react-query';

import { listModelProfilesByModality } from '../../lib/models';
import { ProfileSelect } from '../models/ProfileSelect';

/** Radix cannot hold `''` as an item value. Never stored: the API reads `''` as
 *  "the workspace default". Kept exported because callers still key their own
 *  state off it, though `ProfileSelect` now owns the sentinel internally. */
export const GRAPH_PROFILE_DEFAULT = '__default__';

export function GraphProfileSelect({
  id,
  value,
  onChange,
}: {
  id?: string;
  value: string;
  onChange: (value: string) => void;
}) {
  const chat = useQuery({
    queryKey: ['model-profiles', 'chat'],
    queryFn: () => listModelProfilesByModality('chat'),
  });

  /* Collections off, and this is the one place in the app where that is a
     product ruling rather than a storage fact (D10): a KB names one concrete
     model, pinned from birth, because a collection's head is designed to move
     and these vectors are not. Keeping the graph and rerank settings consistent
     with the embedding one matters more than the marginal case for letting the
     two re-derivable ones follow a collection.

     Orphan handling — a profile the KB names that no longer exists still
     appearing — now comes from `ProfileSelect` rather than being re-derived
     here. Dropping it would silently repoint extraction at the workspace
     default the next time anything saved this card, a change nobody notices
     until the next re-index. */
  return (
    <ProfileSelect
      id={id}
      value={value}
      onChange={onChange}
      profiles={chat.data?.items}
      modality="chat"
      empty={{ label: 'Workspace default', isWorkspaceDefault: true }}
      ariaLabel="Model for the graph"
    />
  );
}
