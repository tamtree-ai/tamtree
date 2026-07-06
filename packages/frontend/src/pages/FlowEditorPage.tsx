/**
 * /flows/:id/edit — the WS5 pipeline canvas over the `/api/node-types`
 * manifest catalog. New drafts start from the WS9 template-first empty
 * state's minimal seed: a manual-trigger placeholder. The draft lives in
 * memory only; loading and saving flows arrives with P2.6.
 */

import { useQuery } from '@tanstack/react-query';
import { useMemo } from 'react';

import { FlowCanvas } from '../editor/FlowCanvas';
import { newNodeInstance } from '../editor/convert';
import type { FlowDefinition, NodeManifest } from '../editor/types';
import { api } from '../lib/api';

const TRIGGER_TYPE = 'tamtree.manual_trigger';

function starterDefinition(manifests: Map<string, NodeManifest>): FlowDefinition {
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

export function FlowEditorPage() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ['node-types'],
    queryFn: () => api<{ items: NodeManifest[] }>('/api/node-types'),
    staleTime: 5 * 60_000,
  });

  const manifests = useMemo(
    () => new Map((data?.items ?? []).map((manifest) => [manifest.name, manifest])),
    [data],
  );
  const definition = useMemo(
    () => (data ? starterDefinition(manifests) : null),
    [data, manifests],
  );

  if (isLoading) {
    return <div className="flex h-full items-center justify-center text-ink-3">Loading…</div>;
  }
  if (isError || !definition) {
    return (
      <div className="flex h-full items-center justify-center text-critical-ink">
        Couldn’t load the step catalog — refresh to try again.
      </div>
    );
  }
  return (
    <div className="h-full">
      <FlowCanvas definition={definition} manifests={manifests} />
    </div>
  );
}
