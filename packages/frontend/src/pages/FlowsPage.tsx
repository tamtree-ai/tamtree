/**
 * /flows — the workflows list (P2.6): every draft in the workspace, newest
 * change first, plus the WS9 entry point ("New workflow" → choose pipeline
 * or crew → starter draft → straight into the canvas).
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { useNavigate } from 'react-router';

import { Button } from '../components/ui/button';
import { newNodeInstance } from '../editor/convert';
import type { FlowDefinition, NodeManifest } from '../editor/types';
import { api } from '../lib/api';
import { createFlow, listFlows } from '../lib/flows';
import { relativeTime } from '../lib/format';

const TRIGGER_TYPE = 'tamtree.manual_trigger';
const AGENT_TYPE = 'tamtree.agent';

export type WorkflowKind = 'pipeline' | 'crew';

export function pipelineStarterDefinition(
  manifests: Map<string, NodeManifest>,
): FlowDefinition {
  const trigger = manifests.get(TRIGGER_TYPE);
  const nodes = trigger ? [newNodeInstance(trigger, { x: 80, y: 160 }, new Set())] : [];
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes,
    connections: [],
    nodes_in_order: nodes.map((node) => node.id),
  };
}

/** WS9 crew journey: Agent root on a blank canvas — no trigger placeholder. */
export function crewStarterDefinition(manifests: Map<string, NodeManifest>): FlowDefinition {
  const agent = manifests.get(AGENT_TYPE);
  const nodes = agent ? [newNodeInstance(agent, { x: 80, y: 160 }, new Set())] : [];
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'crew',
    nodes,
    connections: [],
    nodes_in_order: nodes.map((node) => node.id),
  };
}

/** @deprecated use pipelineStarterDefinition */
export const starterDefinition = pipelineStarterDefinition;

export function starterDefinitionFor(
  kind: WorkflowKind,
  manifests: Map<string, NodeManifest>,
): FlowDefinition {
  return kind === 'crew' ? crewStarterDefinition(manifests) : pipelineStarterDefinition(manifests);
}

