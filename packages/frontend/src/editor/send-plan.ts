/**
 * Send plan (S1/S2): which side-effecting steps really send in an editor run.
 *
 * One setting per flow, shared by every run button in the editor — the
 * toolbar's Run, Run again, Run from here, Continue from here, Test step and
 * Refresh input all read it. A step listed in `live` sends for real; every
 * other side-effecting step dry-runs (builds its request, sends nothing, hands
 * on a placeholder) or, when its node cannot dry-run, is refused before it
 * executes. Which steps a button *runs* is the button's scope; whether each of
 * those *sends* is this.
 *
 * - **Default: all dry** (D1). An empty list, so a step added after the choice
 *   is dry too, and "All live" is the explicit list of every side-effecting
 *   step at the time it was picked.
 * - **Lives in the browser, per flow, for the session** (D2) — never in the
 *   draft, so one author's choice cannot silently apply to a collaborator.
 * - **A picked test case owns it** (D2): the case's `fixture.live` is the
 *   setting while the case is picked, for every run button.
 *
 * Every editor run is sent as `dry_run: true` + `live` (`withSendPlan`). The
 * server unions `live` with a picked case's own list, and the engine guard
 * (`side_effect_mode`) decides per step.
 */

import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { createContext, useCallback, useContext, useMemo, useSyncExternalStore } from 'react';

import { flowSuitesKey, getFlowSuites, updateEvalCase } from '../lib/evals';
import { getRunPlan, type PlanStep, type TestRunOptions } from '../lib/flows';
import { upstreamOf, type PreflightEdge } from './run-from-preflight';
import { isSideEffecting, type NodeManifest } from './types';
import { loadedCase } from './use-case-step-config';
import { useTestWith } from './use-test-with';

const storageKey = (flowId: string) => `tamtree:send-plan:${flowId}`;

const EMPTY: readonly string[] = Object.freeze([]);

/* One in-memory copy per flow, so the toolbar and the step panel see a change
   in the same render; sessionStorage only carries it across a reload. */
const cache = new Map<string, readonly string[]>();
const listeners = new Map<string, Set<() => void>>();

function read(flowId: string): readonly string[] {
  const cached = cache.get(flowId);
  if (cached) return cached;
  let live: readonly string[] = EMPTY;
  try {
    const raw = sessionStorage.getItem(storageKey(flowId));
    const parsed: unknown = raw ? JSON.parse(raw) : null;
    if (Array.isArray(parsed)) live = Object.freeze(parsed.filter((id) => typeof id === 'string'));
  } catch {
    // storage unavailable or garbled: all dry, the safe default
  }
  cache.set(flowId, live);
  return live;
}

function write(flowId: string, live: readonly string[]): void {
  const next = Object.freeze([...new Set(live)].sort());
  cache.set(flowId, next);
  try {
    sessionStorage.setItem(storageKey(flowId), JSON.stringify(next));
  } catch {
    // storage unavailable: the setting lasts until the page reloads
  }
  for (const listener of listeners.get(flowId) ?? []) listener();
}

function subscribe(flowId: string, listener: () => void): () => void {
  const set = listeners.get(flowId) ?? new Set();
  set.add(listener);
  listeners.set(flowId, set);
  return () => set.delete(listener);
}

/** The steps that really send, outside a hook (a mutation reads it at press time). */
export const readSendPlan = (flowId: string): readonly string[] => read(flowId);

/** Test seam: forget the in-memory copies. */
export function resetSendPlanCache(): void {
  cache.clear();
}

export interface CaseSendPlan {
  /** The picked case's `fixture.live`. */
  live: readonly string[];
  /** Write a new list to the case (S4 wires this to the case's fixture). */
  save?: (live: string[]) => Promise<unknown>;
}

export interface SendPlanState {
  live: readonly string[];
  /** `case` while a picked test case owns the setting (D2). */
  source: 'session' | 'case';
  /** Resolves once the setting is stored (at once for the session; after the case saves). */
  setLive: (live: readonly string[]) => Promise<void>;
}

/** The flow's send setting; a picked case's list stands in for it (D2). */
export function useSendPlan(flowId: string, picked?: CaseSendPlan | null): SendPlanState {
  const session = useSyncExternalStore(
    useCallback((listener: () => void) => subscribe(flowId, listener), [flowId]),
    () => read(flowId),
    () => EMPTY,
  );
  // `picked` is re-created per render; whether it exists and its writer are what matter.
  const hasCase = Boolean(picked);
  const save = picked?.save;
  const setLive = useCallback(
    async (live: readonly string[]) => {
      if (hasCase) await save?.([...new Set(live)].sort());
      else write(flowId, live);
    },
    [flowId, hasCase, save],
  );
  return picked
    ? { live: picked.live, source: 'case', setLive }
    : { live: session, source: 'session', setLive };
}

