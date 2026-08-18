/**
 * A4 — the other half of the drawer: **one plain sentence, then the data.**
 *
 * The sentence is the design. `format produced 2 items in 7 ms` is a thing a
 * person reads once and understands; the same facts as three chips beside a
 * status pill is a thing they assemble. So the pane opens with the sentence
 * (`run-detail.ts` owns the wording, and its cases), and the body underneath is
 * whatever that sentence implies: a table of items for a step that produced
 * some, an error block for one that failed, a line of prose for one that was
 * skipped and has nothing to show but a reason.
 *
 * Three views, and the vocabulary is fixed: **Output, Input, Logs.** Never
 * *Rows*, and never *Table* as a name for the data — a table is one way of
 * drawing items, and naming the data after its rendering is how a product ends
 * up with "the table" and "the JSON" as if they were different answers. Output
 * is always the default and always what a newly-clicked row shows.
 *
 * The items are `ItemRecords`, the same renderer the node panel's output card
 * uses. That is deliberate and load-bearing: the panel and the drawer answer
 * the same question about the same items, and two renderers is two formats of
 * one answer, drifting a field apart per release. It draws each item as a
 * record — field names down the left, values beside them — rather than as a
 * row of a grid: "what is in this item" is the question this pane is asked,
 * and a grid answers "how many, and what fields".
 */

import { useQuery } from '@tanstack/react-query';

import { getNodeOutput } from '../../lib/flows';
import { parseStepFailure } from '../../lib/run-errors';
import { cn } from '../../lib/utils';
import type { Connection, PinnedItem } from '../types';
import { ItemRecords } from './ItemRecords';
import {
  DETAIL_VIEW_LABEL,
  detailSentence,
  inputSourceLabel,
  inputSources,
  itemCount,
  logLines,
  type DetailContext,
  type DetailView,
} from './run-detail';
import { RUN_STEP_PASS_SEP, RUN_STEP_PATH_SEP } from '../../lib/flows';
import type { RunNode } from './run-tree';

export interface RunDetailProps {
  runId: string | null;
  node: RunNode;
  context: DetailContext;
  view: DetailView;
  onViewChange: (view: DetailView) => void;
  /** This flow's wiring, for naming where a step's input came from. */
  connections: readonly Connection[];
  /** Open the sub-flow a nested row ran inside, at that row's step. Absent when
   *  the editor cannot navigate (a crew, or a step whose child flow is unset). */
  onOpenSubflow?: (stepId: string, childNodeId: string) => void;
  /**
   * Pinning (P3.4), which used to live on the strip this pane replaces.
   * Carried across rather than dropped: pinned data is the only way to iterate
   * on a step without re-running everything upstream of it, and losing the one
   * control that creates it would have been a silent regression dressed as a
   * redesign. Only a step of *this* flow can be pinned — pinned data is keyed
   * by canvas node id, and a row inside a sub-flow has no such id here.
   */
  isPinned?: (stepId: string) => boolean;
  onPin?: (stepId: string, items: PinnedItem[]) => void;
  onUnpin?: (stepId: string) => void;
}

