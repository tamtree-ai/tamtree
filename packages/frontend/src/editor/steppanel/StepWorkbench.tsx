/**
 * Step Workbench 3.3–3.5 (D10): the drawer a step opens in.
 *
 * Input · Settings · Output side by side, each collapsible to a 40 px spine
 * that keeps its name and a one-line summary (⌘1 / ⌘2 / ⌘3; at least one stays
 * open; the layout is remembered). Settings is the step's existing param panel,
 * unchanged — every node type's params render there — so this component owns
 * only the data either side of it:
 *
 * - **Input** (3.4): what arrives — Schema (type, "seen in N of M items",
 *   array length), Records, JSON — for one item at a time.
 * - **Output** (3.5): what came back in the run on screen — Output, Sent (what
 *   the step sent, or in a dry run would have sent) and Logs, with status,
 *   items, duration and cost.
 */
import { useMutation, useQuery } from '@tanstack/react-query';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import { type ReactNode, useCallback, useEffect, useMemo, useState } from 'react';

import { ItemRecords } from '../../components/runs/runtree/ItemRecords';
import { type TestStepMode, getNodeOutput, getRunSteps, testStep } from '../../lib/flows';
import { cn } from '../../lib/utils';
import type { PinnedData, PinnedItem } from '../types';
import type { UpstreamRef } from '../upstream-ref';
import { useTestWith } from '../use-test-with';
import { type Attempt, recordAttempt, useAttempts } from './attempts';
import { useStepInput } from './InputCard';
import { WorkbenchHeader } from './WorkbenchHeader';
import {
  type PaneId,
  type PaneLayout,
  PANE_SPINE_PX,
  inputShape,
  paneForShortcut,
  readPaneLayout,
  togglePane,
  writePaneLayout,
} from './workbench-layout';

const PANE_LABEL: Record<PaneId, string> = { input: 'Input', settings: 'Settings', output: 'Output' };

export interface StepWorkbenchProps {
  nodeId: string;
  runId?: string;
  upstreamSteps: UpstreamRef[];
  pinnedData?: PinnedData;
  /** The Settings pane: the step's param panel. */
  children: ReactNode;
  /** A first step has no input; the pane says so rather than looking broken. */
  isFirstStep?: boolean;
  /** 4.2: the run controls. Absent (tests, read-only) draws no header. */
  flowId?: string;
  stepName?: string;
  /** The step's params now, for the attempt's config snapshot. */
  params?: Record<string, unknown>;
  hasDownstream?: boolean;
  sideEffecting?: boolean;
  /** The draft as edited, unsaved changes included. */
  getDefinition?: () => unknown;
  /** Continue from here: a real `scope=from` run, started by the editor. */
  onContinue?: (mode: TestStepMode) => void;
}

