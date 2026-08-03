/**
 * P10.3 (D-K13) the knowledge-graph explorer: what a knowledge base has worked
 * out its documents are about, and how those things connect.
 *
 * **One hue, not one per type — a deliberate deviation from the phase file.**
 * `10-phase-10.md` asks for "color by type using the dataviz-validated palette",
 * and the palette will not honestly supply it. A force layout is an *all-pairs*
 * form: any node can end up beside any other, so every pair of hues has to be
 * separable, and the validated palette clears the all-pairs floors for its first
 * **three** slots only. Six entity types would need six, which means either
 * inventing hues (the one thing the palette rules forbid outright) or shipping
 * a set that fails CVD separation — six-colour confetti across 300 dots, where
 * the type of any one node is unreadable anyway.
 *
 * So type is encoded where it is actually legible: as a **filter row** above the
 * canvas and as text in the panel. That answers the question colour was for —
 * "show me the people" — better than hunting a hue among hundreds, and
 * filtering repaints nothing, because colour never carried identity to begin
 * with. Size carries magnitude (how many pieces mention a thing) on a
 * square-root scale, and selection carries state.
 *
 * Drawn with `@xyflow/react`, already in the app for the flow editor, so pan and
 * zoom come for free rather than being hand-rolled. Positions come from
 * `layoutGraph`, a pure deterministic function — see its module note on why
 * "the same graph draws the same way twice" is a requirement here.
 */

import {
  Background,
  Controls,
  type Edge,
  type Node,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
} from '@xyflow/react';
import { useQuery } from '@tanstack/react-query';
import { useEffect, useMemo, useState } from 'react';

import {
  type GraphEntity,
  type KnowledgeBase,
  entityTypeLabel,
  fetchGraphEntity,
  fetchKnowledgeGraph,
} from '../../lib/knowledge';
import { cn } from '../../lib/utils';
import { Button } from '../ui/button';
import { Input } from '../ui/input';
import { layoutGraph, radiusFor } from './graph-layout';

/** What the canvas asks for. Matches the endpoint's own default, stated here so
 *  the "showing N of M" line and the request cannot disagree. */
const GRAPH_LIMIT = 300;

interface EntityNodeData extends Record<string, unknown> {
  entity: GraphEntity;
  radius: number;
  selected: boolean;
  /** One hop from the selection. Dimming everything else is what turns a hairball
   *  into an answer to "what is this connected to". */
  adjacent: boolean;
  /** Something is selected, so the rest recedes. Distinct from `!selected`,
   *  which is also true when nothing is selected and nothing should recede. */
  muted: boolean;
}

function EntityNode({ data }: { data: EntityNodeData }) {
  const { entity, radius, selected, adjacent, muted } = data;
  return (
    <div className="flex flex-col items-center gap-1" style={{ width: radius * 2 }}>
      <div
        className={cn(
          'rounded-full border transition-opacity',
          // One hue for every node; only *state* changes it. The selected node
          // takes the brand accent, and everything unrelated recedes — which is
          // what turns a hairball into an answer to "what is this connected to".
          selected ? 'border-brand bg-brand' : 'border-series-1 bg-series-1',
          muted && !selected && !adjacent && 'opacity-25',
        )}
        style={{ width: radius * 2, height: radius * 2 }}
        aria-hidden
      />
      {/* The label is the identity — always present, never replaced by colour.
          Centred under the circle and allowed to overflow it, because a name
          truncated to fit a dot is not a name. */}
      <span
        className={cn(
          'whitespace-nowrap text-[10px] leading-tight text-ink-2',
          muted && !selected && !adjacent && 'opacity-40',
        )}
        style={{ marginLeft: '-50%', marginRight: '-50%', textAlign: 'center' }}
      >
        {entity.name}
      </span>
    </div>
  );
}

const NODE_TYPES = { entity: EntityNode };

