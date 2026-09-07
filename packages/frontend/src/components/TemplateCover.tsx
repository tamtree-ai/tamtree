/**
 * The generated template cover — catalog spec §5. Port of
 * `changes/2026-07-20-templates-page/design/cover.js`, the reference
 * implementation, from a vanilla-DOM builder to React SVG elements: JSX
 * escapes text content automatically, so an entry's `title`/`integrations`
 * (author-supplied strings) never need manual escaping the way the reference
 * implementation's raw DOM `.textContent` assignments did by hand.
 *
 * Pure, deterministic, token-driven: every colour is a declared token, no hex
 * literal and no `http`/`https` string anywhere in the output — no raster
 * assets, no remote references (§5.1). `--warning-*`/`--hairline-2` in the
 * reference implementation are Meridian-v3-retired; this uses their
 * replacements (`--warn-*`/`--line-2`, catalog spec revision §4).
 */

import type { ReactElement } from 'react';

export type StepKind = 'trigger' | 'action' | 'agent' | 'logic' | 'human' | 'sub';

export interface ShapeNodeIn {
  i: number;
  k: StepKind;
  g: string | null;
}

export interface ShapeIn {
  kind: 'pipeline' | 'crew';
  nodes: ShapeNodeIn[];
  edges: [number, number][];
  truncated: boolean;
}

export interface CoverEntry {
  id: string;
  name: string;
  title: string;
  category: string;
  integrations: string[];
  shape: ShapeIn | null;
}

export interface CoverOptions {
  width?: number;
  height?: number;
}

/** §2.1 categories → a two-stop wash. Series + neutral tokens only — status
 *  tokens (--good/--warn/--danger) are reserved for state and never appear
 *  here (design-system rule, catalog spec §5.2). */
export const CATEGORY_PALETTE: Record<string, [string, string]> = {
  'customer-support': ['--brand', '--series-2'],
  sales: ['--series-3', '--series-1'],
  marketing: ['--series-5', '--series-1'],
  finance: ['--series-2', '--series-3'],
  operations: ['--series-1', '--series-5'],
  engineering: ['--ink-3', '--series-1'],
  data: ['--series-1', '--series-2'],
  hr: ['--series-5', '--series-2'],
  research: ['--series-1', '--series-3'],
  content: ['--series-3', '--series-5'],
  personal: ['--series-2', '--series-5'],
  uncategorised: ['--ink-3', '--line-2'],
};

interface NodeSpec {
  fill: string;
  ink: string;
  shape: 'circle' | 'rect' | 'hex' | 'diamond' | 'person' | 'dashed';
}

/** Node classes mirror the canvas exactly (trigger/action/agent/logic/sub),
 *  so the thumbnail teaches the editor. `human` is the approval step. */
const NODE: Record<StepKind, NodeSpec> = {
  trigger: { fill: '--warn-soft', ink: '--warn-ink', shape: 'circle' },
  action: { fill: '--running-soft', ink: '--running-ink', shape: 'rect' },
  agent: { fill: '--brand-soft', ink: '--brand-ink', shape: 'hex' },
  logic: { fill: '--neutral-soft', ink: '--ink-2', shape: 'diamond' },
  human: { fill: '--brand-soft-2', ink: '--brand-ink', shape: 'person' },
  sub: { fill: '--surface-2', ink: '--ink-2', shape: 'dashed' },
};

function v(token: string): string {
  return `var(${token})`;
}

/** Deterministic seed — used only for the wash angle, so a cover never
 *  shifts between renders but two templates in one category still differ
 *  slightly. */
export function seed(text: string): number {
  let hash = 0;
  for (let i = 0; i < text.length; i++) hash = (Math.imul(hash, 31) + text.charCodeAt(i)) | 0;
  return Math.abs(hash);
}

interface Point {
  x: number;
  y: number;
}

/** Pipelines lay out left-to-right, wrapping at 6; crews lay out radially
 *  around the lead. Both keep every node inside a safe inset of `r + pad`. */
