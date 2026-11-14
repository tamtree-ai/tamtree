/**
 * C4, reshaped by F3 (conversation-debugging Phase 1): a crew run in the
 * editor's run panel: **the turn's step tree left, the picked step right**, in
 * an inspector with Input / Output / Prompt / Raw / Metadata tabs
 * (`02-phase1-design.md`). Before F3 the left pane listed parts (the whole
 * conversation, then one per delegation) and the right pane was that part's
 * whole story; the tree lists every step, so the cause of a bad reply is one
 * click away rather than one scroll through the story.
 *
 * The history below is C4's, kept for why a crew run has a panel at all.
 *
 * A crew run records no steps, so the drawer's tree had nothing to list: it said
 * "No steps have been recorded yet" over a run that had plainly done a great
 * deal, and the pane beside it asked the reader to pick a row from a tree with
 * none. The story was on `/runs/:id` and nowhere in the editor.
 *
 * `05-crew-run-gap.md` §11.4's answer, kept: the panel keeps its shape and
 * changes its content. The left pane lists what a crew's work divides into —
 * the whole conversation, then each delegation under the member it asked,
 * which is also what the canvas beside it draws — and the right pane is that
 * part's story, in `AgentTracePanel`'s own rows. One renderer, so the editor
 * and the run page cannot tell a crew's story two ways.
 *
 * A failed run opens on the delegation that never came back, because that is
 * where it stopped; anything else opens on the turn.
 *
 * The whole conversation ends on the lead's answer. The trace is events only,
 * and the answer is not an event: it is the run's output, so it is read from
 * there once the run has succeeded. A turn the lead answered without
 * delegating (a "hello") otherwise showed the question and nothing after it.
 */

import { useQuery } from '@tanstack/react-query';
import {
  ArrowRightLeft,
  Brain,
  CircleDot,
  MessageSquare,
  Quote,
  Sparkles,
  Wrench,
  type LucideIcon,
} from 'lucide-react';
import { useMemo, useRef, useState } from 'react';

import { RunStepsProvider, toolOutcomeOf, type CrewPart } from './AgentTracePanel';
import { RunStatusBadge } from './RunStatusBadge';
import { StepInspector } from './StepInspector';
import { SPLIT_TREE_DOCKED_PX, SPLIT_TREE_EXPANDED_W } from './runtree/workspace-layout';
import {
  callTokens,
  openingStep,
  stepDuration,
  stepTitle,
  turnTree,
  type StepKind,
  type StepNode,
} from './step-tree';
import { isRunInFlight } from '../../editor/use-editor-run';
import { formatDuration, formatTokens } from '../../lib/format';
import { getRunOutput, type RunEventOut, type RunOutput, type StepOut } from '../../lib/flows';
import { cn } from '../../lib/utils';

export interface CrewRunBodyProps {
  runId: string;
  events: readonly RunEventOut[] | undefined;
  loading: boolean;
  runStatus: string;
  expanded?: boolean;
  /** The run's step rows: its `crew.usage` rows name the model each agent ran
   *  on, which a model call's own event does not. */
  steps?: readonly StepOut[];
}

const NO_STEPS: readonly StepOut[] = [];

/** A part's status, read off the run's: a delegation that never came back is
 *  still working while the run is, and did not finish once it is over. */
export function crewPartStatus(part: CrewPart, runStatus: string): string {
  if (part.member === null) return runStatus;
  if (!part.open) return 'succeeded';
  if (isRunInFlight(runStatus)) return 'running';
  return runStatus === 'cancelled' ? 'cancelled' : 'failed';
}

/** What a member's work came to, in the words a reader scans for: how many
 *  tools it used and how many of those went wrong. A member that used none
 *  answered from what it was given. */
export function workSummary(part: CrewPart): string {
  if (part.toolCalls > 0) {
    const calls = `${part.toolCalls} tool ${part.toolCalls === 1 ? 'call' : 'calls'}`;
    return part.troubledCalls > 0 ? `${calls} · ${part.troubledCalls} failed or blocked` : calls;
  }
  if (part.stepCount > 0) return `${part.stepCount} ${part.stepCount === 1 ? 'step' : 'steps'}`;
  return 'Answered without tools';
}

/** The lead's answer from a crew run's output, as markdown: its text, or a
 *  structured answer (an `output_schema` crew) laid out as JSON. Null when the
 *  run produced none. */
export function crewAnswer(output: RunOutput | undefined): string | null {
  // `ports` too: a body without it (an error page, an older server) is no answer,
  // not a crash that blanks the editor.
  const first = output?.ports?.main?.[0]?.json;
  if (!first) return null;
  const answer = 'answer' in first ? first.answer : first;
  if (answer === null || answer === undefined || answer === '') return null;
  if (typeof answer === 'string') return answer;
  return `\`\`\`json\n${JSON.stringify(answer, null, 2)}\n\`\`\``;
}

const KIND_ICON: Record<StepKind, LucideIcon> = {
  turn: MessageSquare,
  call: Sparkles,
  tool: Wrench,
  delegation: ArrowRightLeft,
  said: Quote,
  think: Brain,
  other: CircleDot,
};

/** What a tree row says at its right: a model call's tokens and time, a tool's
 *  outcome and time, a delegation's step count, or the turn's status. */