function GraphCanvas({
  entities,
  relations,
  selectedId,
  onSelect,
  focusId,
}: {
  entities: GraphEntity[];
  relations: { source: string; target: string; label: string }[];
  selectedId: string | null;
  onSelect: (id: string | null) => void;
  focusId: string | null;
}) {
  const flow = useReactFlow();

  const placed = useMemo(
    () =>
      layoutGraph(
        entities.map((entity) => ({ id: entity.id, weight: entity.chunk_count })),
        relations,
      ),
    [entities, relations],
  );

  const neighbours = useMemo(() => {
    const map = new Map<string, Set<string>>();
    for (const relation of relations) {
      if (!map.has(relation.source)) map.set(relation.source, new Set());
      if (!map.has(relation.target)) map.set(relation.target, new Set());
      map.get(relation.source)!.add(relation.target);
      map.get(relation.target)!.add(relation.source);
    }
    return map;
  }, [relations]);

  const nodes: Node<EntityNodeData>[] = useMemo(() => {
    const adjacentIds = selectedId ? (neighbours.get(selectedId) ?? new Set<string>()) : null;
    return placed.map((position, index) => ({
      id: position.id,
      type: 'entity',
      // Anchored on the node's centre rather than its corner, so a bigger node
      // grows around its position instead of shifting away from its edges.
      position: { x: position.x - position.radius, y: position.y - position.radius },
      data: {
        entity: entities[index],
        radius: position.radius,
        selected: position.id === selectedId,
        adjacent: adjacentIds?.has(position.id) ?? false,
        muted: selectedId !== null,
      },
      draggable: false,
      selectable: true,
    }));
  }, [placed, entities, selectedId, neighbours]);

  const edges: Edge[] = useMemo(
    () =>
      relations.map((relation, index) => ({
        id: `${relation.source}-${relation.target}-${index}`,
        source: relation.source,
        target: relation.target,
        // Shown on hover rather than always: a label per edge is unreadable at
        // any density worth drawing, and the relation's existence is the fact
        // the canvas carries — its wording is a detail you ask for.
        label: undefined,
        title: relation.label,
        style: {
          strokeWidth: 1,
          opacity:
            selectedId === null ||
            relation.source === selectedId ||
            relation.target === selectedId
              ? 0.5
              : 0.12,
        },
      })),
    [relations, selectedId],
  );

  // Jumping to a searched entity is the whole reason the search box is worth
  // having on a capped graph: finding "Acme" among 300 dots by eye is not a
  // thing anyone will do twice.
  useEffect(() => {
    if (!focusId) return;
    const target = placed.find((position) => position.id === focusId);
    if (target) flow.setCenter(target.x, target.y, { zoom: 1.4, duration: 400 });
  }, [focusId, placed, flow]);

  return (
    <ReactFlow
      nodes={nodes}
      edges={edges}
      nodeTypes={NODE_TYPES}
      onNodeClick={(_event, node) => onSelect(node.id === selectedId ? null : node.id)}
      onPaneClick={() => onSelect(null)}
      fitView
      minZoom={0.2}
      maxZoom={2.5}
      nodesDraggable={false}
      nodesConnectable={false}
      proOptions={{ hideAttribution: true }}
      aria-label="Knowledge graph"
    >
      <Background />
      <Controls showInteractive={false} />
    </ReactFlow>
  );
}