function positions(shape: ShapeIn, w: number, h: number, r: number): Point[] {
  const nodes = shape.nodes;
  const pad = r + 6;
  if (shape.kind === 'crew') {
    const cx = w / 2;
    const cy = h / 2;
    const radiusX = Math.min(w / 2 - pad, Math.min(w, h) * 0.46);
    const radiusY = Math.min(h / 2 - pad, Math.min(w, h) * 0.3);
    const pts: Point[] = [{ x: cx, y: cy }];
    const members = nodes.length - 1;
    // Two members read better side-by-side than stacked vertically.
    const start = members <= 2 ? Math.PI : -Math.PI / 2;
    for (let i = 0; i < members; i++) {
      const angle = start + (i * 2 * Math.PI) / Math.max(members, 1);
      pts.push({ x: cx + Math.cos(angle) * radiusX, y: cy + Math.sin(angle) * radiusY });
    }
    return pts;
  }
  const rows = Math.ceil(nodes.length / 6);
  const innerW = w - pad * 2;
  const innerH = h - pad * 2;
  const pts: Point[] = [];
  for (let i = 0; i < nodes.length; i++) {
    const row = Math.floor(i / 6);
    const col = i % 6;
    const count = Math.min(nodes.length - row * 6, 6);
    pts.push({
      x: pad + (innerW / (count + 1)) * (col + 1),
      y: pad + (rows === 1 ? innerH / 2 : (innerH / (rows + 1)) * (row + 1)),
    });
  }
  return pts;
}

/** Plain-language description of the shape (§01 §7's aria-label sentence —
 *  "This is genuinely useful to a screen-reader user and costs one string"). */
export function describeShape(entry: Pick<CoverEntry, 'shape'>): string {
  const shape = entry.shape ?? { kind: 'pipeline' as const, nodes: [], edges: [], truncated: false };
  const nodes = shape.nodes;
  const kinds: Partial<Record<StepKind, number>> = {};
  for (const n of nodes) kinds[n.k] = (kinds[n.k] ?? 0) + 1;
  if (shape.kind === 'crew') {
    return `Crew: a lead agent with ${Math.max(nodes.length - 1, 0)} team members.`;
  }
  const parts: string[] = [];
  if (kinds.trigger) parts.push('a trigger');
  if (kinds.action) parts.push(`${kinds.action} step${kinds.action === 1 ? '' : 's'}`);
  if (kinds.agent) parts.push(`${kinds.agent} agent step${kinds.agent === 1 ? '' : 's'}`);
  if (kinds.human) parts.push(`${kinds.human} approval step${kinds.human === 1 ? '' : 's'}`);
  return `Pipeline: ${parts.join(', ')}.`;
}

function NodeMark({ kind, x, y, r }: { kind: StepKind; x: number; y: number; r: number }) {
  const spec = NODE[kind] ?? NODE.action;
  const bodyProps = {
    fill: v(spec.fill),
    stroke: v(spec.ink),
    strokeWidth: 1.2,
    opacity: 0.95,
  } as const;
  let body: ReactElement;
  if (spec.shape === 'circle' || spec.shape === 'person') {
    body = <circle cx={x} cy={y} r={r} {...bodyProps} />;
  } else if (spec.shape === 'diamond') {
    body = <path d={`M${x} ${y - r}L${x + r} ${y}L${x} ${y + r}L${x - r} ${y}Z`} {...bodyProps} />;
  } else if (spec.shape === 'hex') {
    const h = r * 0.86;
    body = (
      <path
        d={`M${x - r} ${y}L${x - r / 2} ${y - h}L${x + r / 2} ${y - h}L${x + r} ${y}L${x + r / 2} ${y + h}L${x - r / 2} ${y + h}Z`}
        {...bodyProps}
      />
    );
  } else {
    body = (
      <rect
        x={x - r}
        y={y - r * 0.82}
        width={r * 2}
        height={r * 1.64}
        rx={r * 0.42}
        strokeDasharray={spec.shape === 'dashed' ? '3 2.5' : undefined}
        {...bodyProps}
      />
    );
  }
  return (
    <g>
      {body}
      {spec.shape === 'person' && (
        <>
          <circle cx={x} cy={y - r * 0.28} r={r * 0.26} fill={v(spec.ink)} />
          <path
            d={`M${x - r * 0.42} ${y + r * 0.5}a${r * 0.42} ${r * 0.42} 0 0 1 ${r * 0.84} 0`}
            fill="none"
            stroke={v(spec.ink)}
            strokeWidth={1.2}
          />
        </>
      )}
    </g>
  );
}

/**
 * §5: an inline SVG generated purely from `entry` — no framework state, no
 * network. `renderToStaticMarkup`-friendly (same output every call for the
 * same input), so a snapshot test is meaningful.
 */
