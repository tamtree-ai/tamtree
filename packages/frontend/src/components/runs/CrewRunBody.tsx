/**
 * C4 — a crew run in the editor's run panel: **parts left, one part's story
 * right.**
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
 * where it stopped; anything else opens on the whole conversation.
 *
 * The whole conversation ends on the lead's answer. The trace is events only,
 * and the answer is not an event: it is the run's output, so it is read from
 * there once the run has succeeded. A turn the lead answered without
 * delegating (a "hello") otherwise showed the question and nothing after it.
 */

import { useQuery } from '@tanstack/react-query';
import { useMemo, useRef, useState } from 'react';

import {
  AgentTracePanel,
  ChecksSummary,
  crewParts,
  itemKey,
  ReturnedBlock,
  RunStepsProvider,
  TraceItemRow,
  type CrewPart,
} from './AgentTracePanel';
import { RunStatusBadge } from './RunStatusBadge';
import { SPLIT_TREE_DOCKED_PX, SPLIT_TREE_EXPANDED_W } from './runtree/workspace-layout';
import { AssistantBubble } from '../../editor/chat/ChatBubbles';
import { isRunInFlight } from '../../editor/use-editor-run';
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

function partDescription(part: CrewPart, status: string): string {
  if (part.member === null) return 'Everything the lead did, in order';
  if (status === 'running') return 'Working…';
  if (status === 'failed') return 'Didn’t finish';
  if (status === 'cancelled') return 'Stopped';
  return workSummary(part);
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

export function CrewRunBody({
  runId,
  events,
  loading,
  runStatus,
  expanded,
  steps = NO_STEPS,
}: CrewRunBodyProps) {
  const parts = useMemo(() => crewParts(events ?? []), [events]);
  // `runs.output_ref` is written on success only. The run page's own query
  // key, so the two share one fetch.
  const output = useQuery({
    queryKey: ['run-output', runId],
    queryFn: () => getRunOutput(runId),
    enabled: runStatus === 'succeeded',
  });
  const answer = crewAnswer(output.data);
  const opening =
    runStatus === 'failed'
      ? ([...parts].reverse().find((part) => part.open)?.id ?? 'whole')
      : 'whole';
  const [picked, setPicked] = useState<string | null>(null);
  const selected = parts.find((part) => part.id === (picked ?? opening)) ?? parts[0];
  const listRef = useRef<HTMLDivElement>(null);

  const move = (delta: number) => {
    const index = parts.findIndex((part) => part.id === selected.id);
    const next = parts[Math.min(parts.length - 1, Math.max(0, index + delta))];
    setPicked(next.id);
    listRef.current
      ?.querySelector<HTMLElement>(`[data-part-id="${next.id}"]`)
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
            aria-label="Parts of this run"
            className="min-h-0 flex-1 overflow-auto"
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
            {parts.map((part) => {
              const status = crewPartStatus(part, runStatus);
              const chosen = part.id === selected.id;
              return (
                <div
                  key={part.id}
                  data-part-id={part.id}
                  role="option"
                  aria-selected={chosen}
                  tabIndex={chosen ? 0 : -1}
                  onClick={() => setPicked(part.id)}
                  className={cn(
                    'flex cursor-pointer items-center gap-[9px] border-b border-line py-[9px] pr-3',
                    part.member === null ? 'pl-3' : 'pl-7',
                    'hover:bg-nested focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-focus',
                    chosen && 'bg-brand-soft shadow-[inset_3px_0_0_var(--brand)]',
                  )}
                >
                  <span className="min-w-0 flex-1">
                    <span className={cn('block truncate text-sm text-ink', chosen && 'font-bold')}>
                      {part.member === null ? 'The whole conversation' : `Asked ${part.member}`}
                    </span>
                    <span className="block truncate text-xs text-ink-3">
                      {partDescription(part, status)}
                    </span>
                  </span>
                  {(part.member === null || status !== 'succeeded') && (
                    <RunStatusBadge status={status} dense />
                  )}
                </div>
              );
            })}
          </div>
        </div>
        <div className="min-h-0 min-w-0 flex-1 overflow-auto p-3" data-testid="crew-run-part">
          {selected.member === null ? (
            <>
              <AgentTracePanel runId={runId} stepId={null} events={events ?? []} loading={loading} standalone />
              {answer !== null && (
                <div className="mt-2 flex flex-col" aria-label="The lead’s answer">
                  <AssistantBubble content={answer} />
                </div>
              )}
            </>
          ) : (
            <section>
              <p className="text-sm font-semibold text-ink">What {selected.member} did</p>
              <p className="text-xs text-ink-3">{workSummary(selected)}</p>
              <div className="mt-2 space-y-2">
                <ChecksSummary checks={selected.checks} />
                {selected.items.map((item) => (
                  <TraceItemRow key={itemKey(item)} runId={runId} item={item} />
                ))}
                {selected.result ? (
                  <ReturnedBlock event={selected.result} runId={runId} />
                ) : (
                  <p className="text-sm text-ink-3">
                    {isRunInFlight(runStatus)
                      ? `${selected.member} is still working.`
                      : `${selected.member} didn’t hand anything back to the lead.`}
                  </p>
                )}
              </div>
            </section>
          )}
        </div>
      </div>
    </RunStepsProvider>
  );
}
