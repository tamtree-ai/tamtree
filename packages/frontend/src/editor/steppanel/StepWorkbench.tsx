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
import { useMutation, useQueries, useQuery } from '@tanstack/react-query';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import { type ReactNode, useCallback, useEffect, useMemo, useState } from 'react';

import { ItemRecords } from '../../components/runs/runtree/ItemRecords';
import { type TestStepMode, getNodeOutput, getRunSteps, testStep } from '../../lib/flows';
import { cn } from '../../lib/utils';
import { FIELD_DRAG_MIME } from '../insertpicker/catalog';
import type { PinnedData, PinnedItem } from '../types';
import type { InboundSource } from './MergeInputsCard';
import type { UpstreamRef } from '../upstream-ref';
import { effectiveSelection, useDefaultCase } from '../use-default-case';
import { useTestWith } from '../use-test-with';
import { type Attempt, recordAttempt, useAttempts } from './attempts';
import { useStepInput } from './InputCard';
import { WorkbenchHeader } from './WorkbenchHeader';
import { AgentActions } from './AgentActions';
import { CaseControls } from './CaseControls';
import { CaseStrip } from './CaseStrip';
import { RunBannerSlotContext } from './run-banner-slot';
import { type DiffLine, describeLine, diffValues, shapeDiff } from './attempt-diff';
import {
  type Rail,
  type RailStep,
  carriedInput,
  carryInput,
  railDirection,
  useCarriedInput,
} from './step-rail';
import {
  type PaneId,
  type PaneLayout,
  PANE_SPINE_PX,
  type ShapeDelta,
  describeDelta,
  inputFieldRef,
  inputShape,
  JSON_PREVIEW_LIMIT,
  jsonPreview,
  paneForShortcut,
  samplePreview,
  shapeDelta,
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
  /** 4.3: the steps either side, and how to move to one. */
  rail?: Rail;
  onMoveTo?: (nodeId: string) => void;
  /** 4.4: put an attempt's config back on the step, as one undo entry. */
  onRestoreConfig?: (params: Record<string, unknown>) => void;
  /** 5.1: write the draft's pin for this step (no test case selected). */
  onPinChange?: (items: PinnedItem[] | null) => void;
  /** 3.4: the edges landing on this step, by input port, for a join. */
  inboundSources?: InboundSource[];
  /** 6.1: edited since the open run; a step feeding it was. */
  changedSinceRun?: boolean;
  inputStale?: boolean;
  onRefreshInput?: (sourceNodeId: string) => void;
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
  rail,
  onMoveTo,
  onRestoreConfig,
  onPinChange,
  changedSinceRun = false,
  inputStale = false,
  onRefreshInput,
  inboundSources = [],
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

  const stepInput = useStepInput({ upstreamSteps, runId, pinnedData });
  // 4.3 (D11): the previous step's attempt, carried here by the rail, is
  // this step's input until something else is chosen.
  const carried = useCarriedInput(flowId, nodeId);
  const input = carried
    ? {
        ...stepInput,
        items: carried.items as unknown as PinnedItem[],
        hasPin: false,
        isLoading: false,
        source: { ...(stepInput.source ?? { id: carried.from }), name: carried.from },
      }
    : stepInput;
  const runOutput = useStepOutput(runId, nodeId);
  const joinPorts = useJoinInputs(inboundSources, rail, runId, pinnedData);
  // What a Test step is tested on, by input port, kept with the attempt so
  // Save as test case can pin it on the steps feeding this one.
  const testedInputs: Record<string, Array<Record<string, unknown>>> | undefined = carried
    ? { main: carried.items }
    : joinPorts
      ? Object.fromEntries(
          Object.entries(joinPorts).map(([port, entry]) => [
            port,
            entry.items as unknown as Array<Record<string, unknown>>,
          ]),
        )
      : input.items.length > 0
        ? { main: input.items as unknown as Array<Record<string, unknown>> }
        : undefined;
  const { selection: chosen } = useTestWith();
  // 6.2 (D12): nothing chosen means the flow's Default case, when it has one.
  const selection = effectiveSelection(chosen, useDefaultCase(flowId));
  const attempts = useAttempts(flowId, nodeId);
  const [attemptIndex, setAttemptIndex] = useState(0);
  const [testError, setTestError] = useState<string | null>(null);
  // 5.4: where ParamPanel portals its run banner; absent while Output is collapsed.
  const [bannerSlot, setBannerSlot] = useState<HTMLElement | null>(null);
  // A new attempt is the one to look at.
  useEffect(() => setAttemptIndex(0), [attempts.length]);
  const shown = attempts[attemptIndex];
  const output = shown ? attemptOutput(shown, attemptIndex, attempts.length) : runOutput;

  const test = useMutation({
    mutationFn: (mode: TestStepMode) =>
      testStep(flowId!, nodeId, {
        mode,
        ...(carried ? { inputs: { main: carried.items } } : {}),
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
        inputs: testedInputs,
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

  /** Move along the rail. Forward, the newest attempt rides along as the next
   *  step's input — the items it routed down that edge's port. */
  const moveTo = useCallback(
    (target: RailStep, direction: 'previous' | 'next') => {
      if (!onMoveTo) return;
      const latest = attempts[0];
      if (direction === 'next' && flowId && latest && latest.result.status === 'succeeded') {
        carryInput(flowId, target.id, {
          from: nodeId,
          dryRun: latest.result.dry_run,
          items: (latest.result.ports[target.port] ?? []) as Array<Record<string, unknown>>,
        });
      }
      onMoveTo(target.id);
    },
    [attempts, flowId, nodeId, onMoveTo],
  );

  useEffect(() => {
    if (!rail || !onMoveTo) return undefined;
    const onKey = (event: KeyboardEvent) => {
      const direction = railDirection(event);
      const target = direction ? rail[direction][0] : undefined;
      if (!direction || !target) return;
      event.preventDefault();
      moveTo(target, direction);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [rail, onMoveTo, moveTo]);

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

  // The run banner is about the open run; while Output shows an attempt it
  // would sit above a different result, so it stays in Settings then.
  return (
    <RunBannerSlotContext.Provider value={layout.output && !shown ? bannerSlot : null}>
    <div className="flex h-full min-h-0 w-full flex-col">
    {header}
    {rail && onMoveTo && (rail.previous.length > 0 || rail.next.length > 0) && (
      <RailBar
        flowId={flowId}
        current={stepName ?? nodeId}
        rail={rail}
        latestStatus={attempts[0]?.result.status}
        onMove={moveTo}
      />
    )}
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
            <>
            {inputStale && !carried && (
              <div className="mb-2 flex items-center justify-between gap-2 rounded bg-warning-soft px-2 py-1.5 text-xs text-warning-ink" data-testid="input-stale">
                <span>⟳ A step before this one changed since this run.</span>
                {onRefreshInput && input.source && (
                  <button
                    type="button"
                    className="font-[650] underline"
                    onClick={() => onRefreshInput(input.source!.id)}
                  >
                    Refresh input
                  </button>
                )}
              </div>
            )}
            <InputPane
              items={input.items}
              sourceName={
                carried
                  ? `${carried.dryRun ? 'a dry run' : 'an attempt'} of ${carried.from}`
                  : input.source?.name
              }
              loading={input.isLoading}
              isFirstStep={isFirstStep}
              pinned={input.hasPin}
              ports={carried ? undefined : joinPorts}
              sourceId={carried ? carried.from : input.source?.id}
              sourcePort={
                rail?.previous.find((step) => step.id === (carried ? carried.from : input.source?.id))
                  ?.port
              }
            />
            </>
          ) : pane === 'settings' ? (
            children
          ) : (
            <>
            <div ref={setBannerSlot} className="mb-2 empty:hidden" data-testid="run-banner-slot" />
            <OutputPane
              changedSinceRun={changedSinceRun && !shown}
              delta={shapeDelta(input.items, output.ports.main ?? [])}
              controls={
                flowId ? (
                  <>
                  <CaseControls
                    flowId={flowId}
                    nodeId={nodeId}
                    selection={selection}
                    attempt={shown}
                    runId={runId}
                    ports={output.ports}
                    draftPin={pinnedData?.[nodeId]}
                    onDraftPinChange={onPinChange}
                  />
                  <AgentActions
                    flowId={flowId}
                    nodeId={nodeId}
                    params={params ?? {}}
                    inputItems={input.items as unknown as Array<Record<string, unknown>>}
                    output={Object.values(output.ports)[0]?.map((item) => item.json) ?? null}
                    sent={output.sent}
                    error={output.error ?? null}
                    getDefinition={getDefinition}
                    onAccept={onRestoreConfig}
                  />
                  </>
                ) : null
              }
              nextStep={
                shown && rail?.next[0] && onMoveTo ? () => moveTo(rail.next[0], 'next') : undefined
              }
              state={output}
              hasRun={Boolean(runId) || Boolean(shown)}
              attempt={
                shown
                  ? {
                      current: shown,
                      previous: attempts[attemptIndex + 1],
                      onRestore: onRestoreConfig ? () => onRestoreConfig(shown.config) : undefined,
                      index: attemptIndex,
                      total: attempts.length,
                      onOlder: () => setAttemptIndex(Math.min(attemptIndex + 1, attempts.length - 1)),
                      onNewer: () => setAttemptIndex(Math.max(attemptIndex - 1, 0)),
                    }
                  : null
              }
            />
            </>
          )}
        </Pane>
      ))}
    </div>
    {flowId && <CaseStrip flowId={flowId} getDefinition={getDefinition} />}
    </div>
    </RunBannerSlotContext.Provider>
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
  items: mainItems,
  sourceName,
  loading,
  isFirstStep,
  pinned,
  ports,
  sourceId,
  sourcePort,
}: {
  items: PinnedItem[];
  sourceName?: string;
  loading: boolean;
  isFirstStep?: boolean;
  pinned: boolean;
  /** 3.4: a join's items per input port; one tab each. */
  ports?: Record<string, JoinPort>;
  /** 3.4: the step the items come from, and its port — what a dragged or
   *  copied field references. */
  sourceId?: string;
  sourcePort?: string;
}) {
  const portNames = ports ? Object.keys(ports) : [];
  const [port, setPort] = useState<string | null>(null);
  const activePort = port && portNames.includes(port) ? port : (portNames[0] ?? null);
  const items = activePort && ports ? ports[activePort].items : mainItems;
  const refSource =
    activePort && ports
      ? { id: ports[activePort].from[0], port: ports[activePort].fromPorts[0] }
      : sourceId
        ? { id: sourceId, port: sourcePort }
        : null;
  const [tab, setTab] = useState<(typeof INPUT_TABS)[number]>('schema');
  const [index, setIndex] = useState(0);
  const [copied, setCopied] = useState<string | null>(null);
  useEffect(() => setIndex((current) => (current < items.length ? current : 0)), [items.length]);
  const shape = useMemo(
    () => inputShape(items).map((field) => ({ ...field, preview: samplePreview(field.sample) })),
    [items],
  );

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
      {portNames.length > 1 && (
        <div role="tablist" aria-label="Input ports" className="flex flex-wrap gap-1" data-testid="input-ports">
          {portNames.map((name) => (
            <button
              key={name}
              type="button"
              role="tab"
              aria-selected={name === activePort}
              onClick={() => setPort(name)}
              className={cn(
                'rounded-full border px-2 py-0.5 text-xs',
                name === activePort ? 'border-brand text-brand-ink' : 'border-line-2 text-ink-2',
              )}
            >
              {name} · {ports![name].items.length}
              <span className="text-ink-3"> from {ports![name].from.join(', ')}</span>
            </button>
          ))}
        </div>
      )}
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
        <div
          role="list"
          className="grid grid-cols-[auto_auto_auto_minmax(0,1fr)] text-xs"
          data-testid="input-schema"
        >
            {shape.map((field) => {
              const ref = refSource ? inputFieldRef(refSource.id, refSource.port, field.name) : null;
              return (
              <div
                key={field.name}
                role="listitem"
                className="col-span-4 grid grid-cols-subgrid border-b border-line-1 last:border-0"
              >
                <span className="py-1 pr-2 font-mono text-ink-1">
                  {ref ? (
                    <button
                      type="button"
                      draggable
                      onDragStart={(event) => {
                        event.dataTransfer.setData(FIELD_DRAG_MIME, ref.key);
                        event.dataTransfer.setData('text/plain', ref.text);
                        event.dataTransfer.effectAllowed = 'copy';
                      }}
                      onClick={() => {
                        void navigator.clipboard?.writeText(ref.text);
                        setCopied(field.name);
                      }}
                      title={`Drag into a field, or click to copy ${ref.text}`}
                      className="cursor-grab rounded px-0.5 text-left hover:bg-surface-2"
                      data-testid="input-field"
                    >
                      {field.name}
                      {copied === field.name && <span className="ml-1 font-sans text-ink-3">copied</span>}
                    </button>
                  ) : (
                    field.name
                  )}
                </span>
                <span className="py-1 pr-2 text-ink-3">
                  {field.types.join(' | ')}
                  {field.length !== undefined ? `[${field.length}]` : ''}
                </span>
                <span className="py-1 pr-2 text-ink-3">
                  {field.seen < items.length ? `seen in ${field.seen} of ${items.length}` : ''}
                </span>
                <span className="truncate py-1 font-mono text-ink-2">{field.preview}</span>
              </div>
              );
            })}
        </div>
      )}
      {tab === 'records' && (
        <ItemRecords items={[item]} startIndex={index + 1} label="Input item" />
      )}
      {tab === 'json' && <JsonView value={item.json} />}
    </div>
  );
}