export function FlowsPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [dialogOpen, setDialogOpen] = useState(false);
  const [kind, setKind] = useState<WorkflowKind>('pipeline');
  const flows = useQuery({ queryKey: ['flows'], queryFn: listFlows });
  const manifestsQuery = useQuery({
    queryKey: ['node-types'],
    queryFn: () => api<{ items: NodeManifest[] }>('/api/node-types'),
    staleTime: 5 * 60_000,
  });

  const create = useMutation({
    mutationFn: (workflowKind: WorkflowKind) => {
      const manifests = new Map(
        (manifestsQuery.data?.items ?? []).map((manifest) => [manifest.name, manifest]),
      );
      const definition = starterDefinitionFor(workflowKind, manifests);
      return createFlow('Untitled workflow', definition, workflowKind);
    },
    onSuccess: (flow) => {
      setDialogOpen(false);
      void queryClient.invalidateQueries({ queryKey: ['flows'] });
      void navigate(`/flows/${flow.id}/edit`);
    },
  });

  const openDialog = () => {
    setKind('pipeline');
    setDialogOpen(true);
  };

  return (
    <div className="p-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-ink">Workflows</h1>
          <p className="mt-1 text-sm text-ink-3">
            Build a pipeline or crew on the canvas, test it, then publish it.
          </p>
        </div>
        <Button onClick={openDialog} disabled={create.isPending || !manifestsQuery.data}>
          New workflow
        </Button>
      </div>

      {flows.isLoading && <p className="mt-6 text-sm text-ink-3">Loading…</p>}
      {flows.isError && (
        <p className="mt-6 text-sm text-critical-ink">
          Couldn’t load your workflows — refresh to try again.
        </p>
      )}

      {flows.data && flows.data.items.length === 0 && (
        <div className="mt-6 flex flex-col items-center justify-center rounded border border-dashed border-hairline-2 bg-surface px-6 py-16 text-center">
          <p className="text-sm text-ink-2">No workflows yet.</p>
          <p className="mt-1 text-xs text-ink-3">
            Start from scratch — templates arrive with the gallery (P9.4).
          </p>
          <Button
            className="mt-4"
            variant="soft"
            onClick={openDialog}
            disabled={create.isPending || !manifestsQuery.data}
          >
            Create your first workflow
          </Button>
        </div>
      )}

      {flows.data && flows.data.items.length > 0 && (
        <div className="mt-6 overflow-hidden rounded border border-hairline bg-surface shadow-card">
          <table className="w-full text-left text-[13.5px]">
            <thead>
              <tr className="border-b border-hairline text-[12px] uppercase tracking-wide text-ink-3">
                <th className="px-4.5 py-2.5 font-semibold">Name</th>
                <th className="px-4.5 py-2.5 font-semibold">Type</th>
                <th className="px-4.5 py-2.5 font-semibold">Status</th>
                <th className="px-4.5 py-2.5 font-semibold">Steps</th>
                <th className="px-4.5 py-2.5 font-semibold">Last change</th>
              </tr>
            </thead>
            <tbody>
              {flows.data.items.map((flow) => (
                <tr
                  key={flow.id}
                  className="cursor-pointer border-b border-hairline last:border-b-0 hover:bg-surface-2"
                  onClick={() => void navigate(`/flows/${flow.id}/edit`)}
                >
                  <td className="px-4.5 py-3 font-medium text-ink">{flow.name}</td>
                  <td className="px-4.5 py-3">
                    <span
                      className={
                        flow.flow_type === 'crew'
                          ? 'rounded-full bg-brand-soft px-2 py-0.5 text-[12px] font-semibold text-brand-ink'
                          : 'rounded-full bg-running-soft px-2 py-0.5 text-[12px] font-semibold text-running-ink'
                      }
                    >
                      {flow.flow_type === 'crew' ? 'Crew' : 'Pipeline'}
                    </span>
                  </td>
                  <td className="px-4.5 py-3">
                    {flow.published_version > 0 ? (
                      <span className="rounded-full bg-good-soft px-2 py-0.5 text-[12px] font-semibold text-good-ink">
                        Published v{flow.published_version}
                      </span>
                    ) : (
                      <span className="rounded-full bg-neutral-soft px-2 py-0.5 text-[12px] font-semibold text-ink-2">
                        Draft
                      </span>
                    )}
                  </td>
                  <td className="px-4.5 py-3 text-ink-2">{flow.definition?.nodes.length ?? 0}</td>
                  <td className="px-4.5 py-3 text-ink-3">{relativeTime(flow.updated_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {dialogOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 p-4"
          role="presentation"
          onClick={() => setDialogOpen(false)}
        >
          <div
            role="dialog"
            aria-labelledby="new-workflow-title"
            className="w-full max-w-lg rounded border border-hairline bg-surface shadow-card"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="flex items-start justify-between border-b border-hairline px-5 py-4">
              <div>
                <h2 id="new-workflow-title" className="text-[15px] font-semibold text-ink">
                  New workflow
                </h2>
                <p className="mt-0.5 text-[13px] text-ink-3">You can change all of this later.</p>
              </div>
              <button
                type="button"
                className="text-ink-3 hover:text-ink"
                aria-label="Close"
                onClick={() => setDialogOpen(false)}
              >
                ✕
              </button>
            </div>
            <div className="space-y-4 px-5 py-4">
              <div>
                <p className="mb-2 text-[12.5px] font-semibold text-ink-2">How should it work?</p>
                <div className="grid gap-2">
                  <button
                    type="button"
                    className={`rounded border px-3.5 py-3 text-left transition-colors ${
                      kind === 'pipeline'
                        ? 'border-brand bg-brand-soft/40'
                        : 'border-hairline hover:bg-surface-2'
                    }`}
                    onClick={() => setKind('pipeline')}
                  >
                    <span className="block text-[13.5px] font-semibold text-ink">
                      Step by step
                    </span>
                    <span className="mt-1 block text-[12.5px] leading-snug text-ink-3">
                      Runs fixed steps in order — best for moving data, notifications, and syncs.
                    </span>
                  </button>
                  <button
                    type="button"
                    className={`rounded border px-3.5 py-3 text-left transition-colors ${
                      kind === 'crew'
                        ? 'border-brand bg-brand-soft/40'
                        : 'border-hairline hover:bg-surface-2'
                    }`}
                    onClick={() => setKind('crew')}
                  >
                    <span className="block text-[13.5px] font-semibold text-ink">AI crew</span>
                    <span className="mt-1 block text-[12.5px] leading-snug text-ink-3">
                      An agent figures out the steps as it goes — best for chat, research, and
                      judgement calls.
                    </span>
                  </button>
                </div>
              </div>
            </div>
            <div className="flex items-center gap-2 border-t border-hairline px-5 py-3.5">
              <p className="text-[12px] text-ink-3">Starts as a draft — nothing runs until you publish.</p>
              <span className="ml-auto" />
              <Button variant="ghost" size="sm" onClick={() => setDialogOpen(false)}>
                Cancel
              </Button>
              <Button size="sm" disabled={create.isPending} onClick={() => create.mutate(kind)}>
                {create.isPending ? 'Creating…' : 'Create & open canvas'}
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
