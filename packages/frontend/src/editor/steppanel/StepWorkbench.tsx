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
import type { Catalog } from '../insertpicker/catalog';
import { buildExpressionCatalog, VARIABLES_GROUP_ID } from '../insertpicker/expression-adapter';
import { InsertPanel } from '../insertpicker/InsertPicker';
import { expressionInsertStrategy } from '../insertpicker/insert-strategy';
import { refKey } from '../pill-types';
import { TestWithMenu } from '../TestWithMenu';
import { upstreamPorts } from '../upstream-ref';
import { useStepContracts } from '../use-step-contract';
import type { VariableSpec } from '../types';
import { InsertTargetProvider, useInsertTarget } from './insert-target';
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
  inputFieldRef,
  JSON_PREVIEW_LIMIT,
  jsonPreview,
  paneForShortcut,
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
  /** The flow's variables, for the Input pane's Variables group — the same
   *  catalogue an `{ } Insert data` chip opens. */
  variables?: readonly VariableSpec[];
  onEditVariables?: () => void;
  /** A trigger starts the flow: nothing flows into it, so its Input pane
   *  starts collapsed rather than taking a third of the drawer to say so. */
  isTrigger?: boolean;
  /** For Test with's "Generate from the trigger's schema". */
  triggerSchema?: Record<string, unknown> | null;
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
  variables,
  onEditVariables,
  isTrigger = false,
  triggerSchema: triggerSchemaProp,
}: StepWorkbenchProps) {
  const triggerSchema = useMemo(
    () => triggerSchemaProp ?? draftTriggerSchema(getDefinition?.()),
    // The draft's schema, read once per step opened.
    [triggerSchemaProp, nodeId],
  );
  const [storedLayout, setLayout] = useState<PaneLayout>(readPaneLayout);
  // A step with nothing wired in has no input to show: its Input pane starts
  // as a spine, opened only on request and never written to the remembered
  // layout (the next step with an input should still get its pane).
  const [emptyInputOpen, setEmptyInputOpen] = useState(false);
  const layout: PaneLayout = isFirstStep ? { ...storedLayout, input: emptyInputOpen } : storedLayout;
  const toggle = useCallback(
    (pane: PaneId) => {
      if (pane === 'input' && isFirstStep) {
        setEmptyInputOpen((open) => !open);
        return;
      }
      setLayout((current) => {
        const next = togglePane(current, pane);
        writePaneLayout(next);
        return next;
      });
    },
    [isFirstStep],
  );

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
  const fields = useInputCatalog({ flowId, runId, upstreamSteps, variables, onEditVariables });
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
      ? isTrigger
        ? 'trigger · no input'
        : 'nothing wired in'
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

  const railShown = Boolean(rail && onMoveTo && (rail.previous.length > 0 || rail.next.length > 0));
  const stepTitle = railShown ? (
    <RailBar
      flowId={flowId}
      current={stepName ?? nodeId}
      rail={rail!}
      latestStatus={attempts[0]?.result.status}
      onMove={moveTo}
    />
  ) : (
    <p className="truncate text-sm font-[750] text-ink-1">{stepName ?? nodeId}</p>
  );
  // One bar: where you are on the flow, what data the test uses, and the
  // run controls. The rail used to be a second bar under this one, and the
  // Settings card a third place naming the step and its neighbours.
  const header =
    flowId !== undefined ? (
      <div className="pointer-events-auto mb-2 flex items-center justify-between gap-3 rounded-lg border border-line-2 bg-surface px-3 py-2 shadow-pop">
        <div className="min-w-0 flex-1">{stepTitle}</div>
        <div className="flex shrink-0 items-center gap-2">
        <TestWithMenu flowId={flowId} triggerSchema={triggerSchema} />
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
      </div>
    ) : railShown ? (
      <div className="pointer-events-auto mb-2 rounded-lg border border-line-2 bg-surface px-3 py-2 shadow-pop">
        {stepTitle}
      </div>
    ) : null;

  // The run banner is about the open run; while Output shows an attempt it
  // would sit above a different result, so it stays in Settings then.
  return (
    <InsertTargetProvider resetKey={nodeId}>
    <RunBannerSlotContext.Provider value={layout.output && !shown ? bannerSlot : null}>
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
              isTrigger={isTrigger}
              flowId={flowId}
              catalog={fields.catalog}
              catalogLoading={fields.loading}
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
    </InsertTargetProvider>
  );
}

