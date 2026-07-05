/**
 * Honest empty state for route-map screens whose functionality lands in a
 * later phase — plain language for the user, the roadmap task for the team.
 */

export function Placeholder({ title, lands }: { title: string; lands: string }) {
  return (
    <div className="p-8">
      <h1 className="text-xl font-semibold text-ink">{title}</h1>
      <div className="mt-6 flex flex-col items-center justify-center rounded border border-dashed border-hairline-2 bg-surface px-6 py-16 text-center">
        <p className="text-sm text-ink-2">Nothing here yet.</p>
        <p className="mt-1 text-xs text-ink-3">This screen arrives with {lands}.</p>
      </div>
    </div>
  );
}
