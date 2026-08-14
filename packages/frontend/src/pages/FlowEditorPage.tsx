/**
 * /flows/:id/edit — the WS5 pipeline canvas over a persisted draft (P2.6).
 * Loads the flow's draft definition, saves edits back with PUT, and runs
 * the draft ("Test run", §6.2): POST …/test-run then live §17.4 events over
 * SSE drive the node status rings and the per-node output drawer.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router';

import { TemplateOriginChip } from '../components/TemplateOriginChip';
import { Button, Modal, useToast } from '../components/ui';
import { trailCrumbs, type DrillInState, type TrailStep } from '../editor/drill-in';
import { FlowCanvas } from '../editor/FlowCanvas';
import { FlowSettingsDialog } from '../editor/FlowSettingsDialog';
import { GateStatusBanner } from '../editor/GateStatusBanner';
import { PublishControls } from '../editor/PublishControls';
import { VersionHistoryDialog } from '../editor/VersionHistoryDialog';
import {
  conversionEligibility,
  crewFromPipelineDefinition,
  oppositeKind,
  pipelineFromCrewDefinition,
  pipelineRunnerAgent,
} from '../editor/conversion';
import { blockingLint, type FlowLintIssue } from '../editor/flow-lint';
import { FlowIssuesBanner } from '../editor/FlowIssuesBanner';
import { applyRunEvent, newRunProgress, type RunProgress } from '../editor/run';
import { RunChip } from '../editor/RunChip';
import { runAffordance } from '../editor/run-affordance';
import { TestInputDialog } from '../editor/TestInputDialog';
import { parseTestInput, triggerInputSchema } from '../editor/test-input';
import type {
  FlowDefinition,
  FlowSettings,
  NodeManifest,
  VariableSpec,
} from '../editor/types';
import { usePageHeader } from '../layouts/AppShell';
import { useRunStream } from '../hooks/useRunStream';
import { createAgent, deleteAgent } from '../lib/agents';
import { api, ApiError, runTriggerErrorMessage } from '../lib/api';
import { parseFlowIssues } from '../lib/flow-issues';
import {
  activateFlow,
  cancelRun,
  createFlow,
  deactivateFlow,
  getFlow,
  publishFlow,
  startTestRun,
  updateFlow,
  type StudioFlow,
} from '../lib/flows';
import { getJudgeProfile, judgeUnusable } from '../lib/guardrails';
import { listModelProfiles } from '../lib/models';
import { listPolicies } from '../lib/policies';
import { starterDefinitionFor } from './FlowsPage';

/** R2-F-007/R3-F-004: the editor title was read-only, so the only way to
 *  rename a flow was the settings-error-handler dialog or an out-of-band API
 *  call. Click to edit; Enter/blur commits a real change, Escape reverts. */