/** The steps of a definition that touch the outside world, in its order. */
export function sendingSteps(
  nodes: ReadonlyArray<{ id: string; type: string; params?: Record<string, unknown> }>,
  manifests: ReadonlyMap<string, NodeManifest>,
): string[] {
  return nodes
    .filter((node) => {
      const manifest = manifests.get(node.type);
      return manifest !== undefined && isSideEffecting(manifest, node.params ?? {});
    })
    .map((node) => node.id);
}

/** The side-effecting steps whose node cannot dry-run (D7): left dry, they are
 *  refused before they execute, and the run stops there. */
export function cannotDryRun(
  nodes: ReadonlyArray<{ id: string; type: string; params?: Record<string, unknown> }>,
  manifests: ReadonlyMap<string, NodeManifest>,
): string[] {
  return nodes
    .filter((node) => {
      const manifest = manifests.get(node.type);
      return (
        manifest !== undefined &&
        isSideEffecting(manifest, node.params ?? {}) &&
        !manifest.supports_dry_run
      );
    })
    .map((node) => node.id);
}

/** What a Sends control needs from the graph (S4). */
export interface SendPlanSteps {
  sending: string[];
  blocked: string[];
  /** The selected step's "Live up to here" list (step panel only). */
  upTo: string[];
}

/** Preset: nothing sends. */
export const allDry = (): string[] => [];

/** Preset: every side-effecting step sends (as an explicit list; see the module note). */
export const allLive = (sending: readonly string[]): string[] => [...sending];

/** Preset (step panel): this step and everything it depends on send; everything after stays dry. */
export function liveUpTo(
  nodeId: string,
  sending: readonly string[],
  graph: {
    nodeTypes: ReadonlyMap<string, string>;
    manifests: ReadonlyMap<string, NodeManifest>;
    edges: readonly PreflightEdge[];
    params?: ReadonlyMap<string, unknown>;
  },
): string[] {
  const upTo = new Set([
    nodeId,
    ...upstreamOf(nodeId, graph.nodeTypes, graph.manifests, graph.edges, graph.params),
  ]);
  return sending.filter((id) => upTo.has(id));
}

/** S2: the one request shape for every editor run — always guarded, with the live list. */
export const withSendPlan = (
  options: TestRunOptions,
  live: readonly string[],
): TestRunOptions => ({ ...options, dryRun: true, live: [...live] });

/** The preset the list still matches, for the closed control; null once edited by hand. */
export function presetName(
  live: readonly string[],
  sending: readonly string[],
  upTo?: readonly string[] | null,
): 'All dry' | 'All live' | 'Live up to here' | null {
  const same = (a: readonly string[], b: readonly string[]) =>
    a.length === b.length && [...a].sort().join('\n') === [...b].sort().join('\n');
  const inFlow = live.filter((id) => sending.includes(id));
  if (inFlow.length === 0) return 'All dry';
  if (upTo && upTo.length > 0 && same(inFlow, upTo)) return 'Live up to here';
  if (same(inFlow, sending)) return 'All live';
  return null;
}

export interface SendSummary {
  kind: 'none' | 'all_dry' | 'mixed' | 'all_live';
  live: number;
  dry: number;
}

/** What the closed control says: counts over the flow's side-effecting steps. */
export function sendSummary(live: readonly string[], sending: readonly string[]): SendSummary {
  const liveSet = new Set(live);
  const liveCount = sending.filter((id) => liveSet.has(id)).length;
  const dry = sending.length - liveCount;
  const kind =
    sending.length === 0 ? 'none' : liveCount === 0 ? 'all_dry' : dry === 0 ? 'all_live' : 'mixed';
  return { kind, live: liveCount, dry };
}

export interface PlanRequest {
  flowId: string;
  /** `flow` (the toolbar's Run), `step` (Test step) or `from` (Continue / Run from here). */
  scope: 'flow' | 'step' | 'from';
  startNodeId?: string;
  /** The Test with selection: a picked case or a past run. */
  caseId?: string;
  sourceRunId?: string;
  live: readonly string[];
  /** Changes whenever the saved draft does, so the plan follows edits. */
  revision?: string | number;
}

/** S3: the run plan for one button — the one source every surface reads
 *  (control, preview, tooltip, confirm, banner); none recomputes it. Fetched
 *  only while `enabled` (a hover, a focus, an open control) and cached per
 *  button, live set, selection and draft revision. */
