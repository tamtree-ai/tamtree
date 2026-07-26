/**
 * Honest empty state for route-map screens whose functionality lands in a
 * later phase — plain language for the user, the roadmap task for the team.
 */

import { EmptyState } from '../components/ui/empty-state';

export function Placeholder({ title, lands }: { title: string; lands: string }) {
  return (
    <div className="p-8">
      <h1 className="font-display text-xl font-semibold text-ink">{title}</h1>
      <EmptyState
        className="mt-6"
        title="Nothing here yet."
        detail={`This screen arrives with ${lands}.`}
      />
    </div>
  );
}