function EditableFlowName({
  name,
  onRename,
}: {
  name: string;
  onRename: (name: string) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(name);

  useEffect(() => {
    if (!editing) setDraft(name);
  }, [name, editing]);

  if (!editing) {
    return (
      <button
        type="button"
        aria-label="Rename workflow"
        title="Rename"
        className="max-w-[280px] truncate rounded px-1 text-base font-[650] text-ink hover:bg-surface-2"
        onClick={() => setEditing(true)}
      >
        {name}
      </button>
    );
  }

  const commit = () => {
    setEditing(false);
    const trimmed = draft.trim();
    if (trimmed && trimmed !== name) onRename(trimmed);
  };

  return (
    <input
      autoFocus
      aria-label="Workflow name"
      value={draft}
      onFocus={(event) => event.target.select()}
      onChange={(event) => setDraft(event.target.value)}
      onBlur={commit}
      onKeyDown={(event) => {
        if (event.key === 'Enter') {
          event.preventDefault();
          commit();
        } else if (event.key === 'Escape') {
          setDraft(name);
          setEditing(false);
        }
      }}
      className="max-w-[280px] rounded border border-line-2 bg-surface px-1.5 py-0.5 text-base font-[650] text-ink focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand"
    />
  );
}

/** Stable identity for "arrived directly", so the trail is not a new array on
 *  every render of a page that does not remount between flows. */
const EMPTY_TRAIL: readonly TrailStep[] = [];

export function FlowEditorPage() {
  const { id = '' } = useParams();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const location = useLocation();
  const { toast } = useToast();

  // T3.2: `?node=` is how a failed run's banner says "the problem is here".
  // A search param rather than router state, so the link survives being sent
  // to whoever actually owns the workflow.
  const focusNodeId = new URLSearchParams(location.search).get('node');

  // A composition landed us here with a note about what was created — surface
  // it once per navigation, then clear it through the router so a refresh/back
  // doesn't re-toast. Keyed on `location.key` (not mount) because composing from
  // an editor navigates editor→editor on the same route, which does NOT remount
  // this page. The state:null replace mints a new key with no toast, so the
  // effect settles after one extra render rather than looping.
  useEffect(() => {
    const arrival = (location.state as { toast?: string } | null)?.toast;
    if (arrival) {
      toast(arrival, 'success');
      /* Keep the drill-in trail across the clear. The toast is the only thing
         being consumed here; wiping state wholesale would strip the crumbs off
         a child flow that was navigated to *and* announced (T2.6). */
      const kept = (location.state as DrillInState | null)?.trail;
      void navigate(location.pathname + location.search, {
        replace: true,
        state: kept ? { trail: kept } : null,
      });
    }
  }, [location.key, location.state, location.pathname, location.search, navigate, toast]);

  /* T2.6: how this tab got here. Lives in router state rather than the URL —
     the crumbs describe this tab's path, not a property of the flow, so a
     refresh honestly lands on a plain editor. Depth is bounded at three by the
     engine's own nesting limit. */
  const drillIn = (location.state as DrillInState | null) ?? null;
  const trail = drillIn?.trail ?? EMPTY_TRAIL;

  const manifestsQuery = useQuery({
    queryKey: ['node-types'],
    queryFn: () => api<{ items: NodeManifest[] }>('/api/node-types'),
    staleTime: 5 * 60_000,
  });
  const flowQuery = useQuery({ queryKey: ['flow', id], queryFn: () => getFlow(id) });

  // B4-1 (R2-F-002/R3-F-005): the same query keys the Trust page's
  // UnusableJudgeBanner/RuleGroups read, so mounting these costs no extra
  // round trip when the workspace has already visited /trust this session.
  const judgeQuery = useQuery({ queryKey: ['guardrail-judge-profile'], queryFn: getJudgeProfile });
  const modelsQuery = useQuery({ queryKey: ['models'], queryFn: listModelProfiles });
  const policiesQuery = useQuery({ queryKey: ['policies'], queryFn: listPolicies });
  const mandatoryDependsOnUnusableJudge =
    (policiesQuery.data?.items ?? []).some(
      (policy) => policy.enforcement === 'mandatory' && policy.enabled,
    ) && judgeUnusable(judgeQuery.data?.profile_name, modelsQuery.data?.items ?? []);
  const [confirmPublishOpen, setConfirmPublishOpen] = useState(false);

  const manifests = useMemo(
    () => new Map((manifestsQuery.data?.items ?? []).map((m) => [m.name, m])),
    [manifestsQuery.data],
  );

  /* The canvas owns the live graph; the latest serializable definition is
     kept here (ref, not state — no re-render per drag) for save/run. */
  const draft = useRef<FlowDefinition | null>(null);
  const onDefinitionChange = useCallback((definition: FlowDefinition) => {
    draft.current = definition;
  }, []);

  const [progress, setProgress] = useState<RunProgress | null>(null);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  /* "Test chat" (crew) focuses the always-mounted chat panel input; a bump on
     this counter is the signal the panel focuses on (Task 1.1). */
  const [chatFocusSignal, setChatFocusSignal] = useState(0);
  /* The trigger payload for the next test run, as typed. Run state, so it is
     deliberately not persisted: it lives as long as the editor is open and
     never enters the draft (`pinned_data` is the saved-with-the-flow one). */
  const [testInput, setTestInput] = useState('');
  const [testInputOpen, setTestInputOpen] = useState(false);
  /* Composing navigates editor→editor on the same route, which does NOT
     remount this page (see the arrival-toast effect above) — so a payload
     typed for one workflow has to be cleared by hand, or the next workflow's
     trigger silently receives it. */
  useEffect(() => {
    setTestInput('');
    setTestInputOpen(false);
  }, [id]);
  /* Crew lint issues from the canvas (Task 1.2) — block Publish, and surface
     flow-level ones (e.g. "add an Agent") that have no node to chip. */
  const [lintIssues, setLintIssues] = useState<FlowLintIssue[]>([]);
  /* T4.3: the server's own refusal of a save or publish. Held in state rather
     than read off `save.error` so dismissing it sticks — and so a *successful*
     retry clears it, which is the only other way it should ever go away. */
  const [refusal, setRefusal] = useState<unknown>(null);
  /* The node an issue row asked the canvas to select. Separate from the `?node=`
     param so a link from a failed run and a click in this banner cannot fight
     over one value. */
  const [issueFocusNodeId, setIssueFocusNodeId] = useState<string | null>(null);
  const [activeRunId, setActiveRunId] = useState<string | null>(null);
  const activeRunIdRef = useRef<string | null>(null);
  activeRunIdRef.current = activeRunId;

  useRunStream(activeRunId, {
    onEvent: (data) => {
      setProgress((current) => {
        if (!current || current.runId !== activeRunIdRef.current) return current;
        return applyRunEvent(current, data);
      });
    },
    onTerminal: () => setActiveRunId(null),
  });

  const onFlowChanged = useCallback(
    (flow: StudioFlow) => {
      queryClient.setQueryData(['flow', id], flow);
      void queryClient.invalidateQueries({ queryKey: ['flows'] });
    },
    [queryClient, id],
  );

  // P7.5: a promotion gate settled server-side — refetch the flow so the
  // toolbar chip and Active toggle reflect the published/blocked outcome.
  const onGateSettled = useCallback(() => {
    void queryClient.invalidateQueries({ queryKey: ['flow', id] });
  }, [queryClient, id]);

  // P9.1: a rollback republishes an older version through the gate — refetch
  // the flow so its `pending_gate` status starts the GateStatusBanner polling,
  // exactly as a Publish click does.
  const onRolledBack = useCallback(() => {
    void queryClient.invalidateQueries({ queryKey: ['flow', id] });
    void queryClient.invalidateQueries({ queryKey: ['flows'] });
  }, [queryClient, id]);

  // B4: saving a hand-edit to a code-managed flow needs an explicit override. The
  // Save button routes through a confirm dialog; other deliberate persistence
  // paths (publish/run/settings) pass the override directly, with the banner
  // already visible.
  const [confirmSaveOpen, setConfirmSaveOpen] = useState(false);
  const isManagedByCode = flowQuery.data?.managed_by === 'code';

  const save = useMutation({
    mutationFn: (override: boolean) => {
      const definition = draft.current ?? flowQuery.data?.definition ?? undefined;
      return updateFlow(id, definition ? { definition, override_managed: override } : {});
    },
    onSuccess: (flow) => {
      setRefusal(null);
      onFlowChanged(flow);
    },
    onError: setRefusal,
  });

  const onSave = useCallback(() => {
    if (isManagedByCode) setConfirmSaveOpen(true);
    else save.mutate(false);
  }, [isManagedByCode, save]);

  const onSaveSettings = useCallback(
    (settings: FlowSettings, variables: VariableSpec[]) => {
      const base = draft.current ?? flowQuery.data?.definition;
      if (base) draft.current = { ...base, settings, variables };
      setSettingsOpen(false);
      save.mutate(flowQuery.data?.managed_by === 'code');
    },
    [flowQuery.data, save],
  );

  const publish = useMutation({
    mutationFn: async () => {
      // Publish what's on the canvas: persist the draft first (§WS1). A deliberate
      // publish of a code-managed flow overrides the guard (the banner is shown).
      if (draft.current) {
        await updateFlow(id, {
          definition: draft.current,
          override_managed: flowQuery.data?.managed_by === 'code',
        });
      }
      return publishFlow(id);
    },
    onSuccess: (flow) => {
      setRefusal(null);
      onFlowChanged(flow);
    },
    onError: setRefusal,
  });

  const toggleActive = useMutation({
    mutationFn: (next: boolean) => (next ? activateFlow(id) : deactivateFlow(id)),
    onSuccess: onFlowChanged,
  });

  const renameFlow = useMutation({
    mutationFn: (name: string) => updateFlow(id, { name }),
    onSuccess: onFlowChanged,
  });

  const run = useMutation({
    mutationFn: async (startNodeId?: string) => {
      // Test the draft as it stands: persist the canvas state first (§6.2). A
      // test-run of a code-managed flow overrides the guard (the banner is shown).
      if (draft.current) {
        await updateFlow(id, {
          definition: draft.current,
          override_managed: flowQuery.data?.managed_by === 'code',
        });
      }
      // The payload is run state, so it rides the request and never the draft.
      // A box left mid-edit (invalid JSON) runs with no payload rather than
      // failing the click — the dialog is where the problem is named.
      const payload = parseTestInput(testInput);
      return startTestRun(id, startNodeId, payload.ok ? payload.value : undefined);
    },
    onSuccess: (started) => {
      // `draft.current` is only populated once the canvas has emitted a
      // change, so a run started on a freshly loaded flow would otherwise
      // report "0 steps" and leave the progress bar meaningless.
      const steps = (draft.current ?? flowQuery.data?.definition)?.nodes.length ?? 0;
      setProgress(newRunProgress(started.id, steps));
      setActiveRunId(started.id);
    },
  });

  // P0: the canvas's own Stop, for the test run it just started — same
  // endpoint the run detail page uses. The stream (`onRunEvent` below)
  // carries the eventual `cancelled` status back through `applyRunEvent`;
  // this call only requests it.
  const cancelTestRun = useMutation({
    mutationFn: () => cancelRun(progress!.runId),
  });

  const flow = flowQuery.data;

  /* T2.6: the shell bar carries the way back. The editor used to hand the
     shell nothing, so it fell back to a generic "Home › Workflows" that named
     neither this flow nor the parent it was opened from. With a trail it reads
     "Home › Workflows › Main flow › Enrich leads", and every crumb is a real
     link that restores the canvas it left. */
  usePageHeader({
    title: flow?.name ?? 'Workflow',
    back: '/flows',
    trail: useMemo(() => trailCrumbs(trail), [trail]),
  });

  const editorDefinition = useMemo((): FlowDefinition | null => {
    if (!flow?.definition) return null;
    return { ...flow.definition, flow_type: flow.flow_type };
  }, [flow]);

  // Type conversion (Task 3.2). A still-empty flow switches type by swapping in
  // the opposite starter; the server re-derives flow_type + task_queue from the
  // posted definition, so the canvas must re-mount to pick up the new starter
  // (keyed by flow_type below). Any error-handler choice carries over.
  const changeType = useMutation({
    mutationFn: () => {
      const base = draft.current ?? editorDefinition;
      const next = oppositeKind(flow!.flow_type);
      const definition: FlowDefinition = {
        ...starterDefinitionFor(next, manifests),
        ...(base?.settings ? { settings: base.settings } : {}),
      };
      return updateFlow(id, { definition });
    },
    onSuccess: (updated) => {
      draft.current = null;
      setSettingsOpen(false);
      onFlowChanged(updated);
    },
  });

  // Guided composition — crew → pipeline: a new pipeline that runs this crew as
  // one step. Non-destructive; the original crew is untouched.
  const composePipelineFromCrew = useMutation({
    mutationFn: async () => {
      const definition = pipelineFromCrewDefinition(id, manifests);
      if (!definition) throw new Error('Node types are still loading — try again.');
      return createFlow(`Run “${flow!.name}” as a step`, definition, 'pipeline');
    },
    onSuccess: (created) => {
      setSettingsOpen(false);
      void navigate(`/flows/${created.id}/edit`, {
        state: { toast: `Created “${created.name}” — it runs this crew as one step.` },
      });
    },
  });

  // Guided composition — pipeline → crew: create a lead agent whose instructions
  // name this pipeline for the run_pipeline tool, then a crew that references it.
  const composeCrewFromPipeline = useMutation({
    mutationFn: async () => {
      // Agent names are unique per workspace (409 on collision), and the runner
      // name is derived from the pipeline — composing the same pipeline twice, or
      // a pre-existing same-named agent, would collide. Disambiguate on conflict.
      const base = pipelineRunnerAgent(flow!.name, id);
      const createLead = async () => {
        for (let attempt = 1; attempt <= 25; attempt++) {
          const name = attempt === 1 ? base.name : `${base.name} ${attempt}`;
          try {
            return await createAgent({ ...base, name });
          } catch (error) {
            if (error instanceof ApiError && error.status === 409) continue;
            throw error;
          }
        }
        throw new Error(`Couldn’t name a lead agent — “${base.name}” and its variants are taken.`);
      };
      const lead = await createLead();
      try {
        const definition = crewFromPipelineDefinition(lead.id, manifests);
        if (!definition) throw new Error('Node types are still loading — try again.');
        const crew = await createFlow(`${flow!.name} crew`, definition, 'crew');
        return { crew, lead };
      } catch (error) {
        // Don't strand the just-created lead agent if the crew never lands.
        await deleteAgent(lead.id).catch(() => {});
        throw error;
      }
    },
    onSuccess: ({ crew, lead }) => {
      setSettingsOpen(false);
      void navigate(`/flows/${crew.id}/edit`, {
        state: {
          toast: `Created crew “${crew.name}” with lead “${lead.name}” — it can run this pipeline.`,
        },
      });
    },
  });

  if (flowQuery.isLoading || manifestsQuery.isLoading) {
    return <div className="flex h-full items-center justify-center text-ink-3">Loading…</div>;
  }
  if (flowQuery.isError || manifestsQuery.isError || !editorDefinition) {
    return (
      <div className="flex h-full items-center justify-center text-danger-ink">
        Couldn’t load this workflow — refresh to try again.
      </div>
    );
  }

  const running = progress?.status === 'running';
  /* The header run control, decided by flow type: pipelines get "Test run"
     (fires the draft), crews get "Test chat" (opens the chat panel — a crew
     has no test run, the backend 409s). Keeping the mutation behind this helper
     is what guarantees a crew editor can never reach `startTestRun` (DoD-2). */
  const affordance = runAffordance(flow!.flow_type, { running, pending: run.isPending });
  const parsedTestInput = parseTestInput(testInput);
  const hasTestInput = parsedTestInput.ok && parsedTestInput.value !== undefined;
  /* Flow-level lint (no node to chip, e.g. "add an Agent") surfaces in the
     header; error-severity lint blocks Publish until it is fixed (DoD-1).
     Warnings (CW-MC 1.4: a member pointing at a deleted tool) still chip the
     canvas but never gate — the run skips the dead id, so blocking would strand
     a draft on a change made elsewhere in the workspace. */
  const flowLevelLint = lintIssues.filter((issue) => issue.nodeId === null);
  const publishBlockedReason =
    blockingLint(lintIssues).length > 0
      ? 'Fix the crew issues on the canvas before publishing'
      : null;
  /* T4.3: what the server said when it refused the last save or publish. The
     issue list is the good case; the message is the floor, so a refusal that
     carried no issues still reaches the author instead of vanishing. */
  const refusalIssues = parseFlowIssues(refusal);
  const refusalMessage =
    refusal instanceof Error && refusalIssues.length === 0 ? refusal.message : null;
  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-3 border-b border-line bg-surface px-4 py-2">
        <EditableFlowName name={flow!.name} onRename={(name) => renameFlow.mutate(name)} />
        <span
          className={
            flow!.flow_type === 'crew'
              ? 'rounded-full bg-brand-soft px-2 py-0.5 text-sm font-semibold text-brand-ink'
              : 'rounded-full bg-running-soft px-2 py-0.5 text-sm font-semibold text-running-ink'
          }
        >
          {flow!.flow_type === 'crew' ? 'AI crew' : 'Step-by-step'}
        </span>
        <TemplateOriginChip kind="Flow" resourceId={id} />
        {flow!.flow_type === 'crew' && (
          <span className="hidden text-sm text-ink-3 sm:inline">
            Runs through conversations — test it in the chat panel.
          </span>
        )}
        {flowLevelLint.map((issue) => (
          <span key={issue.message} className="truncate text-sm font-medium text-warn-ink">
            ⚠ {issue.message}
          </span>
        ))}
        {progress && <RunChip progress={progress} />}
        {progress?.status === 'running' && (
          <Button
            variant="ghost"
            size="sm"
            disabled={cancelTestRun.isPending}
            onClick={() => cancelTestRun.mutate()}
          >
            {cancelTestRun.isPending ? 'Stopping…' : 'Stop'}
          </Button>
        )}
        {progress?.error && (
          <span className="truncate text-sm text-danger-ink">{progress.error}</span>
        )}
        {run.isError && (
          <span className="truncate text-sm text-danger-ink">
            {runTriggerErrorMessage(run.error)}
          </span>
        )}
        {progress && progress.status !== 'running' && (
          <Link
            to={`/runs/${progress.runId}`}
            className="text-sm font-medium text-brand-ink hover:underline"
          >
            View details
          </Link>
        )}
        <span className="ml-auto" />
        <Button variant="ghost" size="sm" onClick={() => setHistoryOpen(true)}>
          History
        </Button>
        <Button variant="ghost" size="sm" onClick={() => setSettingsOpen(true)}>
          Settings
        </Button>
        <PublishControls
          publishedVersion={flow!.published_version}
          isActive={flow!.is_active}
          publishPending={publish.isPending}
          togglePending={toggleActive.isPending}
          publishStatus={flow!.publish_status}
          publishBlockedReason={publishBlockedReason}
          onPublish={() =>
            mandatoryDependsOnUnusableJudge ? setConfirmPublishOpen(true) : publish.mutate()
          }
          onToggleActive={(next) => toggleActive.mutate(next)}
        />
        <Button variant="ghost" size="sm" onClick={onSave} disabled={save.isPending}>
          {save.isPending ? 'Saving…' : 'Save'}
        </Button>
        {/* The payload the next test run starts with. Next to the run control
            because that is what it belongs to — a crew has no test run, so no
            payload either. */}
        {affordance.kind === 'test_run' && (
          <Button variant="ghost" size="sm" onClick={() => setTestInputOpen(true)}>
            {hasTestInput ? 'Test input •' : 'Test input'}
          </Button>
        )}
        <Button
          size="sm"
          onClick={() =>
            affordance.kind === 'test_chat'
              ? setChatFocusSignal((signal) => signal + 1)
              : run.mutate(undefined)
          }
          disabled={!affordance.enabled}
        >
          {affordance.label}
        </Button>
      </div>
      {isManagedByCode && (
        <div
          role="alert"
          className="flex items-center gap-2 border-b border-line bg-warn-soft px-4 py-2 text-sm font-medium text-warn-ink"
        >
          <span aria-hidden>⚠</span>
          <span>
            This workflow is managed by code — the repository is its source of truth.
            Edit it in code and run <code className="font-mono">tamtree push</code>. Saving here
            overrides that, and the next push will overwrite your change.
          </span>
        </div>
      )}
      <FlowIssuesBanner
        issues={refusalIssues}
        fallbackMessage={refusalMessage}
        onSelectNode={setIssueFocusNodeId}
        onDismiss={() => setRefusal(null)}
      />
      <GateStatusBanner
        flowId={id}
        publishStatus={flow!.publish_status}
        onSettled={onGateSettled}
      />
      <div className="min-h-0 flex-1">
        <FlowCanvas
          /* Keyed on the flow, not just its type. The canvas seeds its node
             state from `definition` once, at mount, and nothing syncs it
             afterwards — so navigating editor→editor (which does NOT remount
             this page) used to leave the previous flow's graph on screen under
             the new flow's name. Unreachable until T2.6, because the only way
             into a child flow was a new tab. A remount is also the right reset
             for everything else that is per-flow: undo history, selection, and
             the inspector. */
          key={`${flow!.flow_type}:${id}`}
          flowId={id}
          flowName={flow!.name}
          publishedVersion={flow!.published_version}
          definition={editorDefinition}
          manifests={manifests}
          chatFocusSignal={chatFocusSignal}
          onDefinitionChange={onDefinitionChange}
          onLintChange={setLintIssues}
          run={progress}
          // Partial "Run from here" is a pipeline test-run path; keeping it
          // behind the same helper as the header button means a crew editor has
          // no route to `startTestRun` at all (Task 1.1 step 4, DoD-2).
          onRunFrom={
            affordance.kind === 'test_run' ? (nodeId) => run.mutate(nodeId) : undefined
          }
          // The whole-draft run, for ⌘K. Behind the same affordance helper, so
          // a crew editor still has no route to `startTestRun` at all — not
          // from a control and not from a keystroke.
          onTestRun={affordance.kind === 'test_run' ? () => run.mutate(undefined) : undefined}
          runPending={run.isPending || running}
          focusNodeId={issueFocusNodeId ?? focusNodeId}
          trail={trail}
          restoreViewport={drillIn?.viewport ?? null}
        />
      </div>
      {historyOpen && (
        <VersionHistoryDialog
          flowId={id}
          currentDraft={draft.current ?? editorDefinition}
          onClose={() => setHistoryOpen(false)}
          onRolledBack={onRolledBack}
        />
      )}
      {testInputOpen && (
        <TestInputDialog
          value={testInput}
          schema={triggerInputSchema(draft.current ?? editorDefinition, manifests)}
          onClose={() => setTestInputOpen(false)}
          onSave={(text) => {
            setTestInput(text);
            setTestInputOpen(false);
          }}
        />
      )}
      {settingsOpen && (
        <FlowSettingsDialog
          flowId={id}
          settings={(draft.current ?? editorDefinition)?.settings}
          variables={(draft.current ?? editorDefinition)?.variables}
          onClose={() => setSettingsOpen(false)}
          onSave={onSaveSettings}
          conversion={{
            flowType: flow!.flow_type,
            eligibility: conversionEligibility(draft.current ?? editorDefinition),
            published: flow!.published_version > 0,
            pending:
              changeType.isPending ||
              composePipelineFromCrew.isPending ||
              composeCrewFromPipeline.isPending,
            onChangeType: () => changeType.mutate(),
            onCompose: () =>
              flow!.flow_type === 'crew'
                ? composePipelineFromCrew.mutate()
                : composeCrewFromPipeline.mutate(),
          }}
        />
      )}
      <Modal
        isOpen={confirmSaveOpen}
        onClose={() => setConfirmSaveOpen(false)}
        title="Override code-managed workflow?"
        description="This workflow is compiled from a code project — the repository is its source of truth. Saving your hand-edit here will be overwritten the next time someone runs tamtree push."
        maxWidth={460}
        footer={
          <>
            <Button variant="ghost" size="sm" onClick={() => setConfirmSaveOpen(false)}>
              Cancel
            </Button>
            <Button
              size="sm"
              onClick={() => {
                setConfirmSaveOpen(false);
                save.mutate(true);
              }}
            >
              Override and save
            </Button>
          </>
        }
      />
      <Modal
        isOpen={confirmPublishOpen}
        onClose={() => setConfirmPublishOpen(false)}
        title="Publish without a working AI reviewer?"
        description={`This workspace has mandatory policies, but the AI reviewer${judgeQuery.data?.profile_name ? ` ("${judgeQuery.data.profile_name}")` : ''} can't produce real verdicts right now — those checks will report errors instead of catching anything. Fix this on the Trust page, or publish anyway.`}
        maxWidth={460}
        footer={
          <>
            <Button variant="ghost" size="sm" onClick={() => setConfirmPublishOpen(false)}>
              Cancel
            </Button>
            <Button
              size="sm"
              onClick={() => {
                setConfirmPublishOpen(false);
                publish.mutate();
              }}
            >
              Publish anyway
            </Button>
          </>
        }
      />
    </div>
  );
}