export function StepWorkbench({
  nodeId,
  runId,
  upstreamSteps,
  pinnedData,
  children,
  isFirstStep,
  flowId,
  stepName,
  params,
  hasDownstream = false,
  sideEffecting = false,
  getDefinition,
  onContinue,
}: StepWorkbenchProps) {
  const [layout, setLayout] = useState<PaneLayout>(readPaneLayout);
  const toggle = useCallback((pane: PaneId) => {
    setLayout((current) => {
      const next = togglePane(current, pane);
      writePaneLayout(next);
      return next;
    });
  }, []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const pane = paneForShortcut(event);
      if (!pane) return;
      event.preventDefault();
      toggle(pane);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [toggle]);

  const input = useStepInput({ upstreamSteps, runId, pinnedData });
  const runOutput = useStepOutput(runId, nodeId);
  const { selection } = useTestWith();
  const attempts = useAttempts(flowId, nodeId);
  const [attemptIndex, setAttemptIndex] = useState(0);
  const [testError, setTestError] = useState<string | null>(null);
  // A new attempt is the one to look at.
  useEffect(() => setAttemptIndex(0), [attempts.length]);
  const shown = attempts[attemptIndex];
  const output = shown ? attemptOutput(shown, attemptIndex, attempts.length) : runOutput;

  const test = useMutation({
    mutationFn: (mode: TestStepMode) =>
      testStep(flowId!, nodeId, {
        mode,
        definition: getDefinition?.() ?? undefined,
        source:
          selection.kind === 'case'
            ? { case_id: selection.caseId }
            : selection.kind === 'run'
              ? { run_id: selection.runId }
              : undefined,
      }),
    onSuccess: (result, mode) => {
      setTestError(null);
      recordAttempt(flowId!, nodeId, {
        mode,
        config: { ...(params ?? {}) },
        source:
          selection.kind === 'case'
            ? `case ${selection.caseId}`
            : selection.kind === 'run'
              ? `run #${selection.runId.slice(-6)}`
              : 'pins',
        result,
      });
      setLayout((current) => (current.output ? current : { ...current, output: true }));
    },
    onError: (error: unknown) =>
      setTestError(error instanceof Error ? error.message : 'The test could not start'),
  });

  const summaries: Record<PaneId, string> = {
    input: isFirstStep
      ? 'first step'
      : input.isLoading
        ? '…'
        : `${input.items.length} item${input.items.length === 1 ? '' : 's'}`,
    settings: '',
    output: output.summary,
  };

  const header =
    flowId !== undefined ? (
      <div className="pointer-events-auto mb-2 flex items-center justify-between gap-3 rounded-lg border border-line-2 bg-surface px-3 py-2 shadow-pop">
        <p className="truncate text-sm font-[750] text-ink-1">{stepName ?? nodeId}</p>
        <WorkbenchHeader
          flowId={flowId}
          nodeId={nodeId}
          stepName={stepName ?? nodeId}
          selection={selection}
          hasDownstream={hasDownstream}
          hasPin={Boolean(pinnedData?.[nodeId]?.length)}
          sideEffecting={sideEffecting}
          testing={test.isPending}
          onTestStep={(mode) => test.mutate(mode)}
          onContinue={onContinue}
        />
      </div>
    ) : null;

  return (
    <div className="flex h-full min-h-0 w-full flex-col">
    {header}
    {testError && (
      <p className="pointer-events-auto mb-2 rounded bg-danger-soft px-3 py-1.5 text-sm text-danger-ink">
        {testError}
      </p>
    )}
    <div className="flex min-h-0 w-full flex-1 gap-2" data-testid="step-workbench">
      {(['input', 'settings', 'output'] as const).map((pane) => (
        <Pane
          key={pane}
          id={pane}
          open={layout[pane]}
          summary={summaries[pane]}
          onToggle={() => toggle(pane)}
          grow={pane === 'settings' ? 1.2 : 1}
        >
          {pane === 'input' ? (
            <InputPane
              items={input.items}
              sourceName={input.source?.name}
              loading={input.isLoading}
              isFirstStep={isFirstStep}
              pinned={input.hasPin}
            />
          ) : pane === 'settings' ? (
            children
          ) : (
            <OutputPane
              state={output}
              hasRun={Boolean(runId) || Boolean(shown)}
              attempt={
                shown
                  ? {
                      index: attemptIndex,
                      total: attempts.length,
                      onOlder: () => setAttemptIndex(Math.min(attemptIndex + 1, attempts.length - 1)),
                      onNewer: () => setAttemptIndex(Math.max(attemptIndex - 1, 0)),
                    }
                  : null
              }
            />
          )}
        </Pane>
      ))}
    </div>
    </div>
  );
}

/** An attempt as the Output pane reads it (4.2/4.4). */
function attemptOutput(attempt: Attempt, index: number, total: number): OutputState {
  const { result } = attempt;
  const count = Object.values(result.ports).reduce((sum, items) => sum + items.length, 0);
  return {
    loading: false,
    ports: result.ports,
    sent: result.sent,
    logs: result.logs,
    status: result.status,
    durationMs: result.duration_ms,
    costUsd: result.cost_usd,
    error: result.error,
    summary: [
      `attempt ${total - index}`,
      result.status === 'succeeded' ? '✓' : result.status === 'failed' ? '✗' : 'needs a run',
      result.dry_run ? 'dry run' : null,
      `${count} item${count === 1 ? '' : 's'}`,
      `${result.duration_ms} ms`,
    ]
      .filter(Boolean)
      .join(' · '),
  };
}

