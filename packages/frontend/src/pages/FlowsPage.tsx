/**
 * /flows — the workflows list (P2.6): every draft in the workspace, newest
 * change first, plus the WS9 entry point ("New workflow" → a manual-trigger
 * starter draft → straight into the canvas).
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router';

import { Button } from '../components/ui/button';
import { newNodeInstance } from '../editor/convert';
import type { FlowDefinition, NodeManifest } from '../editor/types';
import { api } from '../lib/api';
import { createFlow, listFlows } from '../lib/flows';

const TRIGGER_TYPE = 'tamtree.manual_trigger';

export function starterDefinition(manifests: Map<string, NodeManifest>): FlowDefinition {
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

function relativeTime(iso: string): string {
  const seconds = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (seconds < 60) return 'just now';
  if (seconds < 3600) return `${Math.floor(seconds / 60)} min ago`;
  if (seconds < 86_400) return `${Math.floor(seconds / 3600)} h ago`;
  return new Date(iso).toLocaleDateString();
}

export function FlowsPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const flows = useQuery({ queryKey: ['flows'], queryFn: listFlows });
  const manifestsQuery = useQuery({
    queryKey: ['node-types'],
    queryFn: () => api<{ items: NodeManifest[] }>('/api/node-types'),
    staleTime: 5 * 60_000,
  });

  const create = useMutation({
    mutationFn: () => {
      const manifests = new Map(
        (manifestsQuery.data?.items ?? []).map((manifest) => [manifest.name, manifest]),
      );
      return createFlow('Untitled workflow', starterDefinition(manifests));
    },
    onSuccess: (flow) => {
      void queryClient.invalidateQueries({ queryKey: ['flows'] });
      void navigate(`/flows/${flow.id}/edit`);
    },
  });

  return (
    <div className="p-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-ink">Workflows</h1>
          <p className="mt-1 text-sm text-ink-3">
            Build a pipeline on the canvas, test it with real data, then publish it.
          </p>
        </div>
        <Button onClick={() => create.mutate()} disabled={create.isPending || !manifestsQuery.data}>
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
            onClick={() => create.mutate()}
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
    </div>
  );
}
