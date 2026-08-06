/**
 * Pure, tested derived values for the `/flows` listing card and table
 * (listing conformance PR3) — no JSX, so zero-suppression, pluralisation and
 * attention/status derivation are unit-testable without mounting anything.
 */

import type { FlowRollupEntry, StudioFlow } from './flows';

function plural(count: number, singular: string, pluralForm = `${singular}s`): string {
  return count === 1 ? singular : pluralForm;
}

/** `warning` iff something *true* needs attention: the last publish attempt
 *  failed its gate. A tone override outranks the identity tile's derived
 *  hue. */
export function flowAttentionTone(flow: StudioFlow): 'neutral' | 'warning' {
  return flow.publish_status === 'blocked' ? 'warning' : 'neutral';
}

export type FlowStatusTone = 'neutral' | 'good' | 'warning' | 'critical';

export interface FlowStatus {
  label: string;
  tone: FlowStatusTone;
}

/** One `Badge` word for the card/table — never the `badge` slot, which the
 *  skill reserves for one `<Identifier>` (here `v{published_version}`). */
export function flowStatus(flow: StudioFlow): FlowStatus {
  if (flow.publish_status === 'blocked') return { label: 'Blocked', tone: 'critical' };
  if (flow.publish_status === 'pending_gate') return { label: 'Pending gate', tone: 'warning' };
  if (flow.published_version > 0) return { label: 'Published', tone: 'good' };
  return { label: 'Draft', tone: 'neutral' };
}

export interface FlowChip {
  count: number | string;
  label: string;
  tone?: 'warning';
}

/** Chips in display order, omitting any that would read as zero. Failed
 *  runs only appears when a rollup entry is passed — a flow without one
 *  (yet) simply gets the tag/folder chips. */
export function flowChips(flow: StudioFlow, entry?: FlowRollupEntry): FlowChip[] {
  const chips: FlowChip[] = [];

  if (flow.tags.length > 0) {
    chips.push({ count: flow.tags.length, label: plural(flow.tags.length, 'tag') });
  }
  if (flow.folder_id) {
    chips.push({ count: 1, label: 'folder' });
  }
  if (entry && entry.failed_runs > 0) {
    chips.push({
      count: entry.failed_runs,
      label: plural(entry.failed_runs, 'failed run'),
      tone: 'warning',
    });
  }

  return chips;
}

/** The type label shown in the card footer and the table's Type column. */
export function flowTypeLabel(flow: StudioFlow): string {
  return flow.flow_type === 'crew' ? 'AI crew' : 'Step-by-step';
}
