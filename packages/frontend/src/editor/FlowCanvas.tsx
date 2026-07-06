/**
 * React Flow wrapper for the flow editor: owns the nodes/edges state for an
 * in-memory draft (persistence lands with P2.6), rejects port-incompatible
 * connections via `arePortsCompatible` before an edge can be drawn, and keeps
 * the demo canvas look (dot grid on `--page`, hairline edges, brand accent
 * when selected). Add/remove/connect only — the full palette is P2.4.
 */

import {
  addEdge,
  Background,
  BackgroundVariant,
  Controls,
  Panel,
  ReactFlow,
  useEdgesState,
  useNodesState,
  type Connection as RFConnection,
  type Edge,
  type IsValidConnection,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { useCallback, useMemo, useRef, useState } from 'react';

import { Button } from '../components/ui/button';
import {
  edgeId,
  flowToGraph,
  newNodeInstance,
  type CanvasNode,
} from './convert';
import { arePortsCompatible } from './ports';
import { TamtreeNode } from './TamtreeNode';
import type { FlowDefinition, NodeManifest, PortType } from './types';

const NODE_TYPES = { tamtree: TamtreeNode };

function handleName(handle: string | null | undefined, prefix: 'in-' | 'out-'): string {
  if (!handle) return 'main';
  return handle.startsWith(prefix) ? handle.slice(prefix.length) : handle;
}

export interface FlowCanvasProps {
  definition: FlowDefinition;
  manifests: Map<string, NodeManifest>;
}

export function FlowCanvas({ definition, manifests }: FlowCanvasProps) {
  const initial = useMemo(() => flowToGraph(definition, manifests), [definition, manifests]);
  const [nodes, setNodes, onNodesChange] = useNodesState<CanvasNode>(initial.nodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>(initial.edges);
  const [addType, setAddType] = useState('');
  const dropOffset = useRef(0);

  const portType = useCallback(
    (nodeId: string, handle: string | null | undefined, side: 'inputs' | 'outputs') => {
      const node = nodes.find((candidate) => candidate.id === nodeId);
      const name = handleName(handle, side === 'inputs' ? 'in-' : 'out-');
      const spec = node?.data.manifest?.[side].find((port) => port.name === name);
      return spec?.type as PortType | undefined;
    },
    [nodes],
  );

  const isValidConnection: IsValidConnection = useCallback(
    (connection) => {
      if (!connection.source || !connection.target) return false;
      const fromType = portType(connection.source, connection.sourceHandle, 'outputs');
      const toType = portType(connection.target, connection.targetHandle, 'inputs');
      if (!fromType || !toType) return false;
      return arePortsCompatible(fromType, toType);
    },
    [portType],
  );

  const onConnect = useCallback(
    (connection: RFConnection) => {
      const id = edgeId({
        from_node: connection.source,
        from_port: handleName(connection.sourceHandle, 'out-'),
        to_node: connection.target,
        to_port: handleName(connection.targetHandle, 'in-'),
      });
      setEdges((current) => addEdge({ ...connection, id }, current));
    },
    [setEdges],
  );

  const onAddNode = useCallback(() => {
    const manifest = manifests.get(addType);
    if (!manifest) return;
    setNodes((current) => {
      const existing = new Set(current.map((node) => node.id));
      const position = { x: 320 + dropOffset.current * 30, y: 140 + dropOffset.current * 30 };
      dropOffset.current = (dropOffset.current + 1) % 8;
      const instance = newNodeInstance(manifest, position, existing);
      return [
        ...current,
        {
          id: instance.id,
          type: 'tamtree' as const,
          position,
          data: { instance, manifest, runStatus: 'idle' as const },
        },
      ];
    });
  }, [addType, manifests, setNodes]);

  return (
    <ReactFlow
      nodes={nodes}
      edges={edges}
      nodeTypes={NODE_TYPES}
      onNodesChange={onNodesChange}
      onEdgesChange={onEdgesChange}
      onConnect={onConnect}
      isValidConnection={isValidConnection}
      deleteKeyCode={['Backspace', 'Delete']}
      defaultEdgeOptions={{ style: { stroke: 'var(--hairline-2)', strokeWidth: 2 } }}
      proOptions={{ hideAttribution: false }}
      fitView
      fitViewOptions={{ maxZoom: 1 }}
      className="bg-page"
    >
      <Background variant={BackgroundVariant.Dots} gap={22} size={1} color="var(--hairline-2)" />
      <Controls position="bottom-left" showInteractive={false} />
      <Panel
        position="top-left"
        className="flex items-center gap-2 rounded-[9px] border border-hairline bg-surface p-1.5 shadow-card"
      >
        <select
          aria-label="Node type to add"
          className="rounded-[7px] border border-hairline-2 bg-surface px-2 py-[5px] text-[12.5px] text-ink"
          value={addType}
          onChange={(event) => setAddType(event.target.value)}
        >
          <option value="">Add a step…</option>
          {[...manifests.values()].map((manifest) => (
            <option key={manifest.name} value={manifest.name}>
              {manifest.display_name}
            </option>
          ))}
        </select>
        <Button size="sm" variant="soft" disabled={!addType} onClick={onAddNode}>
          Add
        </Button>
      </Panel>
    </ReactFlow>
  );
}