export function RunDetail({
  runId,
  node,
  context,
  view,
  onViewChange,
  connections,
  onOpenSubflow,
  isPinned,
  onPin,
  onUnpin,
}: RunDetailProps) {
  const isRoot = node.kind === 'run';
  /* B8: a row with no `run_steps` behind it has nothing to fetch and nothing
     to switch views over — Output, Input and Logs are all questions about an
     execution, and there was not one. The sentence above is the whole answer. */
  const neverRan = node.kind === 'never-ran';
  const sources = inputSources(node, connections);
  /* Which step's items the body is showing: its own on Output, its single
     upstream's on Input. Two upstreams have two orders and two shapes, and
     stacking them into one table would invent a dataset that never existed —
     so a joining step's Input names its sources and leaves the items to them. */
  const outputPath = view === 'input' ? (sources.length === 1 ? sources[0].stepId : null) : node.path;

  const output = useQuery({
    queryKey: ['node-output', runId, outputPath],
    queryFn: () => getNodeOutput(runId as string, outputPath as string),
    enabled:
      Boolean(runId) &&
      Boolean(outputPath) &&
      !isRoot &&
      !neverRan &&
      view !== 'logs' &&
      // Nothing was written for a step that never produced anything, and asking
      // yields a 404 that reads to the user as a failure of the drawer.
      (node.status === 'succeeded' || node.status === 'failed' || node.status === 'running'),
  });

  const items = (output.data?.ports.main ?? []) as PinnedItem[];
  /* Ports other than `main`, and only the ones that carried something. A
     branch's unused port is written as an empty list, and printing
     `failed → 0 items` with "there are no items to show" under it — which is
     what the browser showed — is a heading for an answer nobody asked about. */
  const otherPorts = Object.entries(output.data?.ports ?? {}).filter(
    ([port, portItems]) => port !== 'main' && (portItems as PinnedItem[]).length > 0,
  );

  return (
    <div className="flex h-full min-h-0 min-w-0 flex-col bg-nested">
      <div className="flex shrink-0 items-center gap-2 overflow-hidden px-3 py-2 text-sm text-ink-2">
        <span className="truncate">{detailSentence(node, context)}</span>
        <div className="ml-auto flex shrink-0 items-center gap-2">
          {!isRoot && node.stepId && (isPinned?.(node.stepId) || items.length > 0) && (
            <PinControl
              stepId={node.stepId}
              pinned={Boolean(isPinned?.(node.stepId))}
              items={items}
              onPin={onPin}
              onUnpin={onUnpin}
            />
          )}
          {!isRoot && !neverRan && (
          <div className="flex shrink-0 items-center gap-1" role="group" aria-label="View">
            {(['output', 'input', 'logs'] as DetailView[]).map((candidate) => (
              <button
                key={candidate}
                type="button"
                aria-pressed={view === candidate}
                onClick={() => onViewChange(candidate)}
                className={cn(
                  'rounded-btn px-2 py-0.5 text-xs font-bold',
                  view === candidate
                    ? 'border border-line-2 bg-surface text-ink'
                    : 'text-ink-3 hover:bg-surface-2 hover:text-ink-2',
                )}
              >
                {DETAIL_VIEW_LABEL[candidate]}
              </button>
            ))}
          </div>
          )}
        </div>
      </div>

      <div className="min-h-0 flex-1 overflow-auto px-3 pb-3">
        <InsideStrip node={node} onOpenSubflow={onOpenSubflow} />

        {isRoot ? (
          <p className="text-sm text-ink-3">
            Pick any row in the tree — including steps inside sub-flows and loop iterations — to
            see what it received and produced.
          </p>
        ) : neverRan ? (
          <p className="text-sm text-ink-3">
            This step never ran, so there is nothing it received or produced. Its tile on the
            canvas says the same thing.
          </p>
        ) : view === 'logs' ? (
          <Logs node={node} context={context} />
        ) : view === 'input' ? (
          <Input
            node={node}
            sources={sources}
            items={items}
            loading={output.isLoading}
            failed={output.isError}
          />
        ) : (
          <Output
            node={node}
            items={items}
            otherPorts={otherPorts as [string, PinnedItem[]][]}
            loading={output.isLoading}
            failed={output.isError}
          />
        )}
      </div>
    </div>
  );
}

/** The failure body, the running body, the skipped body — everything a step's
 *  Output can be when it is not a table of items. */
