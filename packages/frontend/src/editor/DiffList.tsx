/**
 * The plain-language list of a `FlowDiff` — added / removed / changed steps and
 * connections. Shared by both tabs of the version history dialog: published
 * versions (P9.1) and draft history.
 */

import type { FlowDiff } from './diff';

export function DiffList({ diff }: { diff: FlowDiff }) {
  return (
    <ul className="space-y-1 text-sm leading-relaxed">
      {diff.nodesAdded.map((n) => (
        <li key={`+n${n.id}`} className="text-good-ink">
          + Added step “{n.label}”
        </li>
      ))}
      {diff.nodesRemoved.map((n) => (
        <li key={`-n${n.id}`} className="text-danger-ink">
          − Removed step “{n.label}”
        </li>
      ))}
      {diff.nodesChanged.map((n) => {
        const parts: string[] = [];
        if (n.typeChanged) parts.push('type');
        if (n.nameChanged) parts.push('name');
        parts.push(...n.changedParams);
        if (n.noteChanged) parts.push('note');
        return (
          <li key={`~n${n.id}`} className="text-ink-2">
            ± “{n.label}” — changed: {parts.join(', ')}
          </li>
        );
      })}
      {diff.connectionsAdded.map((c, i) => (
        <li key={`+c${i}`} className="text-good-ink">
          + Connected “{c.fromLabel}” → “{c.toLabel}”
        </li>
      ))}
      {diff.connectionsRemoved.map((c, i) => (
        <li key={`-c${i}`} className="text-danger-ink">
          − Removed link “{c.fromLabel}” → “{c.toLabel}”
        </li>
      ))}
    </ul>
  );
}