/** The trigger's declared input schema, from the draft — what Test with's
 *  "Generate from the trigger's schema" builds a payload from. */
function draftTriggerSchema(definition: unknown): Record<string, unknown> | null {
  const nodes = (definition as { nodes?: Array<{ params?: Record<string, unknown> }> } | undefined)?.nodes;
  const schema = nodes?.find(
    (node) => typeof node.params?.input_schema === 'object' && node.params.input_schema !== null,
  )?.params?.input_schema;
  return (schema as Record<string, unknown> | undefined) ?? null;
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

const INPUT_TABS = ['fields', 'records', 'json'] as const;

function InputPane({
  items: mainItems,
  sourceName,
  loading,
  isFirstStep,
  isTrigger,
  flowId,
  catalog,
  catalogLoading,
  pinned,
  ports,
  sourceId,
  sourcePort,
}: {
  items: PinnedItem[];
  sourceName?: string;
  loading: boolean;
  isFirstStep?: boolean;
  isTrigger?: boolean;
  flowId?: string;
  /** Everything this step can read — every step before it, nearest first,
   *  and the flow's variables: the insert picker's own catalogue. */
  catalog: Catalog;
  catalogLoading: boolean;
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
  const [tab, setTab] = useState<(typeof INPUT_TABS)[number]>('fields');
  const target = useInsertTarget();
  const [index, setIndex] = useState(0);
  useEffect(() => setIndex((current) => (current < items.length ? current : 0)), [items.length]);

  if (isFirstStep) {
    return (
      <p className="text-sm text-ink-3" data-testid="input-none">
        {isTrigger
          ? 'A trigger starts the flow, so nothing flows into it. What it hands the next step is its test data: set it in Settings, see it in Output.'
          : 'Nothing is wired into this step yet, so it receives no data. Connect a step before it.'}
      </p>
    );
  }
  const item = items[index];
  const noItems = (
    <p className="text-sm text-ink-3">
      {loading
        ? 'Loading the input…'
        : 'No items yet. Test the step before this one, pick a past run in Test with, or pin its output. Fields shows what each step is declared to send.'}
    </p>
  );
  return (
    <div className="flex h-full min-h-0 flex-col gap-2 text-sm">
      {portNames.length > 1 && tab !== 'fields' && (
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
      {tab === 'fields' ? (
        <InputFields flowId={flowId} catalog={catalog} loading={catalogLoading} />
      ) : items.length === 0 ? (
        noItems
      ) : (
        <>
          <div className="flex items-center justify-between text-xs text-ink-3">
            <span>
              {items.length} item{items.length === 1 ? '' : 's'}
              {sourceName ? ` · from "${sourceName}"` : ''}
              {pinned ? ' · pinned' : ''}
            </span>
            {items.length > 1 && (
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
          {tab === 'records' && (
            <ItemRecords
              items={[item]}
              startIndex={index + 1}
              label="Input item"
              onInsertField={
                refSource && target?.insertText
                  ? (name) => target.insertText!(inputFieldRef(refSource.id, refSource.port, name).text)
                  : undefined
              }
              insertLabel={target ? `Insert into ${target.label}` : undefined}
            />
          )}
          {tab === 'json' && <JsonView value={item.json} />}
        </>
      )}
    </div>
  );
}

/** The Fields tab: the insert picker's list, laid flat in the pane. A click
 *  inserts into the Settings field that last held the caret (named here, so
 *  nothing lands somewhere unseen); with none yet, it copies. Rows drag too. */
function InputFields({
  flowId,
  catalog,
  loading,
}: {
  flowId?: string;
  catalog: Catalog;
  loading: boolean;
}) {
  const target = useInsertTarget();
  const strategy = useMemo(() => expressionInsertStrategy(), []);
  const [copied, setCopied] = useState<string | null>(null);
  useEffect(() => setCopied(null), [target]);
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-2">
      <p className="text-xs text-ink-3" data-testid="input-insert-target">
        {target ? (
          <>
            Click a field to insert it into <span className="font-[650] text-ink-1">{target.label}</span>, or drag it
            into any field.
          </>
        ) : copied ? (
          <>
            Copied <span className="font-mono text-ink-2">{copied}</span>. Put the caret in a Settings field to
            insert straight into it.
          </>
        ) : (
          'Put the caret in a Settings field, then click a field here to insert it, or drag it across.'
        )}
      </p>
      <div
        className="flex min-h-0 flex-1 flex-col overflow-hidden rounded-md border border-line-2"
        data-testid="input-fields"
      >
        <InsertPanel
          flowId={flowId ?? ''}
          catalog={catalog}
          strategy={strategy}
          loading={loading}
          targetLabel={target?.label}
          onInsert={(text) => {
            if (target?.insertText) {
              target.insertText(text);
              return;
            }
            void navigator.clipboard?.writeText(text);
            setCopied(text);
          }}
        />
      </div>
    </div>
  );
}

/** What the Input pane's Fields tab lists: the same catalogue every
 *  `{ } Insert data` chip in Settings opens — each step before this one,
 *  per output port, then the flow's variables. Fetched as soon as the drawer
 *  opens: the pane is on screen, so the data is wanted. */
function useInputCatalog({
  flowId,
  runId,
  upstreamSteps,
  variables,
  onEditVariables,
}: {
  flowId?: string;
  runId?: string;
  upstreamSteps: UpstreamRef[];
  variables?: readonly VariableSpec[];
  onEditVariables?: () => void;
}): { catalog: Catalog; loading: boolean } {
  const reads = useMemo(() => upstreamPorts(upstreamSteps), [upstreamSteps]);
  const queries = useStepContracts(
    reads.map((step) => ({ flowId, nodeId: step.id, port: step.port, runId, enabled: Boolean(flowId) })),
  );
  const contractData = queries.map((query) => query.data);
  const contracts = useMemo(() => {
    const byRead: Record<string, (typeof contractData)[number]> = {};
    reads.forEach((step, i) => {
      byRead[refKey(step.id, step.port)] = contractData[i];
    });
    return byRead;
  }, [reads, ...contractData]);
  const catalog = useMemo(() => {
    const built = buildExpressionCatalog({ upstreamSteps: reads, contracts, variables });
    const varsEmpty = built.steps.some(
      (step) => step.id === VARIABLES_GROUP_ID && step.fields.length === 0,
    );
    if (!onEditVariables || !varsEmpty) return built;
    return {
      ...built,
      snippets: [{ id: 'declare-variable', label: 'Declare one in Flow settings', onSelect: onEditVariables }],
    };
  }, [reads, contracts, variables, onEditVariables]);
  return { catalog, loading: queries.some((query) => query.isFetching && !query.isError) };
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

const OUTPUT_TABS = ['output', 'sent', 'logs', 'compare'] as const;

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
      {delta && <DeltaLine delta={delta} />}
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
      {tab === 'compare' && <DeltaView attempt={attempt} />}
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

/** 8.2: how the step reshapes its items, with field names set as code. */
function DeltaLine({ delta }: { delta: ShapeDelta }) {
  const names = (list: string[]) =>
    list.map((name, i) => (
      <span key={name}>
        {i > 0 && ', '}
        <code className="rounded bg-surface-2 px-1 font-mono text-ink-2">{name}</code>
      </span>
    ));
  return (
    <p className="text-xs leading-relaxed text-ink-3" data-testid="shape-delta">
      {delta.added.length > 0 ? <>Adds {names(delta.added)}</> : 'Adds nothing'}
      {' · '}passes {delta.passed.length} through{' · '}
      {delta.dropped.length > 0 ? <>drops {names(delta.dropped)}</> : 'drops none'}
    </p>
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
    if (steps.length === 0) return null;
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
    <nav aria-label="Step rail" className="flex min-w-0 items-center gap-2">
      {side('previous')}
      <span className="truncate text-sm font-[750] text-ink-1">
        {current}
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
