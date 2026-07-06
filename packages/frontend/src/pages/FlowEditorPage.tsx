/**
 * /flows/:id/edit — the WS5 pipeline canvas over a persisted draft (P2.6).
 * Loads the flow's draft definition, saves edits back with PUT, and runs
 * the draft ("Test run", §6.2): POST …/test-run then live §17.4 events over
 * SSE drive the node status rings and the per-node output drawer.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useParams } from 'react-router';

import { Button } from '../components/ui/button';
import { FlowCanvas } from '../editor/FlowCanvas';
import { PublishControls } from '../editor/PublishControls';
import { applyRunEvent, newRunProgress, type RunProgress } from '../editor/run';
import type { FlowDefinition, NodeManifest } from '../editor/types';
import { api } from '../lib/api';
import {
  activateFlow,
  deactivateFlow,
  getFlow,
  publishFlow,
  runStreamUrl,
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
  const source = useRef<EventSource | null>(null);
  useEffect(() => () => source.current?.close(), []);

  const onFlowChanged = useCallback(
    (flow: StudioFlow) => {
      queryClient.setQueryData(['flow', id], flow);
      void queryClient.invalidateQueries({ queryKey: ['flows'] });
    },
    [queryClient, id],
  );

  const save = useMutation({
    mutationFn: () => {
      const definition = draft.current ?? flowQuery.data?.definition ?? undefined;
      return updateFlow(id, definition ? { definition } : {});
    },
    onSuccess: onFlowChanged,
  });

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

  const follow = useCallback((runId: string) => {
    source.current?.close();
    setProgress(newRunProgress(runId));
    const stream = new EventSource(runStreamUrl(runId));
    source.current = stream;
    const onEvent = (event: MessageEvent<string>) => {
      let data: unknown;
      try {
        data = JSON.parse(event.data);
      } catch {
        return;
      }
      setProgress((current) => {
        if (!current || current.runId !== runId) return current;
        const next = applyRunEvent(current, data);
        if (next.status !== 'running') stream.close();
        return next;
      });
    };
    for (const name of ['step_start', 'step_complete', 'run_complete', 'run_failed']) {
      stream.addEventListener(name, onEvent);
    }
  }, []);

  const run = useMutation({
    mutationFn: async (startNodeId?: string) => {
      // Test the draft as it stands: persist the canvas state first (§6.2).
      if (draft.current) await updateFlow(id, { definition: draft.current });
      return startTestRun(id, startNodeId);
    },
    onSuccess: (started) => follow(started.id),
  });

  if (flowQuery.isLoading || manifestsQuery.isLoading) {
    return <div className="flex h-full items-center justify-center text-ink-3">Loading…</div>;
  }
  if (flowQuery.isError || manifestsQuery.isError || !flowQuery.data?.definition) {
    return (
      <div className="flex h-full items-center justify-center text-critical-ink">
        Couldn’t load this workflow — refresh to try again.
      </div>
    );
  }

  const running = progress?.status === 'running';
  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-3 border-b border-hairline bg-surface px-4 py-2">
        <Link to="/flows" className="text-[13px] font-medium text-ink-3 hover:text-ink">
          ← Workflows
        </Link>
        <span className="text-[14px] font-[650] text-ink">{flowQuery.data.name}</span>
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
            {run.error instanceof Error ? run.error.message : 'Couldn’t start the run.'}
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
        <PublishControls
          publishedVersion={flowQuery.data.published_version}
          isActive={flowQuery.data.is_active}
          publishPending={publish.isPending}
          togglePending={toggleActive.isPending}
          onPublish={() => publish.mutate()}
          onToggleActive={(next) => toggleActive.mutate(next)}
        />
        <Button variant="ghost" size="sm" onClick={() => save.mutate()} disabled={save.isPending}>
          {save.isPending ? 'Saving…' : 'Save'}
        </Button>
        <Button
          size="sm"
          onClick={() => run.mutate(undefined)}
          disabled={run.isPending || running}
        >
          ▶ Test run
        </Button>
      </div>
      <div className="min-h-0 flex-1">
        <FlowCanvas
          definition={flowQuery.data.definition}
          manifests={manifests}
          onDefinitionChange={onDefinitionChange}
          run={progress}
          onRunFrom={(nodeId) => run.mutate(nodeId)}
          runPending={run.isPending || running}
        />
      </div>
    </div>
  );
}
