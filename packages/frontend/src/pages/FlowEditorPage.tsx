/**
 * /flows/:id/edit — the WS5 pipeline canvas over a persisted draft (P2.6).
 * Loads the flow's draft definition, saves edits back with PUT, and runs
 * the draft ("Test run", §6.2): POST …/test-run then live §17.4 events over
 * SSE drive the node status rings and the per-node output drawer.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useCallback, useMemo, useRef, useState } from 'react';
import { Link, useParams } from 'react-router';

import { Button } from '../components/ui/button';
import { FlowCanvas } from '../editor/FlowCanvas';
import { FlowSettingsDialog } from '../editor/FlowSettingsDialog';
import { GateStatusBanner } from '../editor/GateStatusBanner';
import { PublishControls } from '../editor/PublishControls';
import { VersionHistoryDialog } from '../editor/VersionHistoryDialog';
import type { FlowLintIssue } from '../editor/flow-lint';
import { applyRunEvent, newRunProgress, type RunProgress } from '../editor/run';
import { runAffordance } from '../editor/run-affordance';
import type { FlowDefinition, FlowSettings, NodeManifest } from '../editor/types';
import { useRunStream } from '../hooks/useRunStream';
import { api, runTriggerErrorMessage } from '../lib/api';
import {
  activateFlow,
  deactivateFlow,
  getFlow,
  publishFlow,
  startTestRun,
  updateFlow,
  type StudioFlow,
} from '../lib/flows';

const RUN_LABEL: Record<RunProgress['status'], string> = {
  running: 'Running…',
  succeeded: 'Run succeeded',
  failed: 'Run failed',
};

const RUN_CHIP: Record<RunProgress['status'], string> = {
  running: 'bg-running-soft text-running-ink',
  succeeded: 'bg-good-soft text-good-ink',
  failed: 'bg-critical-soft text-critical-ink',
};

export function FlowEditorPage() {
  const { id = '' } = useParams();
  const queryClient = useQueryClient();

  const manifestsQuery = useQuery({
    queryKey: ['node-types'],
    queryFn: () => api<{ items: NodeManifest[] }>('/api/node-types'),
    staleTime: 5 * 60_000,
  });
  const flowQuery = useQuery({ queryKey: ['flow', id], queryFn: () => getFlow(id) });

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
  /* Crew lint issues from the canvas (Task 1.2) — block Publish, and surface
     flow-level ones (e.g. "add an Agent") that have no node to chip. */
  const [lintIssues, setLintIssues] = useState<FlowLintIssue[]>([]);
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

  const save = useMutation({
    mutationFn: () => {
      const definition = draft.current ?? flowQuery.data?.definition ?? undefined;
      return updateFlow(id, definition ? { definition } : {});
    },
    onSuccess: onFlowChanged,
  });

  const onSaveSettings = useCallback(
    (settings: FlowSettings) => {
      const base = draft.current ?? flowQuery.data?.definition;
      if (base) draft.current = { ...base, settings };
      setSettingsOpen(false);
      save.mutate();
    },
    [flowQuery.data, save],
  );

  const publish = useMutation({
    mutationFn: async () => {
      // Publish what's on the canvas: persist the draft first (§WS1).
      if (draft.current) await updateFlow(id, { definition: draft.current });
      return publishFlow(id);
    },
    onSuccess: onFlowChanged,
  });

  const toggleActive = useMutation({
    mutationFn: (next: boolean) => (next ? activateFlow(id) : deactivateFlow(id)),
    onSuccess: onFlowChanged,
  });

  const run = useMutation({
    mutationFn: async (startNodeId?: string) => {
      // Test the draft as it stands: persist the canvas state first (§6.2).
      if (draft.current) await updateFlow(id, { definition: draft.current });
      return startTestRun(id, startNodeId);
    },
    onSuccess: (started) => {
      setProgress(newRunProgress(started.id));
      setActiveRunId(started.id);
    },
  });

  const flow = flowQuery.data;
  const editorDefinition = useMemo((): FlowDefinition | null => {
    if (!flow?.definition) return null;
    return { ...flow.definition, flow_type: flow.flow_type };
  }, [flow]);

  if (flowQuery.isLoading || manifestsQuery.isLoading) {
    return <div className="flex h-full items-center justify-center text-ink-3">Loading…</div>;
  }
  if (flowQuery.isError || manifestsQuery.isError || !editorDefinition) {
    return (
      <div className="flex h-full items-center justify-center text-critical-ink">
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
  /* Flow-level lint (no node to chip, e.g. "add an Agent") surfaces in the
     header; any lint issue blocks Publish until it is fixed (DoD-1). */
  const flowLevelLint = lintIssues.filter((issue) => issue.nodeId === null);
  const publishBlockedReason =
    lintIssues.length > 0 ? 'Fix the crew issues on the canvas before publishing' : null;
  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-3 border-b border-hairline bg-surface px-4 py-2">
        <Link to="/flows" className="text-[13px] font-medium text-ink-3 hover:text-ink">
          ← Workflows
        </Link>
        <span className="text-[14px] font-[650] text-ink">{flow!.name}</span>
        <span
          className={
            flow!.flow_type === 'crew'
              ? 'rounded-full bg-brand-soft px-2 py-0.5 text-[12px] font-semibold text-brand-ink'
              : 'rounded-full bg-running-soft px-2 py-0.5 text-[12px] font-semibold text-running-ink'
          }
        >
          {flow!.flow_type === 'crew' ? 'AI crew' : 'Step-by-step'}
        </span>
        {flow!.flow_type === 'crew' && (
          <span className="hidden text-[12px] text-ink-3 sm:inline">
            Runs through conversations — test it in the chat panel.
          </span>
        )}
        {flowLevelLint.map((issue) => (
          <span key={issue.message} className="truncate text-[12.5px] font-medium text-warning-ink">
            ⚠ {issue.message}
          </span>
        ))}
        {progress && (
          <span
            className={`rounded-full px-2 py-0.5 text-[12px] font-semibold ${RUN_CHIP[progress.status]}`}
          >
            {RUN_LABEL[progress.status]}
          </span>
        )}
        {progress?.error && (
          <span className="truncate text-[12.5px] text-critical-ink">{progress.error}</span>
        )}
        {run.isError && (
          <span className="truncate text-[12.5px] text-critical-ink">
            {runTriggerErrorMessage(run.error)}
          </span>
        )}
        {progress && progress.status !== 'running' && (
          <Link
            to={`/runs/${progress.runId}`}
            className="text-[12.5px] font-medium text-brand-ink hover:underline"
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
          onPublish={() => publish.mutate()}
          onToggleActive={(next) => toggleActive.mutate(next)}
        />
        <Button variant="ghost" size="sm" onClick={() => save.mutate()} disabled={save.isPending}>
          {save.isPending ? 'Saving…' : 'Save'}
        </Button>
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
      <GateStatusBanner
        flowId={id}
        publishStatus={flow!.publish_status}
        onSettled={onGateSettled}
      />
      <div className="min-h-0 flex-1">
        <FlowCanvas
          flowId={id}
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
          runPending={run.isPending || running}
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
      {settingsOpen && (
        <FlowSettingsDialog
          flowId={id}
          settings={(draft.current ?? editorDefinition)?.settings}
          onClose={() => setSettingsOpen(false)}
          onSave={onSaveSettings}
        />
      )}
    </div>
  );
}
