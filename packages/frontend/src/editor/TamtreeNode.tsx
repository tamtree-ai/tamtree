/**
 * Canvas node, styled after the demo's `.node` (190px card, icon tile,
 * title/subtitle, status ring). Handles are generated from the §17.2
 * manifest: data ports (`main`/`error`) enter left and leave right; `ai_*`
 * cluster ports enter at the bottom (Agent root) and leave from the top
 * (sub-nodes). Port accents come from PORT_COLORS — the error port reads
 * critical; the run-status ring uses the reserved status colors.
 */

import { Handle, Position, type NodeProps } from '@xyflow/react';
import { useQuery } from '@tanstack/react-query';
import { memo } from 'react';

import { listKnowledgeBases } from '../lib/knowledge';
import { cn } from '../lib/utils';
import type { CanvasNode } from './convert';
import { isKnowledgeBound, knowledgeSubtitle } from './knowledge-nodes';
import { PORT_COLORS } from './ports';
import { KIND_TILE } from './tiles';
import { TONE_DOT, healthBadge } from './trigger-health';
import type { PortSpec, RunStatus } from './types';

const DATA_PORT_TYPES = new Set(['main', 'error']);

const STATUS_RING: Record<RunStatus, string | null> = {
  idle: null,
  running: 'bg-running',
  succeeded: 'bg-good',
  failed: 'bg-critical',
};

function offsetPercent(index: number, count: number): string {
  return `${((index + 1) / (count + 1)) * 100}%`;
}

function PortHandle({
  port,
  index,
  count,
  direction,
  labeled,
}: {
  port: PortSpec;
  index: number;
  count: number;
  direction: 'in' | 'out';
  labeled: boolean;
}) {
  const isData = DATA_PORT_TYPES.has(port.type);
  const position = isData
    ? direction === 'in'
      ? Position.Left
      : Position.Right
    : direction === 'in'
      ? Position.Bottom
      : Position.Top;
  const offset = offsetPercent(index, count);
  const placement =
    position === Position.Left || position === Position.Right
      ? { top: offset }
      : { left: offset };

  return (
    <>
      <Handle
        id={`${direction}-${port.name}`}
        type={direction === 'in' ? 'target' : 'source'}
        position={position}
        title={`${port.name} (${port.type})`}
        style={{
          ...placement,
          width: 10,
          height: 10,
          background: 'var(--surface)',
          border: `2px solid ${PORT_COLORS[port.type]}`,
        }}
      />
      {labeled && (
        <span
          className="pointer-events-none absolute text-[9.5px] font-semibold text-ink-3"
          style={
            position === Position.Right
              ? { right: 10, top: offset, transform: 'translateY(-50%)' }
              : position === Position.Left
                ? { left: 10, top: offset, transform: 'translateY(-50%)' }
                : position === Position.Bottom
                  ? { left: offset, bottom: 8, transform: 'translateX(-50%)' }
                  : { left: offset, top: 8, transform: 'translateX(-50%)' }
          }
        >
          {port.name}
        </span>
      )}
    </>
  );
}