function Pane({
  id,
  open,
  summary,
  onToggle,
  grow,
  children,
}: {
  id: PaneId;
  open: boolean;
  summary: string;
  onToggle: () => void;
  grow: number;
  children: ReactNode;
}) {
  const shortcut = id === 'input' ? '⌘1' : id === 'settings' ? '⌘2' : '⌘3';
  if (!open) {
    return (
      <button
        type="button"
        onClick={onToggle}
        data-testid={`workbench-spine-${id}`}
        title={`Show ${PANE_LABEL[id]} (${shortcut})`}
        style={{ width: PANE_SPINE_PX }}
        className="pointer-events-auto flex h-full shrink-0 flex-col items-center gap-3 rounded-lg border border-line-2 bg-surface py-3 text-xs font-[650] text-ink-2 shadow-pop hover:border-brand"
      >
        <ChevronRight className="h-4 w-4" aria-hidden />
        <span className="[writing-mode:vertical-rl]">{PANE_LABEL[id]}</span>
        {summary && <span className="text-ink-3 [writing-mode:vertical-rl]">{summary}</span>}
      </button>
    );
  }
  return (
    <section
      aria-label={PANE_LABEL[id]}
      data-testid={`workbench-pane-${id}`}
      style={{ flexGrow: grow, flexBasis: 0 }}
      className={cn(
        'pointer-events-auto flex h-full min-h-0 min-w-0 flex-col overflow-hidden rounded-lg',
        id !== 'settings' && 'border border-line-2 bg-surface shadow-pop',
      )}
    >
      {id !== 'settings' && (
        <header className="flex items-center justify-between border-b border-line-2 px-3 py-2">
          <h3 className="text-xs font-[750] uppercase tracking-wide text-ink-2">
            {PANE_LABEL[id]}
            {summary && <span className="ml-2 font-[500] normal-case text-ink-3">{summary}</span>}
          </h3>
          <button
            type="button"
            onClick={onToggle}
            title={`Collapse ${PANE_LABEL[id]} (${shortcut})`}
            aria-label={`Collapse ${PANE_LABEL[id]}`}
            className="rounded p-1 text-ink-3 hover:bg-surface-2 hover:text-ink-1"
          >
            <ChevronLeft className="h-4 w-4" aria-hidden />
          </button>
        </header>
      )}
      <div className={cn('min-h-0 flex-1', id !== 'settings' && 'overflow-auto p-3')}>{children}</div>
    </section>
  );
}

function Tabs<T extends string>({
  tabs,
  value,
  onChange,
}: {
  tabs: readonly T[];
  value: T;
  onChange: (tab: T) => void;
}) {
  return (
    <div role="tablist" className="mb-3 flex gap-1 rounded-md bg-surface-2 p-0.5 text-xs">
      {tabs.map((tab) => (
        <button
          key={tab}
          type="button"
          role="tab"
          aria-selected={tab === value}
          onClick={() => onChange(tab)}
          className={cn(
            'flex-1 rounded px-2 py-1 font-[650] capitalize',
            tab === value ? 'bg-surface text-ink-1 shadow-sm' : 'text-ink-3 hover:text-ink-1',
          )}
        >
          {tab}
        </button>
      ))}
    </div>
  );
}

const INPUT_TABS = ['schema', 'records', 'json'] as const;