function Output({
  node,
  items,
  otherPorts,
  loading,
  failed,
}: {
  node: RunNode;
  items: PinnedItem[];
  otherPorts: [string, PinnedItem[]][];
  loading: boolean;
  failed: boolean;
}) {
  if (node.status === 'failed') {
    const failure = parseStepFailure(node.error ?? null);
    return (
      <div className="flex flex-col gap-1.5">
        {failure.field && (
          <p className="text-sm font-semibold text-danger-ink">
            Problem with the “{failure.field}” setting on this step
          </p>
        )}
        {/* The whole trace in one block: what went wrong, where, in which
            expression, and — the half that makes it usable — which item. A
            failure at item 1 of 2 and a failure at item 400 of 400 are
            different bugs. */}
        <pre className="overflow-auto rounded-btn bg-danger-soft p-2.5 font-mono text-xs leading-relaxed whitespace-pre-wrap text-danger-ink">
          {[
            failure.message,
            `    at step "${node.label}"`,
            failure.expression ? `    expression {{ ${failure.expression.trim()} }}` : null,
            itemScope(node.error),
          ]
            .filter(Boolean)
            .join('\n')}
        </pre>
        {failure.hint && <p className="text-sm text-ink-2">{failure.hint}</p>}
      </div>
    );
  }

  if (node.status === 'skipped' || node.status === 'idle') {
    // No empty table for a step that never ran: a table with headers and no
    // rows says "it produced nothing", which is a different claim.
    return (
      <p className="text-sm text-ink-3">
        {node.status === 'skipped'
          ? 'Nothing came down this branch on this run.'
          : 'Waiting on the steps before it.'}
      </p>
    );
  }

  if (loading) return <p className="text-sm text-ink-3">Loading this step’s output…</p>;
  if (failed) return <p className="text-sm text-danger-ink">Couldn’t load this step’s output.</p>;

  if (items.length === 0 && otherPorts.length === 0) {
    return (
      <p className="text-sm text-ink-3">
        {node.status === 'running'
          ? 'Nothing has come out of this step yet.'
          : 'This step produced no items.'}
      </p>
    );
  }

  return (
    <div className="flex flex-col gap-3">
      {items.length > 0 && <ItemRecords items={items} label={`${node.label}’s output items`} />}
      {/* A branch's other ports, each named: "2 went true, 3 went false" is the
          question a branch exists to answer, and one merged table cannot. */}
      {otherPorts.map(([port, portItems]) => (
        <div key={port} className="flex flex-col gap-1">
          <p className="text-sm font-semibold text-ink-2">
            {port} → {itemCount(portItems.length)}
          </p>
          <ItemRecords items={portItems} label={`${node.label}’s ${port} items`} />
        </div>
      ))}
    </div>
  );
}

function Input({
  node,
  sources,
  items,
  loading,
  failed,
}: {
  node: RunNode;
  sources: ReturnType<typeof inputSources>;
  items: PinnedItem[];
  loading: boolean;
  failed: boolean;
}) {
  const received =
    node.itemsIn === undefined
      ? null
      : `${node.label} received ${itemCount(node.itemsIn)}${
          sources.length > 0 ? ` from ${inputSourceLabel(sources)}` : ''
        }.`;

  if (!node.stepId) {
    // A nested row's upstreams live in a definition this editor does not have
    // open. It says what it received rather than naming a step it cannot see.
    return (
      <div className="flex flex-col gap-1.5">
        <p className="text-sm text-ink-2">
          {node.itemsIn === undefined
            ? 'This row ran inside another flow, so its input is not on this canvas.'
            : `${node.label} received ${itemCount(node.itemsIn)} inside its own flow.`}
        </p>
      </div>
    );
  }

  if (sources.length === 0) {
    return <p className="text-sm text-ink-3">This step starts the flow, so it has no input.</p>;
  }

  return (
    <div className="flex flex-col gap-1.5">
      {received && <p className="text-sm text-ink-2">{received}</p>}
      {sources.length > 1 ? (
        <p className="text-sm text-ink-3">
          It joins {sources.length} branches — open {inputSourceLabel(sources)} to see what each
          one sent.
        </p>
      ) : loading ? (
        <p className="text-sm text-ink-3">Loading what it received…</p>
      ) : failed ? (
        <p className="text-sm text-danger-ink">Couldn’t load what this step received.</p>
      ) : items.length === 0 ? (
        <p className="text-sm text-ink-3">Nothing arrived at this step.</p>
      ) : (
        <ItemRecords items={items} label={`what ${node.label} received`} />
      )}
    </div>
  );
}

