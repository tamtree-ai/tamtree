/**
 * Pin a step's own output, from the step.
 *
 * The pin itself is old (P3.4): `pinned_data` on the draft, and
 * `load_execution_plan` precompletes every pinned node so it **never
 * executes** — no model call, no tokens, and `$node('…')` downstream still
 * resolves. What was missing is the way in. The only control that offered it
 * for a non-trigger step lived in the run drawer, three interactions deep
 * (open the drawer, expand the row, *Pin output*), while the author is
 * looking at the step's own panel and the output they want to keep is the
 * one that just cost them a model call. A trigger has had `DataStrip` for
 * this all along; every other step had nothing.
 *
 * So: one strip, at the top of the panel body beside the run banner, saying
 * what the pin does to the *next* run rather than what it does to this panel.
 *
 * Three states and no fourth:
 *
 * - **Pinned** — the step is standing in for itself. This has to be said out
 *   loud in the panel, not only as a badge on the tile: a step that quietly
 *   returns last week's answer while you edit its prompt is the whole failure
 *   mode of pinning, and the panel is where that prompt is being edited.
 * - **Pinnable** — this step succeeded in the run in view, so there is an
 *   output worth keeping.
 * - **Neither** — nothing rendered. A control with nothing to act on is noise
 *   in a body the author is scrolling to reach fields.
 *
 * Count only, no payload preview: the run drawer already draws the items, and
 * a second copy above the fields is the thing you scroll past to reach them —
 * the same argument that took `InputCard` off action steps.
 */

import { useQuery } from '@tanstack/react-query';
import { Pin } from 'lucide-react';

import { Button } from '../../components/ui';
import { getNodeOutput } from '../../lib/flows';
import type { NodeRunState } from '../run';
import type { PinnedItem } from '../types';
import { AdvisoryStrip } from './StepCard';

export interface PinnedOutputStripProps {
  /** The step this strip is about. */
  nodeId: string;
  /** Its pinned items, when it has any (`pinned_data[nodeId]`). */
  pinnedItems?: PinnedItem[];
  /** The run in view — where a pinnable output would come from. */
  runId?: string;
  /** This step's state in that run. Only `succeeded` offers a pin: a failed
   *  step's output is the failure, and pinning it would replay the failure
   *  forever without ever running the step that could stop doing it. */
  runState?: NodeRunState;
  /** True when the step's cost is a model call, which changes what the pin is
   *  worth saying about. */
  callsModel?: boolean;
  /** Write this step's pinned items, `null` to clear — `ParamPanel`'s
   *  `onPinnedChange`. Omitted by callers that cannot persist an edit, and
   *  then there is no strip at all: it is entirely a control. */
  onPinnedChange?: (items: PinnedItem[] | null) => void;
}

export function PinnedOutputStrip({
  nodeId,
  pinnedItems,
  runId,
  runState,
  callsModel,
  onPinnedChange,
}: PinnedOutputStripProps) {
  const pinnedCount = pinnedItems?.length ?? 0;
  const isPinned = pinnedCount > 0;

  /* The same query key `useStepInput` reads upstream outputs with, so a step
     whose output the panel below has already fetched costs nothing here. */
  const output = useQuery({
    queryKey: ['node-output', runId, nodeId],
    queryFn: () => getNodeOutput(runId!, nodeId),
    enabled:
      Boolean(onPinnedChange) &&
      Boolean(runId) &&
      !isPinned &&
      runState?.status === 'succeeded',
  });

  if (!onPinnedChange) return null;

  if (isPinned) {
    return (
      <AdvisoryStrip
        tone="warn"
        icon={Pin}
        action={
          <Button type="button" size="sm" variant="secondary" onClick={() => onPinnedChange(null)}>
            Unpin
          </Button>
        }
      >
        <span className="font-[650]">Pinned — this step won’t run.</span>{' '}
        {`Test runs reuse ${itemCount(pinnedCount)} `}
        {callsModel ? 'instead of calling the model.' : 'instead of running the step.'}
      </AdvisoryStrip>
    );
  }

  /* Only the main port. That is what a pin stores, what the engine replays,
     and what every reader of `pinned_data` already assumes; keeping a
     branch's other ports here would write data no run would ever emit. */
  const items = (output.data?.ports?.main ?? []) as PinnedItem[];
  if (items.length === 0) return null;

  return (
    <AdvisoryStrip
      icon={Pin}
      action={
        <Button type="button" size="sm" variant="secondary" onClick={() => onPinnedChange(items)}>
          Pin output
        </Button>
      }
    >
      {`Keep ${itemCount(items.length)} from this run as test data — later test runs reuse `}
      {items.length === 1 ? 'it ' : 'them '}
      {callsModel ? 'instead of calling the model again.' : 'instead of running this step again.'}
    </AdvisoryStrip>
  );
}

function itemCount(count: number): string {
  return `${count} item${count === 1 ? '' : 's'}`;
}
