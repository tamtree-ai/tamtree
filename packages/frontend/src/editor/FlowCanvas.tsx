/**
 * The editor surface: node palette (P2.4) beside the React Flow canvas,
 * mirroring the demo's `.canvas-wrap` (240px left panel + canvas). Owns the
 * nodes/edges state for an in-memory draft (persistence lands with P2.6),
 * rejects port-incompatible connections via `arePortsCompatible` before an
 * edge can be drawn, and keeps the demo canvas look (dot grid on `--page`,
 * hairline edges, brand accent when selected). Steps land by dragging from
 * the palette to the pointer position, or by click (staggered placement).
 */

import {
  addEdge,
  Background,
  BackgroundVariant,
  Controls,
  ReactFlow,
  ReactFlowProvider,
  useEdgesState,
  useNodesState,
  useReactFlow,
  type Connection as RFConnection,
  type Edge,
  type IsValidConnection,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { useCallback, useEffect, useMemo, useRef, useState, type DragEvent } from 'react';

import {
  edgeId,
  flowToGraph,
  graphToFlow,
  newNodeInstance,
  type CanvasNode,
} from './convert';
import { NodePalette, PALETTE_DRAG_TYPE } from './NodePalette';
import { CrewChatPanel } from './CrewChatPanel';
import { OutputDrawer } from './OutputDrawer';
import { ParamPanel } from './ParamPanel';
import { arePortsCompatible } from './ports';
import type { RunProgress } from './run';
import { TamtreeNode } from './TamtreeNode';
import type { FlowDefinition, NodeManifest, PinnedData, PinnedItem, PortType } from './types';
import { cn } from '../lib/utils';

const NODE_TYPES = { tamtree: TamtreeNode };

/* Land the pointer on the node's header rather than its corner. */
const DROP_OFFSET = { x: 95, y: 24 };

function handleName(handle: string | null | undefined, prefix: 'in-' | 'out-'): string {
  if (!handle) return 'main';
  return handle.startsWith(prefix) ? handle.slice(prefix.length) : handle;
}

export interface EditorSidePanelProps {
  /** Crew editor: chat panel is the default third column (deselected). */
  showCrewChat: boolean;
  /** Persisted flow id — crew chat threads are keyed on this. */
  flowId: string;
  /** The selected node, or null when nothing is selected. */
  selected: CanvasNode | null;
  selectedId: string | null;
  upstreamNames: string[];
  upstreamSteps: { id: string; name: string }[];
  runId?: string;
  pinnedData: PinnedData;
  onParamChange: (name: string, value: unknown) => void;
  onCredentialChange: (type: string, credentialId: string) => void;
  onRunFrom?: (nodeId: string) => void;
  runPending?: boolean;
}

/**
 * The editor's third column. Pipelines always show the node inspector
 * (`ParamPanel`). Crews show the inspector while a node is selected and the
 * crew chat otherwise — the chat stays mounted (hidden via CSS) so selecting a
 * node never resets its conversation/SSE state (see CrewChatPanel). Exactly one
 * child occupies the grid cell at a time. Extracted so the gating is unit
 * testable without mounting React Flow.
 */
export function EditorSidePanel({
  showCrewChat,
  flowId,
  selected,
  selectedId,
  upstreamNames,
  upstreamSteps,
  runId,
  pinnedData,
  onParamChange,
  onCredentialChange,
  onRunFrom,
  runPending,
}: EditorSidePanelProps) {
  return (
    <>
      {showCrewChat && (
        <div className={cn('min-h-0', selected && 'hidden')}>
          <CrewChatPanel flowId={flowId} />
        </div>
      )}
      {(!showCrewChat || selected) && (
        <ParamPanel
          instance={selected?.data.instance ?? null}
          manifest={selected?.data.manifest ?? null}
          upstreamNames={upstreamNames}
          upstreamSteps={upstreamSteps}
          runId={runId}
          pinnedData={pinnedData}
          onChange={onParamChange}
          onCredentialChange={onCredentialChange}
          onRunFrom={
            onRunFrom && selectedId && !showCrewChat ? () => onRunFrom(selectedId) : undefined
          }
          runFromDisabled={runPending}
        />
      )}
    </>
  );
}

export interface FlowCanvasProps {
  definition: FlowDefinition;
  manifests: Map<string, NodeManifest>;
  /** Persisted flow id — crew chat threads are keyed on this. */
  flowId: string;
  /** Called with the serialized draft after every graph edit (P2.6 save). */
  onDefinitionChange?: (definition: FlowDefinition) => void;
  /** Live test-run progress: drives the node rings + the output drawer. */
  run?: RunProgress | null;
  /** Partial execution (P3.4): start a test run from the given step. */
  onRunFrom?: (nodeId: string) => void;
  /** Disables "Run from here" while a run is already in flight. */
  runPending?: boolean;
}

function FlowCanvasInner({
  definition,
  manifests,
  flowId,
  onDefinitionChange,
  run,
  onRunFrom,
  runPending,
}: FlowCanvasProps) {
  const initial = useMemo(() => flowToGraph(definition, manifests), [definition, manifests]);
  const [nodes, setNodes, onNodesChange] = useNodesState<CanvasNode>(initial.nodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>(initial.edges);
  const [pinnedData, setPinnedData] = useState<PinnedData>(definition.pinned_data ?? {});
  const { screenToFlowPosition } = useReactFlow();
  const wrapper = useRef<HTMLDivElement>(null);
  const clickDrops = useRef(0);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  /* Report the serializable draft upward after every graph edit. Mid-edit
     graphs can be cyclic through main ports — skip those reports (the last
     acyclic draft stands until the cycle is broken). */
  useEffect(() => {
    if (!onDefinitionChange) return;
    try {
      onDefinitionChange(graphToFlow(nodes, edges, definition, pinnedData));
    } catch {
      /* cycle in progress */
    }
  }, [nodes, edges, definition, pinnedData, onDefinitionChange]);

  /* Pin state → node badges. */
  useEffect(() => {
    setNodes((current) =>
      current.map((node) => {
        const pinned = Boolean(pinnedData[node.id]?.length);
        if (Boolean(node.data.pinned) === pinned) return node;
        return { ...node, data: { ...node.data, pinned } };
      }),
    );
  }, [pinnedData, setNodes]);

  const pinNode = useCallback((nodeId: string, items: PinnedItem[]) => {
    setPinnedData((current) => ({ ...current, [nodeId]: items }));
  }, []);

  const unpinNode = useCallback((nodeId: string) => {
    setPinnedData((current) =>
      Object.fromEntries(Object.entries(current).filter(([id]) => id !== nodeId)),
    );
  }, []);

  /* Live run progress → node status rings. */
  useEffect(() => {
    setNodes((current) =>
      current.map((node) => {
        const status = run?.nodes[node.id]?.status ?? 'idle';
        if (node.data.runStatus === status) return node;
        return { ...node, data: { ...node.data, runStatus: status } };
      }),
    );
  }, [run, setNodes]);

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

  const addNode = useCallback(
    (manifest: NodeManifest, position: { x: number; y: number }) => {
      setNodes((current) => {
        const existing = new Set(current.map((node) => node.id));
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
    },
    [setNodes],
  );

  /* Palette click: drop near the canvas center, staggered so repeated adds
     don't stack. */
  const onPaletteAdd = useCallback(
    (manifest: NodeManifest) => {
      const bounds = wrapper.current?.getBoundingClientRect();
      const screen = bounds
        ? { x: bounds.x + bounds.width / 2, y: bounds.y + bounds.height / 2 }
        : { x: 480, y: 360 };
      const stagger = (clickDrops.current = (clickDrops.current + 1) % 8);
      const center = screenToFlowPosition(screen);
      addNode(manifest, {
        x: center.x - DROP_OFFSET.x + stagger * 26,
        y: center.y - DROP_OFFSET.y + stagger * 26,
      });
    },
    [addNode, screenToFlowPosition],
  );

  const onDragOver = useCallback((event: DragEvent) => {
    if (!event.dataTransfer.types.includes(PALETTE_DRAG_TYPE)) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = 'move';
  }, []);

  const onDrop = useCallback(
    (event: DragEvent) => {
      const name = event.dataTransfer.getData(PALETTE_DRAG_TYPE);
      const manifest = manifests.get(name);
      if (!manifest) return;
      event.preventDefault();
      const position = screenToFlowPosition({ x: event.clientX, y: event.clientY });
      addNode(manifest, { x: position.x - DROP_OFFSET.x, y: position.y - DROP_OFFSET.y });
    },
    [addNode, manifests, screenToFlowPosition],
  );

  /* Track selection for the inspector; React Flow reports the full selection,
     we edit one node at a time so take the first. */
  const onSelectionChange = useCallback(
    ({ nodes: sel }: { nodes: { id: string }[] }) => setSelectedId(sel[0]?.id ?? null),
    [],
  );

  const selected = useMemo(
    () => nodes.find((node) => node.id === selectedId) ?? null,
    [nodes, selectedId],
  );

  const showCrewChat = definition.flow_type === 'crew';

  /* Steps whose edges feed the selected node — the "Insert data" source and the
     expression hints. `upstreamNames` stays derived from it for the code hint. */
  const upstreamSteps = useMemo(() => {
    if (!selected) return [];
    const sources = new Set(
      edges.filter((edge) => edge.target === selected.id).map((edge) => edge.source),
    );
    return nodes
      .filter((node) => sources.has(node.id))
      .map((node) => ({ id: node.id, name: node.data.manifest?.display_name ?? node.id }));
  }, [selected, edges, nodes]);
  const upstreamNames = useMemo(() => upstreamSteps.map((step) => step.name), [upstreamSteps]);

  const onParamChange = useCallback(
    (name: string, value: unknown) => {
      if (!selectedId) return;
      setNodes((current) =>
        current.map((node) =>
          node.id === selectedId
            ? {
                ...node,
                data: {
                  ...node.data,
                  instance: {
                    ...node.data.instance,
                    params: { ...node.data.instance.params, [name]: value },
                  },
                },
              }
            : node,
        ),
      );
    },
    [selectedId, setNodes],
  );

  /* Manifest credential slots bind like params, but into the §17.10
   * `NodeInstance.credentials` map (slot type -> stored credential id). */
  const onCredentialChange = useCallback(
    (type: string, credentialId: string) => {
      if (!selectedId) return;
      setNodes((current) =>
        current.map((node) =>
          node.id === selectedId
            ? {
                ...node,
                data: {
                  ...node.data,
                  instance: {
                    ...node.data.instance,
                    credentials: { ...node.data.instance.credentials, [type]: credentialId },
                  },
                },
              }
            : node,
        ),
      );
    },
    [selectedId, setNodes],
  );

  return (
    <div
      className={
        showCrewChat
          ? 'grid h-full grid-cols-[240px_1fr_380px]'
          : 'grid h-full grid-cols-[240px_1fr_320px]'
      }
    >
      <NodePalette manifests={manifests} onAdd={onPaletteAdd} />
      <div ref={wrapper} className="relative min-w-0">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          nodeTypes={NODE_TYPES}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          onConnect={onConnect}
          onSelectionChange={onSelectionChange}
          isValidConnection={isValidConnection}
          onDragOver={onDragOver}
          onDrop={onDrop}
          deleteKeyCode={['Backspace', 'Delete']}
          defaultEdgeOptions={{ style: { stroke: 'var(--hairline-2)', strokeWidth: 2 } }}
          proOptions={{ hideAttribution: false }}
          fitView
          fitViewOptions={{ maxZoom: 1 }}
          className="bg-page"
        >
          <Background
            variant={BackgroundVariant.Dots}
            gap={22}
            size={1}
            color="var(--hairline-2)"
          />
          <Controls position="bottom-left" showInteractive={false} />
        </ReactFlow>
        {run && selectedId && run.nodes[selectedId] && (
          <OutputDrawer
            runId={run.runId}
            nodeId={selectedId}
            state={run.nodes[selectedId]}
            pinned={Boolean(pinnedData[selectedId]?.length)}
            onPin={(items) => pinNode(selectedId, items)}
            onUnpin={() => unpinNode(selectedId)}
          />
        )}
      </div>
      <EditorSidePanel
        showCrewChat={showCrewChat}
        flowId={flowId}
        selected={selected}
        selectedId={selectedId}
        upstreamNames={upstreamNames}
        upstreamSteps={upstreamSteps}
        runId={run?.runId}
        pinnedData={pinnedData}
        onParamChange={onParamChange}
        onCredentialChange={onCredentialChange}
        onRunFrom={onRunFrom}
        runPending={runPending}
      />
    </div>
  );
}

export function FlowCanvas(props: FlowCanvasProps) {
  return (
    <ReactFlowProvider>
      <FlowCanvasInner {...props} />
    </ReactFlowProvider>
  );
}
