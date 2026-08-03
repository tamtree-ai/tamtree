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
import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectLabel,
  SelectTrigger,
  SelectValue,
} from '../ui/select';

/** Radix cannot hold `''` as an item value. Never stored: the API reads `''` as
 *  "the workspace default". */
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

  const profiles = chat.data?.items ?? [];
  // A profile the KB names that no longer exists still has to appear, or saving
  // an unrelated setting on this card would silently repoint extraction at the
  // workspace default — a change nobody would notice until the next re-index.
  const known = new Set(profiles.map((profile) => profile.name));
  const orphan = value && !known.has(value) ? value : null;

  return (
    <Select
      value={value || GRAPH_PROFILE_DEFAULT}
      onValueChange={(next) => onChange(next === GRAPH_PROFILE_DEFAULT ? '' : next)}
    >
      <SelectTrigger id={id} aria-label="Model for the graph">
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        <SelectItem value={GRAPH_PROFILE_DEFAULT}>Workspace default</SelectItem>
        {orphan && (
          <SelectGroup>
            <SelectLabel>Currently set</SelectLabel>
            <SelectItem value={orphan}>{orphan}</SelectItem>
          </SelectGroup>
        )}
        {profiles.length > 0 && (
          <SelectGroup>
            <SelectLabel>Chat models</SelectLabel>
            {profiles.map((profile) => (
              <SelectItem key={profile.id} value={profile.name}>
                {profile.name}
              </SelectItem>
            ))}
          </SelectGroup>
        )}
      </SelectContent>
    </Select>
  );
}