function StepAside({ node, runStatus }: { node: StepNode; runStatus: string }) {
  const took = stepDuration(node);
  const time = took !== null ? formatDuration(took) : null;
  if (node.kind === 'turn') return <RunStatusBadge status={runStatus} dense />;
  if (node.kind === 'call') {
    const tokens = callTokens(node);
    return (
      <span className="text-xs tabular-nums text-ink-3">
        {[tokens > 0 ? formatTokens(tokens) : null, time].filter(Boolean).join(' · ')}
      </span>
    );
  }
  if (node.kind === 'tool' && node.call) {
    const { icon: Icon, tone, label } = toolOutcomeOf(node.call);
    return (
      <span className={cn('flex items-center gap-1 text-xs tabular-nums', tone)}>
        <Icon aria-hidden className="size-3" />
        {label && <span>{label}</span>}
        {time && <span className="text-ink-3">{time}</span>}
      </span>
    );
  }
  if (node.kind === 'delegation' && node.delegation) {
    const status = node.delegation.open
      ? isRunInFlight(runStatus)
        ? 'Working…'
        : 'Didn’t finish'
      : `${node.delegation.stepCount} ${node.delegation.stepCount === 1 ? 'step' : 'steps'}`;
    return (
      <span
        className={cn(
          'text-xs tabular-nums',
          node.delegation.open && !isRunInFlight(runStatus) ? 'text-danger-ink' : 'text-ink-3',
        )}
      >
        {[status, time].filter(Boolean).join(' · ')}
      </span>
    );
  }
  return null;
}

/** A reply or a thought is named by what it says, cut to the row. */
function rowText(node: StepNode): string {
  if (node.kind === 'said' || node.kind === 'think') {
    const summary = node.event?.payload.summary;
    if (typeof summary === 'string' && summary) return summary;
  }
  return stepTitle(node);
}

export function CrewRunBody({
  runId,
  events,
  loading,
  runStatus,
  expanded,
  steps = NO_STEPS,
}: CrewRunBodyProps) {
  const tree = useMemo(() => turnTree(events ?? []), [events]);
  // `runs.output_ref` is written on success only. The run page's own query
  // key, so the two share one fetch.
  const output = useQuery({
    queryKey: ['run-output', runId],
    queryFn: () => getRunOutput(runId),
    enabled: runStatus === 'succeeded',
  });
  const answer = crewAnswer(output.data);
  const [picked, setPicked] = useState<string | null>(null);
  const selected =
    tree.nodes.find((node) => node.id === (picked ?? openingStep(tree.nodes, runStatus))) ??
    tree.nodes[0];
  const listRef = useRef<HTMLDivElement>(null);

  const move = (delta: number) => {
    const index = tree.nodes.indexOf(selected);
    const next = tree.nodes[Math.min(tree.nodes.length - 1, Math.max(0, index + delta))];
    setPicked(next.id);
    listRef.current
      ?.querySelector<HTMLElement>(`[data-step-id="${next.id}"]`)
      ?.focus({ preventScroll: false });
  };

  return (
    <RunStepsProvider value={steps}>
      <div className="flex h-full min-h-0" data-testid="crew-run-body">
        <div
          className="flex min-h-0 shrink-0 flex-col border-r border-line bg-surface"
          style={{ width: expanded ? SPLIT_TREE_EXPANDED_W : SPLIT_TREE_DOCKED_PX }}
        >
          <p className="shrink-0 border-b border-line px-3 py-2 text-xs text-ink-3">
            This run worked as one conversation, not as steps.
          </p>
          <div
            ref={listRef}
            role="listbox"
            aria-label="Steps of this turn"
            className="min-h-0 flex-1 overflow-auto py-1"
            onKeyDown={(event) => {
              if (event.key === 'ArrowDown') {
                event.preventDefault();
                move(1);
              } else if (event.key === 'ArrowUp') {
                event.preventDefault();
                move(-1);
              }
            }}
          >
            {loading && tree.nodes.length === 1 && (
              <p className="px-3 py-2 text-sm text-ink-3">Loading…</p>
            )}
            {tree.nodes.map((node) => {
              const chosen = node.id === selected.id;
              const Icon = KIND_ICON[node.kind];
              return (
                <div
                  key={node.id}
                  data-step-id={node.id}
                  role="option"
                  aria-selected={chosen}
                  tabIndex={chosen ? 0 : -1}
                  onClick={() => setPicked(node.id)}
                  className={cn(
                    'flex cursor-pointer items-center gap-2 py-1.5 pr-3 text-sm',
                    node.depth === 0 ? 'pl-3' : node.depth === 1 ? 'pl-6' : 'pl-10',
                    'hover:bg-nested focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-focus',
                    chosen && 'bg-brand-soft shadow-[inset_3px_0_0_var(--brand)]',
                  )}
                >
                  <Icon aria-hidden className="size-3.5 shrink-0 text-ink-3" />
                  <span
                    className={cn(
                      'min-w-0 flex-1 truncate',
                      node.kind === 'tool' ? 'font-mono text-xs text-ink' : 'text-ink',
                      node.kind === 'think' && 'text-ink-2',
                      chosen && 'font-semibold',
                    )}
                  >
                    {rowText(node)}
                  </span>
                  <StepAside node={node} runStatus={runStatus} />
                </div>
              );
            })}
            {!loading && tree.nodes.length === 1 && (
              <p className="px-3 py-2 text-sm text-ink-3">No agent trace was recorded for this run.</p>
            )}
          </div>
        </div>
        <div className="min-h-0 min-w-0 flex-1 overflow-auto p-3" data-testid="crew-run-part">
          <StepInspector
            key={runId}
            runId={runId}
            runStatus={runStatus}
            node={selected}
            tree={tree}
            answer={answer}
          />
        </div>
      </div>
    </RunStepsProvider>
  );
}