function InputPane({
  items,
  sourceName,
  loading,
  isFirstStep,
  pinned,
}: {
  items: PinnedItem[];
  sourceName?: string;
  loading: boolean;
  isFirstStep?: boolean;
  pinned: boolean;
}) {
  const [tab, setTab] = useState<(typeof INPUT_TABS)[number]>('schema');
  const [index, setIndex] = useState(0);
  useEffect(() => setIndex((current) => (current < items.length ? current : 0)), [items.length]);
  const shape = useMemo(() => inputShape(items), [items]);

  if (isFirstStep) {
    return (
      <p className="text-sm text-ink-3">
        This is the first step: its data is the trigger's test data, set from Test with.
      </p>
    );
  }
  if (loading) return <p className="text-sm text-ink-3">Loading the input…</p>;
  if (items.length === 0) {
    return (
      <p className="text-sm text-ink-3">
        No input yet. Run the flow, open a past run, or test the step before this one.
      </p>
    );
  }
  const item = items[index];
  return (
    <div className="flex flex-col gap-2 text-sm">
      <Tabs tabs={INPUT_TABS} value={tab} onChange={setTab} />
      <div className="flex items-center justify-between text-xs text-ink-3">
        <span>
          {items.length} item{items.length === 1 ? '' : 's'}
          {sourceName ? ` · from "${sourceName}"` : ''}
          {pinned ? ' · pinned' : ''}
        </span>
        {tab !== 'schema' && items.length > 1 && (
          <span className="flex items-center gap-1" data-testid="input-item-stepper">
            <button
              type="button"
              aria-label="Previous item"
              disabled={index === 0}
              onClick={() => setIndex(index - 1)}
              className="rounded px-1 disabled:opacity-40"
            >
              ◂
            </button>
            item {index + 1}/{items.length}
            <button
              type="button"
              aria-label="Next item"
              disabled={index >= items.length - 1}
              onClick={() => setIndex(index + 1)}
              className="rounded px-1 disabled:opacity-40"
            >
              ▸
            </button>
          </span>
        )}
      </div>
      {tab === 'schema' && (
        <table className="w-full text-xs" data-testid="input-schema">
          <tbody>
            {shape.map((field) => (
              <tr key={field.name} className="border-b border-line-1 last:border-0">
                <td className="py-1 pr-2 font-mono text-ink-1">{field.name}</td>
                <td className="py-1 pr-2 text-ink-3">
                  {field.types.join(' | ')}
                  {field.length !== undefined ? `[${field.length}]` : ''}
                </td>
                <td className="py-1 pr-2 text-ink-3">
                  {field.seen < items.length ? `seen in ${field.seen} of ${items.length}` : ''}
                </td>
                <td className="max-w-[12rem] truncate py-1 font-mono text-ink-2">
                  {typeof field.sample === 'string' ? field.sample : JSON.stringify(field.sample)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {tab === 'records' && (
        <ItemRecords items={[item]} startIndex={index + 1} label="Input item" />
      )}
      {tab === 'json' && (
        <pre className="overflow-auto whitespace-pre-wrap break-all rounded bg-surface-2 p-2 font-mono text-xs">
          {JSON.stringify(item.json ?? {}, null, 2)}
        </pre>
      )}
    </div>
  );
}

interface OutputState {
  loading: boolean;
  ports: Record<string, Array<{ json: Record<string, unknown> }>>;
  sent: Record<string, unknown> | null;
  logs: string[] | null;
  status: string | null;
  durationMs: number | null;
  costUsd: number | null;
  error?: string | null;
  summary: string;
}

function useStepOutput(runId: string | undefined, nodeId: string): OutputState {
  const output = useQuery({
    queryKey: ['node-output', runId, nodeId],
    queryFn: () => getNodeOutput(runId!, nodeId),
    enabled: Boolean(runId),
    retry: false,
  });
  const steps = useQuery({
    queryKey: ['run-steps', runId],
    queryFn: () => getRunSteps(runId!),
    enabled: Boolean(runId),
  });
  const step = steps.data?.items.find((row) => row.node_id === nodeId);
  const ports = output.data?.ports ?? {};
  const count = Object.values(ports).reduce((total, items) => total + items.length, 0);
  const status = step?.status ?? null;
  const parts: string[] = [];
  if (status === 'succeeded') parts.push('✓');
  if (status === 'failed') parts.push('✗ failed');
  if (output.data) parts.push(`${count} item${count === 1 ? '' : 's'}`);
  if (step?.duration_ms != null) parts.push(`${step.duration_ms} ms`);
  return {
    loading: output.isLoading,
    ports,
    sent: output.data?.sent ?? null,
    logs: step?.logs ?? null,
    status,
    durationMs: step?.duration_ms ?? null,
    costUsd: step?.cost_usd ?? null,
    summary: runId ? parts.join(' · ') : 'not run',
  };
}

const OUTPUT_TABS = ['output', 'sent', 'logs'] as const;

interface AttemptNav {
  index: number;
  total: number;
  onOlder: () => void;
  onNewer: () => void;
}

function OutputPane({
  state,
  hasRun,
  attempt,
}: {
  state: OutputState;
  hasRun: boolean;
  attempt: AttemptNav | null;
}) {
  const [tab, setTab] = useState<(typeof OUTPUT_TABS)[number]>('output');
  if (!hasRun) {
    return (
      <p className="text-sm text-ink-3">
        Nothing yet. Test this step, or open a run with Test with, to see what it produces.
      </p>
    );
  }
  if (state.loading) return <p className="text-sm text-ink-3">Loading the output…</p>;
  const ports = Object.entries(state.ports);
  const dryRun = Boolean(state.sent && state.sent.dry_run);
  return (
    <div className="flex flex-col gap-2 text-sm">
      <Tabs tabs={OUTPUT_TABS} value={tab} onChange={setTab} />
      {attempt && (
        <p className="flex items-center gap-1 text-xs text-ink-3" data-testid="attempt-nav">
          <button
            type="button"
            aria-label="Older attempt"
            disabled={attempt.index >= attempt.total - 1}
            onClick={attempt.onOlder}
            className="rounded px-1 disabled:opacity-40"
          >
            ◂
          </button>
          attempt {attempt.total - attempt.index} of {attempt.total}
          <button
            type="button"
            aria-label="Newer attempt"
            disabled={attempt.index === 0}
            onClick={attempt.onNewer}
            className="rounded px-1 disabled:opacity-40"
          >
            ▸
          </button>
        </p>
      )}
      {state.error && (
        <p className="rounded bg-danger-soft px-2 py-1 text-xs text-danger-ink">{state.error}</p>
      )}
      <p className="text-xs text-ink-3" data-testid="output-status">
        {[
          state.status === 'succeeded'
            ? '✓ Succeeded'
            : state.status === 'failed'
              ? '✗ Failed'
              : state.status === 'needs_run'
                ? 'Needs a real run'
                : state.status,
          dryRun ? 'Dry run' : null,
          state.durationMs != null ? `${state.durationMs} ms` : null,
          state.costUsd != null ? `$${state.costUsd.toFixed(4)}` : null,
        ]
          .filter(Boolean)
          .join(' · ')}
      </p>
      {tab === 'output' &&
        (ports.length === 0 ? (
          <p className="text-sm text-ink-3">This step emitted nothing in that run.</p>
        ) : (
          ports.map(([port, items]) => (
            <div key={port}>
              {ports.length > 1 && (
                <p className="mb-1 text-xs font-[650] text-ink-2">
                  {port} · {items.length} item{items.length === 1 ? '' : 's'}
                </p>
              )}
              <ItemRecords items={items as PinnedItem[]} label={`Output on ${port}`} />
            </div>
          ))
        ))}
      {tab === 'sent' &&
        (state.sent ? (
          <pre
            className="overflow-auto whitespace-pre-wrap break-all rounded bg-surface-2 p-2 font-mono text-xs"
            data-testid="output-sent"
          >
            {JSON.stringify(state.sent, null, 2)}
          </pre>
        ) : (
          <p className="text-sm text-ink-3">This step reported nothing it sent.</p>
        ))}
      {tab === 'logs' &&
        (state.logs && state.logs.length > 0 ? (
          <pre className="overflow-auto whitespace-pre-wrap rounded bg-surface-2 p-2 font-mono text-xs">
            {state.logs.join('\n')}
          </pre>
        ) : (
          <p className="text-sm text-ink-3">No logs.</p>
        ))}
    </div>
  );
}
