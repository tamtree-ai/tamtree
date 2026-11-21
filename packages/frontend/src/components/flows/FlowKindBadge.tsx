/**
 * Which kind of workflow this is — step-by-step or an AI crew — as one badge
 * shared by every grid that lists workflows or their runs (/flows cards and
 * table, /runs). Prasad, 2026-11-21: marking only the crew (a bare icon) left
 * no visible indicator on most rows, so both kinds are marked, in words, with
 * an icon that tells them apart at a glance.
 *
 * The words are the product's own ("Step-by-step", "AI crew": the Type filter,
 * the editor header, `flowTypeLabel`).
 */

import { ListOrdered, Users } from 'lucide-react';

import { Badge } from '../ui';

export type FlowKind = 'pipeline' | 'crew';

const KIND = {
  pipeline: { label: 'Step-by-step', icon: ListOrdered },
  crew: { label: 'AI crew', icon: Users },
} as const;

export function FlowKindBadge({ kind, className }: { kind: FlowKind; className?: string }) {
  const spec = KIND[kind] ?? KIND.pipeline;
  return (
    <Badge tone="neutral" icon={spec.icon} className={className}>
      {spec.label}
    </Badge>
  );
}