export const TamtreeNode = memo(function TamtreeNode({
  data,
  selected,
}: NodeProps<CanvasNode>) {
  const { instance, manifest, runStatus, pinned, health, lintMessage } = data;
  const tile = KIND_TILE[manifest?.kind ?? 'action'];
  const ring = STATUS_RING[runStatus];
  // P12.2 TR10e: only registered triggers carry health, so the dot's presence
  // is itself the "this is live" signal.
  const badge = health ? healthBadge(health) : null;
  // P9.3: a KB-bound step names the base it is bound to, in place of its
  // category — "indexes into Support docs" is the fact somebody scanning a
  // canvas needs, and "Knowledge" is one they can already see from the tile.
  // `enabled` keeps a flow with no knowledge step from fetching the list at
  // all; every node that does want it shares one query through TanStack, so a
  // canvas of ten makes one request.
  const bound = isKnowledgeBound(instance.type);
  const bases = useQuery({
    queryKey: ['knowledge-bases'],
    queryFn: listKnowledgeBases,
    enabled: bound,
  });
  const subtitle = bound
    ? knowledgeSubtitle(
        instance.type,
        instance.params.kb_id,
        new Map((bases.data?.items ?? []).map((kb) => [kb.id, kb.name])),
      )
    : null;

  const inputs = manifest?.inputs ?? [];
  const outputs = manifest?.outputs ?? [];
  const dataIn = inputs.filter((port) => DATA_PORT_TYPES.has(port.type));
  const aiIn = inputs.filter((port) => !DATA_PORT_TYPES.has(port.type));
  const dataOut = outputs.filter((port) => DATA_PORT_TYPES.has(port.type));
  const aiOut = outputs.filter((port) => !DATA_PORT_TYPES.has(port.type));

  return (
    <div
      className={cn(
        'relative w-[190px] rounded-[12px] border-[1.5px] border-hairline-2 bg-surface text-[12.5px] shadow-card',
        lintMessage && 'border-warning',
        selected && 'border-brand shadow-card-lg ring-[3px] ring-brand-soft-2',
      )}
    >
      <div className="flex items-center gap-2 px-[11px] py-[9px]">
        <span
          aria-hidden
          className={cn(
            'flex h-[26px] w-[26px] shrink-0 items-center justify-center rounded-[7px] text-[13px]',
            tile.className,
          )}
        >
          {tile.glyph}
        </span>
        <span className="min-w-0">
          <span className="block leading-[1.25] font-[650] text-ink">
            {manifest?.display_name ?? instance.type}
          </span>
          <span className="block truncate text-[11px] text-ink-3" title={subtitle ?? undefined}>
            {subtitle ?? manifest?.category ?? 'Unknown type'}
          </span>
        </span>
      </div>
      {lintMessage && (
        <div
          role="alert"
          title={lintMessage}
          className="flex items-start gap-1.5 border-t border-warning-soft bg-warning-soft px-[11px] py-[6px] text-[11px] leading-[1.35] font-medium text-warning-ink"
        >
          <span aria-hidden>⚠</span>
          <span className="min-w-0">{lintMessage}</span>
        </div>
      )}
      <div className="flex items-center gap-1.5 border-t border-hairline px-[11px] py-[7px] font-mono text-[11px] text-ink-3">
        <span className="min-w-0 truncate">{instance.id}</span>
        {pinned && (
          <span
            title="Test runs reuse this step’s pinned output"
            className="ml-auto shrink-0 rounded-full bg-brand-soft-2 px-1.5 font-sans text-[10px] font-semibold text-brand-ink"
          >
            📌 Pinned
          </span>
        )}
        {badge && (
          <span
            role="status"
            aria-label={`Trigger: ${badge.label}`}
            title={badge.tooltip}
            className={cn(
              'shrink-0 rounded-full',
              !pinned && 'ml-auto',
              'h-2 w-2',
              TONE_DOT[badge.tone],
            )}
          />
        )}
      </div>

      {ring && (
        <span
          className={cn(
            'absolute -top-[5px] -right-[5px] h-3 w-3 rounded-full border-2 border-surface',
            ring,
          )}
        />
      )}

      {dataIn.map((port, index) => (
        <PortHandle
          key={`in-${port.name}`}
          port={port}
          index={index}
          count={dataIn.length}
          direction="in"
          labeled={false}
        />
      ))}
      {dataOut.map((port, index) => (
        <PortHandle
          key={`out-${port.name}`}
          port={port}
          index={index}
          count={dataOut.length}
          direction="out"
          labeled={dataOut.length > 1}
        />
      ))}
      {aiIn.map((port, index) => (
        <PortHandle
          key={`in-${port.name}`}
          port={port}
          index={index}
          count={aiIn.length}
          direction="in"
          labeled={aiIn.length > 1}
        />
      ))}
      {aiOut.map((port, index) => (
        <PortHandle
          key={`out-${port.name}`}
          port={port}
          index={index}
          count={aiOut.length}
          direction="out"
          labeled={false}
        />
      ))}
    </div>
  );
});