function Logs({ node, context }: { node: RunNode; context: DetailContext }) {
  return (
    <pre className="overflow-auto rounded-btn bg-surface p-2.5 font-mono text-xs leading-relaxed text-ink">
      {logLines(node, context)
        .map((line) => `${line.time}  ${line.text}`)
        .join('\n')}
    </pre>
  );
}

/** P3.4's pin, carried over from the strip this pane replaced. Pinned data is
 *  what later test runs use in place of running the step, so the button says
 *  what it does to the *next* run rather than what it does to this pane. */
function PinControl({
  stepId,
  pinned,
  items,
  onPin,
  onUnpin,
}: {
  stepId: string;
  pinned: boolean;
  items: PinnedItem[];
  onPin?: (stepId: string, items: PinnedItem[]) => void;
  onUnpin?: (stepId: string) => void;
}) {
  if (pinned) {
    if (!onUnpin) return null;
    return (
      <button
        type="button"
        onClick={() => onUnpin(stepId)}
        className="rounded-full bg-brand-soft-2 px-2 py-0.5 text-xs font-semibold text-brand-ink hover:opacity-80"
      >
        Unpin output
      </button>
    );
  }
  if (!onPin || items.length === 0) return null;
  return (
    <button
      type="button"
      onClick={() => onPin(stepId, items)}
      title="Keep this output as test data: later test runs reuse it instead of running the step"
      className="rounded-full border border-line-2 px-2 py-0.5 text-xs font-semibold text-ink-2 hover:bg-surface-2"
    >
      Pin output
    </button>
  );
}

/** The tinted strip on a row with no canvas counterpart. It answers the
 *  question such a row always raises — *where is this on my canvas?* — with the
 *  truthful "it isn't; it ran in here", and offers the way there. */
function InsideStrip({
  node,
  onOpenSubflow,
}: {
  node: RunNode;
  onOpenSubflow?: (stepId: string, childNodeId: string) => void;
}) {
  if (node.stepId || node.kind === 'run') return null;
  const segments = node.path.split(RUN_STEP_PATH_SEP);
  if (segments.length < 2) return null;
  const owner = segments[0].split(RUN_STEP_PASS_SEP)[0];
  const childNodeId = segments[segments.length - 1].split(RUN_STEP_PASS_SEP)[0];
  const isLoopPass = node.kind === 'iteration' || segments[0].includes(RUN_STEP_PASS_SEP);

  return (
    <div className="mb-2 flex items-center gap-2 rounded-btn bg-surface-2 px-2.5 py-1.5 text-xs text-ink-2">
      <span className="truncate">
        ↳ Ran inside {isLoopPass ? 'the loop' : 'sub-flow'} <b className="font-semibold">{owner}</b>
      </span>
      {!isLoopPass && onOpenSubflow && (
        <button
          type="button"
          onClick={() => onOpenSubflow(owner, childNodeId)}
          className="ml-auto shrink-0 rounded-btn px-2 py-0.5 text-xs font-semibold text-brand-ink hover:bg-surface"
        >
          Open sub-flow
        </button>
      )}
    </div>
  );
}

/**
 * How many items went down with the step (`input_items`, T3.2).
 *
 * The prototype's trace ends `at item 1 of 2`, and that would be the better
 * line — a failure at item 1 of 2 and one at item 400 of 400 are different
 * bugs. The **index is not on the wire**: `_step_error_bag` records the batch
 * size and `ExpressionError.as_node_error()` carries code/expression/field/
 * message/hint, none of which is the position. So this prints the half that is
 * true. Adding `item_index` to the bag is a contract change of the same shape
 * as S2 and belongs with one, not with a guess here.
 */
function itemScope(error: Record<string, unknown> | undefined): string | null {
  const total = error?.input_items;
  if (total === undefined || total === null) return null;
  const count = Number(total);
  if (!Number.isFinite(count)) return null;
  return `    while handling ${itemCount(count)}`;
}