export function TemplateCover({ entry, width = 320, height = 150 }: { entry: CoverEntry } & CoverOptions) {
  const w = width;
  const h = height;
  const big = w > 500;
  const shape: ShapeIn = entry.shape ?? { kind: 'pipeline', nodes: [], edges: [], truncated: false };
  const palette = CATEGORY_PALETTE[entry.category] ?? CATEGORY_PALETTE.uncategorised;
  const gradId = `wash-${seed(entry.id || entry.name)}-${w}`;
  const label = `${entry.title || entry.name}. ${describeShape(entry)}`;

  const r = big ? 20 : 11;
  const padY = big ? 30 : 10;
  const stripH = big ? 52 : 34;
  const canvasH = h - padY - stripH;
  const pts = positions(shape, w, canvasH, r).map((p) => ({ x: p.x, y: p.y + padY }));

  const integrations = entry.integrations.slice(0, 4);
  const extra = entry.integrations.length - integrations.length;
  const markSize = big ? 26 : 17;
  const x0 = big ? 28 : 18;
  const y0 = h - stripH + (stripH - markSize) / 2 - (big ? 2 : 1);

  return (
    <svg
      viewBox={`0 0 ${w} ${h}`}
      width="100%"
      height="100%"
      preserveAspectRatio="xMidYMid slice"
      role="img"
      aria-label={label}
    >
      <defs>
        <linearGradient id={gradId} x1="0" y1="0" x2="1" y2={seed(entry.name) % 2 ? '1' : '0.6'}>
          <stop offset="0%" stopColor={v(palette[0])} stopOpacity={0.2} />
          <stop offset="100%" stopColor={v(palette[1])} stopOpacity={0.08} />
        </linearGradient>
      </defs>
      <rect x={0} y={0} width={w} height={h} fill={v('--surface-2')} />
      <rect x={0} y={0} width={w} height={h} fill={`url(#${gradId})`} />

      {shape.edges.map(([from, to], index) => {
        const a = pts[from];
        const b = pts[to];
        if (!a || !b) return null;
        const mid = (a.x + b.x) / 2;
        return (
          <path
            key={index}
            d={`M${a.x} ${a.y}C${mid} ${a.y} ${mid} ${b.y} ${b.x} ${b.y}`}
            fill="none"
            stroke={v('--line-2')}
            strokeWidth={big ? 2 : 1.4}
          />
        );
      })}

      {shape.nodes.map((node, index) => {
        const p = pts[index];
        if (!p) return null;
        if (node.g === 'ellipsis') {
          return (
            <text
              key={node.i}
              x={p.x}
              y={p.y + 4}
              textAnchor="middle"
              fill={v('--ink-3')}
              fontSize={big ? 20 : 14}
              fontFamily="system-ui, sans-serif"
            >
              …
            </text>
          );
        }
        // In a crew the lead is drawn larger, so a crew never reads as a pipeline.
        const isLead = shape.kind === 'crew' && index === 0;
        return <NodeMark key={node.i} kind={node.k} x={p.x} y={p.y} r={isLead ? r * 1.45 : r} />;
      })}

      {/* Integration marks: monochrome letter-marks, not vendor logos (§5.2) —
          brand logos fragment the wall and drag in trademark questions. */}
      {integrations.map((slug, index) => {
        const x = x0 + index * (markSize + 6);
        return (
          <g key={slug}>
            <rect
              x={x}
              y={y0}
              width={markSize}
              height={markSize}
              rx={markSize * 0.3}
              fill={v('--surface')}
              stroke={v('--line-2')}
              strokeWidth={1}
            />
            <text
              x={x + markSize / 2}
              y={y0 + markSize * 0.68}
              textAnchor="middle"
              fill={v('--ink-2')}
              fontSize={markSize * 0.5}
              fontWeight={600}
              fontFamily="system-ui, sans-serif"
            >
              {slug.charAt(0).toUpperCase()}
            </text>
          </g>
        );
      })}
      {extra > 0 && (
        <text
          x={x0 + integrations.length * (markSize + 6) + 2}
          y={y0 + markSize * 0.68}
          fill={v('--ink-3')}
          fontSize={markSize * 0.46}
          fontFamily="system-ui, sans-serif"
        >
          +{extra}
        </text>
      )}
    </svg>
  );
}