export function usePlanFor(request: PlanRequest, enabled: boolean) {
  const { flowId, scope, startNodeId, caseId, sourceRunId, live, revision } = request;
  return useQuery<PlanStep[]>({
    queryKey: [
      'run-plan',
      flowId,
      scope,
      startNodeId ?? null,
      caseId ?? null,
      sourceRunId ?? null,
      [...live],
      revision ?? null,
    ],
    queryFn: async () =>
      (
        await getRunPlan(
          flowId,
          startNodeId,
          withSendPlan(
            {
              ...(scope !== 'flow' ? { scope } : {}),
              ...(caseId ? { caseId } : {}),
              ...(sourceRunId ? { sourceRunId } : {}),
            },
            caseId ? [] : live,
          ),
        )
      ).plan,
    enabled: enabled && Boolean(flowId),
    staleTime: 30_000,
    // A switch flipped in the open control refetches; keep the rows meanwhile.
    placeholderData: keepPreviousData,
  });
}

/** D2: the picked test case's live list, written back to the case. Null when
 *  no case of this flow is picked — the session setting applies then. */
export function useCaseSendPlan(flowId: string | undefined): {
  picked: CaseSendPlan | null;
  caseName: string | null;
} {
  const { selection } = useTestWith();
  const queryClient = useQueryClient();
  const suites = useQuery({
    queryKey: flowSuitesKey(flowId ?? ''),
    queryFn: () => getFlowSuites(flowId as string),
    enabled: Boolean(flowId) && selection.kind === 'case',
  });
  const testCase = loadedCase(suites.data?.own?.cases ?? [], selection);
  const fixture = testCase?.fixture ?? null;
  const update = useMutation({
    mutationFn: (live: string[]) =>
      updateEvalCase(testCase!.suite_id, testCase!.id, { fixture: { ...fixture!, live } }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: flowSuitesKey(flowId ?? '') }),
  });
  const save = update.mutateAsync;
  const liveKey = (fixture?.live ?? []).join('\n');
  const picked = useMemo(
    () => (fixture ? { live: liveKey ? liveKey.split('\n') : [], save } : null),
    [fixture, liveKey, save],
  );
  return { picked, caseName: testCase?.name ?? null };
}

/** S5: where a run button or an open Sends control hands its plan to the
 *  canvas, which dims what the run won't touch and forecasts each send. The
 *  editor page provides it; null clears the preview. */
export const PlanPreviewContext = createContext<(plan: PlanStep[] | null) => void>(() => undefined);

export const usePlanPreview = () => useContext(PlanPreviewContext);

export interface PlanPreview {
  /** Every step the run touches; the rest dim. */
  scope: Set<string>;
  forecast: Map<string, 'send' | 'dry' | 'blocked'>;
  placeholderFrom: Map<string, string[]>;
}

/** The canvas's reading of a plan. */
export function previewOf(plan: readonly PlanStep[]): PlanPreview {
  const scope = new Set<string>();
  const forecast = new Map<string, 'send' | 'dry' | 'blocked'>();
  const placeholderFrom = new Map<string, string[]>();
  for (const step of plan) {
    if (step.how === 'skipped') continue;
    scope.add(step.node_id);
    if (step.how === 'run' && step.mode) {
      forecast.set(step.node_id, step.mode === 'live' ? 'send' : step.mode === 'dry_run' ? 'dry' : 'blocked');
    }
    if (step.fed_by_dry_run && step.fed_by_dry_run.length > 0) {
      placeholderFrom.set(step.node_id, step.fed_by_dry_run);
    }
  }
  return { scope, forecast, placeholderFrom };
}

const list = (ids: string[]) =>
  ids.length <= 2 ? ids.join(' and ') : `${ids.slice(0, -1).join(', ')} and ${ids[ids.length - 1]}`;

/** The run button's one-line tooltip, from its plan: "Runs 6 steps · voice
 *  sends for real · upload stays dry · post can't dry-run". */
export function planSentence(plan: readonly PlanStep[]): string {
  const ran = plan.filter((step) => step.how !== 'skipped');
  const by = (mode: PlanStep['mode']) =>
    ran.filter((step) => step.how === 'run' && step.mode === mode).map((step) => step.node_id);
  const live = by('live');
  const dry = by('dry_run');
  const blocked = by('blocked');
  const parts = [`Runs ${ran.length} step${ran.length === 1 ? '' : 's'}`];
  if (live.length > 0) parts.push(`${list(live)} ${live.length === 1 ? 'sends' : 'send'} for real`);
  if (dry.length > 0) parts.push(`${list(dry)} ${dry.length === 1 ? 'stays' : 'stay'} dry`);
  if (live.length === 0 && dry.length === 0 && blocked.length === 0) parts.push('nothing sends');
  if (blocked.length > 0) parts.push(`${list(blocked)} can't dry-run, so the run stops there`);
  return parts.join(' · ');
}