function EntityPanel({
  kbId,
  entityId,
  onClose,
  onAsk,
}: {
  kbId: string;
  entityId: string;
  onClose: () => void;
  onAsk: (name: string) => void;
}) {
  const detail = useQuery({
    queryKey: ['knowledge-graph-entity', kbId, entityId],
    queryFn: () => fetchGraphEntity(kbId, entityId),
  });

  if (detail.isPending) {
    return <p className="p-4 text-xs text-ink-3">Loading…</p>;
  }
  if (detail.isError || !detail.data) {
    return <p className="p-4 text-xs text-critical-ink">Couldn’t load this topic.</p>;
  }

  const { entity, related, chunks } = detail.data;
  return (
    <div className="flex h-full flex-col overflow-y-auto p-4">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h4 className="text-[13px] font-semibold text-ink">{entity.name}</h4>
          <p className="text-[11px] text-ink-3">
            {entityTypeLabel(entity.type)} · mentioned in {entity.chunk_count}{' '}
            {entity.chunk_count === 1 ? 'piece' : 'pieces'}
          </p>
        </div>
        <button
          type="button"
          aria-label="Close topic"
          className="text-[11px] text-ink-3 hover:text-ink"
          onClick={onClose}
        >
          Close
        </button>
      </div>

      {entity.description && (
        <p className="mt-2 text-[12px] text-ink-2">{entity.description}</p>
      )}

      <Button
        size="sm"
        variant="secondary"
        className="mt-3 self-start"
        onClick={() => onAsk(entity.name)}
      >
        Search for this
      </Button>

      {related.length > 0 && (
        <div className="mt-4">
          <h5 className="text-[11px] font-semibold tracking-wide text-ink-3 uppercase">
            Connected to
          </h5>
          <ul className="mt-1 flex flex-wrap gap-1">
            {related.map((name) => (
              <li
                key={name}
                className="rounded-full bg-surface-2 px-2 py-0.5 text-[11px] text-ink-2"
              >
                {name}
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="mt-4">
        <h5 className="text-[11px] font-semibold tracking-wide text-ink-3 uppercase">
          Where it appears
        </h5>
        {chunks.length === 0 ? (
          <p className="mt-1 text-[11px] text-ink-3">
            Nothing left mentions it — re-index to tidy the graph.
          </p>
        ) : (
          <ul className="mt-1 grid gap-2">
            {chunks.map((chunk) => (
              <li key={chunk.chunk_id} className="rounded border border-hairline-2 p-2">
                <p className="text-[11px] font-medium text-ink-2">
                  {chunk.document_title || 'Untitled document'}
                </p>
                <p className="mt-0.5 line-clamp-3 text-[11.5px] text-ink-3">{chunk.text}</p>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

export function KnowledgeGraph({
  kb,
  onAsk,
}: {
  kb: KnowledgeBase;
  /** Prefills the playground with an entity name — "what does this base
   *  actually say about Acme" is the question a node click provokes. */
  onAsk?: (query: string) => void;
}) {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [focusId, setFocusId] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [types, setTypes] = useState<Set<string>>(new Set());

  const graph = useQuery({
    queryKey: ['knowledge-graph', kb.id],
    queryFn: () => fetchKnowledgeGraph(kb.id, GRAPH_LIMIT),
  });

  const all = graph.data?.entities ?? [];
  // Which types this graph actually has, in the vocabulary's own order, so the
  // filter row never offers a chip that would empty the canvas.
  const presentTypes = useMemo(() => {
    const order = ['person', 'org', 'product', 'concept', 'place', 'other'];
    const found = new Set(all.map((entity) => entity.type));
    return order.filter((type) => found.has(type));
  }, [all]);

  const entities = useMemo(
    () => (types.size === 0 ? all : all.filter((entity) => types.has(entity.type))),
    [all, types],
  );
  const visible = useMemo(() => new Set(entities.map((entity) => entity.id)), [entities]);
  const relations = useMemo(
    () =>
      (graph.data?.relations ?? []).filter(
        (relation) => visible.has(relation.source) && visible.has(relation.target),
      ),
    [graph.data, visible],
  );

  const matches = useMemo(() => {
    const needle = search.trim().toLowerCase();
    if (!needle) return [];
    return entities
      .filter((entity) => entity.name.toLowerCase().includes(needle))
      .slice(0, 8);
  }, [entities, search]);

  const toggleType = (type: string) => {
    setTypes((current) => {
      const next = new Set(current);
      if (next.has(type)) next.delete(type);
      else next.add(type);
      return next;
    });
    // A filtered-out selection would leave the panel describing something the
    // canvas no longer shows.
    setSelectedId(null);
  };

  const jumpTo = (entity: GraphEntity) => {
    setSelectedId(entity.id);
    setFocusId(entity.id);
    setSearch('');
  };

  if (graph.isPending) {
    return <p className="text-xs text-ink-3">Loading the graph…</p>;
  }
  if (graph.isError) {
    return <p className="text-xs text-critical-ink">Couldn’t load the graph.</p>;
  }
  if (all.length === 0) {
    return (
      <p className="text-xs text-ink-3">
        Nothing here yet. Re-index this knowledge base to build the graph for documents that
        are already indexed.
      </p>
    );
  }

  const total = graph.data?.total_entities ?? all.length;
  const maxWeight = Math.max(...all.map((entity) => entity.chunk_count), 0);

  return (
    <div>
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative">
          <Input
            aria-label="Find a topic"
            placeholder="Find a topic"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            className="w-56"
          />
          {matches.length > 0 && (
            <ul className="absolute z-10 mt-1 w-56 overflow-hidden rounded border border-hairline bg-surface shadow-sm">
              {matches.map((entity) => (
                <li key={entity.id}>
                  <button
                    type="button"
                    className="flex w-full items-baseline justify-between gap-2 px-2 py-1 text-left text-[12px] text-ink hover:bg-nested"
                    onClick={() => jumpTo(entity)}
                  >
                    <span className="truncate">{entity.name}</span>
                    <span className="shrink-0 text-[10.5px] text-ink-3">
                      {entityTypeLabel(entity.type)}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        {/* Type as a filter rather than as colour — see the module note. */}
        {presentTypes.map((type) => (
          <button
            key={type}
            type="button"
            aria-pressed={types.has(type)}
            className={cn(
              'rounded-full border px-2 py-0.5 text-[11px]',
              types.has(type)
                ? 'border-brand bg-brand-soft text-brand-ink'
                : 'border-hairline-2 text-ink-2 hover:text-ink',
            )}
            onClick={() => toggleType(type)}
          >
            {entityTypeLabel(type)}
          </button>
        ))}
      </div>

      <p className="mt-2 text-[11px] text-ink-3">
        {total > all.length
          ? `Showing the ${all.length} most connected topics of ${total}.`
          : `${all.length} ${all.length === 1 ? 'topic' : 'topics'}.`}{' '}
        Bigger circles are mentioned in more pieces.
        {maxWeight > 0 && (
          <span className="ml-2 inline-flex items-center gap-1 align-middle">
            <span
              className="inline-block rounded-full bg-series-1"
              style={{ width: radiusFor(1, maxWeight), height: radiusFor(1, maxWeight) }}
              aria-hidden
            />
            <span
              className="inline-block rounded-full bg-series-1"
              style={{
                width: radiusFor(maxWeight, maxWeight),
                height: radiusFor(maxWeight, maxWeight),
              }}
              aria-hidden
            />
          </span>
        )}
      </p>

      <div className="mt-2 grid gap-3 lg:grid-cols-[1fr_18rem]">
        <div className="h-[26rem] rounded border border-hairline-2 bg-canvas">
          <ReactFlowProvider>
            <GraphCanvas
              entities={entities}
              relations={relations}
              selectedId={selectedId}
              onSelect={setSelectedId}
              focusId={focusId}
            />
          </ReactFlowProvider>
        </div>
        <div className="rounded border border-hairline-2 bg-canvas lg:h-[26rem]">
          {selectedId ? (
            <EntityPanel
              kbId={kb.id}
              entityId={selectedId}
              onClose={() => setSelectedId(null)}
              onAsk={(name) => onAsk?.(name)}
            />
          ) : (
            <p className="p-4 text-[11.5px] text-ink-3">
              Pick a topic to see what it connects to and where it appears.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