/** 3.4: an item's JSON, cut at `JSON_PREVIEW_LIMIT` characters so a large
 *  payload stays responsive; "Show all" renders the rest on request. */
function JsonView({ value }: { value: unknown }) {
  const [all, setAll] = useState(false);
  useEffect(() => setAll(false), [value]);
  const preview = useMemo(
    () => jsonPreview(value, all ? Number.POSITIVE_INFINITY : JSON_PREVIEW_LIMIT),
    [value, all],
  );
  return (
    <>
      <pre
        className="overflow-auto whitespace-pre-wrap break-all rounded bg-surface-2 p-2 font-mono text-xs"
        data-testid="input-json"
      >
        {preview.text}
      </pre>
      {preview.truncated && (
        <button
          type="button"
          onClick={() => setAll(true)}
          className="self-start text-xs font-[650] text-brand-ink underline"
        >
          Show all ({Math.round(preview.full / 1024).toLocaleString()} KB)
        </button>
      )}
    </>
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

const OUTPUT_TABS = ['output', 'sent', 'logs', 'Δ'] as const;

interface AttemptNav {
  current: Attempt;
  previous?: Attempt;
  onRestore?: () => void;
  index: number;
  total: number;
  onOlder: () => void;
  onNewer: () => void;
}

function OutputPane({
  state,
  hasRun,
  attempt,
  nextStep,
  controls,
  changedSinceRun,
  delta,
}: {
  state: OutputState;
  hasRun: boolean;
  attempt: AttemptNav | null;
  nextStep?: () => void;
  controls?: ReactNode;
  changedSinceRun?: boolean;
  delta?: ShapeDelta | null;
}) {
  const [tab, setTab] = useState<(typeof OUTPUT_TABS)[number]>('output');
  if (!hasRun) {
    return (
      <div className="flex flex-col gap-2">
        {controls}
        <p className="text-sm text-ink-3">
          Nothing yet. Test this step, or open a run with Test with, to see what it produces.
        </p>
      </div>
    );
  }
  if (state.loading) return <p className="text-sm text-ink-3">Loading the output…</p>;
  const ports = Object.entries(state.ports);
  const dryRun = Boolean(state.sent && state.sent.dry_run);
  return (
    <div className="flex flex-col gap-2 text-sm">
      {controls}
      {changedSinceRun && (
        <p className="rounded bg-warning-soft px-2 py-1 text-xs text-warning-ink" data-testid="changed-since-run">
          ⟳ Changed since this run: this output is not what the step would produce now. Test step to see.
        </p>
      )}
      <Tabs tabs={OUTPUT_TABS} value={tab} onChange={setTab} />
      {delta && (
        <p className="text-xs text-ink-3" data-testid="shape-delta">
          {describeDelta(delta)}
        </p>
      )}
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
      {nextStep && state.status === 'succeeded' && (
        <button
          type="button"
          onClick={nextStep}
          className="self-end text-xs font-[650] text-brand-ink hover:underline"
          data-testid="open-next-step"
        >
          Open next step →
        </button>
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
      {tab === 'Δ' && <DeltaView attempt={attempt} />}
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


/** 4.3: ◂ previous · current · next ▸. A branch or join is a choice by port. */
function RailBar({
  flowId,
  current,
  rail,
  latestStatus,
  onMove,
}: {
  flowId?: string;
  current: string;
  rail: Rail;
  latestStatus?: string;
  onMove: (target: RailStep, direction: 'previous' | 'next') => void;
}) {
  const side = (direction: 'previous' | 'next') => {
    const steps = rail[direction];
    if (steps.length === 0) return <span className="text-xs text-ink-3">{direction === 'previous' ? 'start' : 'end'}</span>;
    return (
      <span className="flex flex-wrap items-center gap-1">
        {steps.map((step) => {
          const ready = direction === 'next' && carriedInput(flowId, step.id) !== undefined;
          return (
            <button
              key={`${step.id}:${step.port}`}
              type="button"
              onClick={() => onMove(step, direction)}
              title={`${direction === 'previous' ? 'Previous' : 'Next'} step (⌥${direction === 'previous' ? '[' : ']'})`}
              className="rounded-full border border-line-2 px-2 py-0.5 text-xs font-[650] text-ink-2 hover:border-brand hover:text-brand-ink"
              data-testid={`rail-${direction}`}
            >
              {direction === 'previous' ? '◂ ' : ''}
              {step.id}
              {step.port !== 'main' && <span className="text-ink-3"> · {step.port}</span>}
              {ready && <span className="text-success-ink"> · input ready</span>}
              {direction === 'next' ? ' ▸' : ''}
            </button>
          );
        })}
      </span>
    );
  };
  return (
    <nav
      aria-label="Step rail"
      className="pointer-events-auto mb-2 flex items-center justify-between gap-3 rounded-lg border border-line-2 bg-surface px-3 py-1.5 shadow-pop"
    >
      {side('previous')}
      <span className="truncate text-xs font-[750] text-ink-1">
        ● {current}
        {latestStatus === 'succeeded' && <span className="text-success-ink"> ✓</span>}
        {latestStatus === 'failed' && <span className="text-danger-ink"> ✗</span>}
      </span>
      {side('next')}
    </nav>
  );
}


/** 4.4 (G9): what changed since the attempt before this one. */
function DeltaView({ attempt }: { attempt: AttemptNav | null }) {
  if (!attempt) return <p className="text-sm text-ink-3">Test the step to compare attempts.</p>;
  const { current, previous } = attempt;
  if (!previous) return <p className="text-sm text-ink-3">This is the first attempt.</p>;
  const sections: Array<[string, DiffLine[]]> = [
    ['Config', diffValues(previous.config, current.config)],
    ['Output', diffValues(previous.result.ports, current.result.ports)],
    ['Sent', diffValues(previous.result.sent ?? {}, current.result.sent ?? {})],
    ['Shape', shapeDiff(previous.result.ports, current.result.ports)],
  ];
  return (
    <div className="flex flex-col gap-3 text-xs" data-testid="attempt-delta">
      <p className="text-ink-3">
        Attempt {attempt.total - attempt.index} against attempt {attempt.total - attempt.index - 1}
      </p>
      {sections.map(([title, lines]) => (
        <section key={title}>
          <h4 className="mb-1 font-[750] text-ink-2">{title}</h4>
          {lines.length === 0 ? (
            <p className="text-ink-3">No change.</p>
          ) : (
            <ul className="flex flex-col gap-0.5 font-mono">
              {lines.slice(0, 40).map((line) => (
                <li
                  key={`${line.kind}:${line.path}`}
                  className={
                    line.kind === 'added'
                      ? 'text-success-ink'
                      : line.kind === 'removed'
                        ? 'text-danger-ink'
                        : 'text-ink-1'
                  }
                >
                  {describeLine(line)}
                </li>
              ))}
            </ul>
          )}
        </section>
      ))}
      {attempt.onRestore && (
        <button
          type="button"
          onClick={attempt.onRestore}
          className="self-start rounded border border-line-2 px-2 py-1 font-[650] text-ink-2 hover:border-brand"
          data-testid="restore-config"
        >
          Restore this config
        </button>
      )}
    </div>
  );
}


/** 3.4: one input port of a join — its source steps (and the port each sends
 *  on) and the items they send. */
interface JoinPort {
  from: string[];
  fromPorts: string[];
  items: PinnedItem[];
}

/** 3.4: a join's inputs by port — each source's items on the port they land
 *  on, from the open run's outputs, else the source's pin. Only for a step
 *  with more than one input port wired; one port reads as before. */
function useJoinInputs(
  inbound: InboundSource[],
  rail: Rail | undefined,
  runId: string | undefined,
  pinnedData: PinnedData | undefined,
): Record<string, JoinPort> | undefined {
  const ports = new Set(inbound.map((source) => source.port));
  const isJoin = ports.size > 1;
  const outputs = useQueries({
    queries: (isJoin ? inbound : []).map((source) => ({
      queryKey: ['node-output', runId, source.from],
      queryFn: () => getNodeOutput(runId!, source.from),
      enabled: Boolean(runId),
      retry: false,
    })),
  });
  if (!isJoin) return undefined;
  const result: Record<string, JoinPort> = {};
  inbound.forEach((source, index) => {
    const fromPort = rail?.previous.find((step) => step.id === source.from)?.port ?? 'main';
    const recorded = outputs[index]?.data?.ports[fromPort] as PinnedItem[] | undefined;
    const items = recorded ?? pinnedData?.[source.from] ?? [];
    const entry = (result[source.port] ??= { from: [], fromPorts: [], items: [] });
    entry.from.push(source.from);
    entry.fromPorts.push(fromPort);
    entry.items.push(...items);
  });
  return result;
}
