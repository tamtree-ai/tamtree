/**
 * The Trust Centre trend (TC-D13): a single-series line — "messages a check
 * stepped in on", `action <> 'allow'`, the same predicate behind the
 * `actions_taken` hero tile, so the tile and the line can never disagree.
 * Hand-rolled SVG in the `InsightsBarChart` idiom (fixed viewBox,
 * `preserveAspectRatio="none"`, `vector-effect="non-scaling-stroke"`).
 *
 * Highlight spots carry outcome by **shape**, never by hue: `--brand` and
 * `--critical` fail the CVD contrast check (ΔE 6.4 normal / 5.5 deutan), so
 * color can't be the only signal here. A bucket's shape, when more than one
 * outcome fired in it, favors the more severe one — blocked over sent-to-a-
 * human over errored.
 */

import { useId, useState, type KeyboardEvent } from 'react';

import type { GuardrailBucketOut } from '../lib/guardrails';

export interface TrustTimelineProps {
  points: GuardrailBucketOut[];
  bucket: 'hour' | 'day';
  /** Fired when a highlight spot (or its bucket's hit target) is activated —
   * narrows the activity feed below to that bucket via `from`/`to`. */
  onSelectBucket?: (point: GuardrailBucketOut) => void;
}

const W = 560;
const H = 200;
const PAD_L = 28;
const PAD_R = 8;
const PAD_T = 16;
const PAD_B = 22;
const INNER_W = W - PAD_L - PAD_R;
const INNER_H = H - PAD_T - PAD_B;

type Spot = 'blocked' | 'to_human' | 'errored' | null;

function spotFor(point: GuardrailBucketOut): Spot {
  if (point.blocked > 0) return 'blocked';
  if (point.to_human > 0) return 'to_human';
  if (point.errored > 0) return 'errored';
  return null;
}

function bucketLabel(iso: string, bucket: 'hour' | 'day'): string {
  const date = new Date(iso);
  return bucket === 'hour'
    ? date.toLocaleTimeString('en-US', { hour: 'numeric' })
    : date.toLocaleDateString('en-US', { weekday: 'short' });
}

function bucketFullLabel(iso: string, bucket: 'hour' | 'day'): string {
  const date = new Date(iso);
  return bucket === 'hour'
    ? date.toLocaleString('en-US', { weekday: 'short', hour: 'numeric' })
    : date.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' });
}

function outcomeBreakdown(point: GuardrailBucketOut): string {
  const parts: string[] = [];
  if (point.blocked > 0) parts.push(`${point.blocked} blocked or pulled back`);
  if (point.to_human > 0) parts.push(`${point.to_human} sent to a human`);
  if (point.errored > 0) parts.push(`${point.errored} couldn’t run`);
  return parts.length > 0 ? parts.join(' · ') : 'Nothing stepped in';
}

export function TrustTimeline({ points, bucket, onSelectBucket }: TrustTimelineProps) {
  const [hover, setHover] = useState<number | null>(null);
  const gradientId = useId();

  const count = Math.max(points.length, 1);
  const rawMax = Math.max(1, ...points.map((p) => p.stepped_in));
  const max = rawMax * 1.15;
  const slot = INNER_W / count;
  const labelEvery = Math.max(1, Math.ceil(count / 8));
  const allZero = points.every((p) => p.stepped_in === 0);

  const x = (i: number) => PAD_L + slot * i + slot / 2;
  const y = (value: number) => PAD_T + INNER_H - (value / max) * INNER_H;

  const linePath = points
    .map((p, i) => `${i === 0 ? 'M' : 'L'}${x(i)} ${y(p.stepped_in)}`)
    .join(' ');
  const areaPath =
    points.length > 0
      ? `${linePath} L${x(points.length - 1)} ${PAD_T + INNER_H} L${x(0)} ${PAD_T + INNER_H} Z`
      : '';

  const ticks = [0, 1, 2, 3];
  const ariaLabel = allZero
    ? 'Messages a check stepped in, per period: no checks stepped in during this window'
    : `Messages a check stepped in, per period: ${points
        .map((p) => `${bucketFullLabel(p.start, bucket)}, ${p.stepped_in}`)
        .join('; ')}`;

  return (
    <div>
      <div className="relative">
        <svg
          viewBox={`0 0 ${W} ${H}`}
          className="h-auto w-full"
          role="img"
          aria-label={ariaLabel}
          preserveAspectRatio="none"
        >
          <defs>
            <clipPath id={gradientId}>
              <rect x={PAD_L} y={PAD_T} width={INNER_W} height={INNER_H} />
            </clipPath>
          </defs>

          {ticks.map((t) => {
            const value = (max * t) / 3;
            const gy = PAD_T + INNER_H - (INNER_H * t) / 3;
            return (
              <g key={t}>
                <line x1={PAD_L} x2={W - PAD_R} y1={gy} y2={gy} stroke="var(--grid)" strokeWidth={1} />
                <text
                  x={PAD_L - 6}
                  y={gy + 3.5}
                  textAnchor="end"
                  style={{ font: '10.5px var(--font-sans)', fill: 'var(--ink-3)' }}
                >
                  {Math.round(value)}
                </text>
              </g>
            );
          })}

          {points.length > 0 && (
            <g clipPath={`url(#${gradientId})`}>
              <path d={areaPath} fill="var(--brand-soft)" />
              <path
                d={linePath}
                fill="none"
                stroke="var(--brand)"
                strokeWidth={2}
                strokeLinecap="round"
                strokeLinejoin="round"
                vectorEffect="non-scaling-stroke"
              />
            </g>
          )}

          {hover !== null && (
            <line
              x1={x(hover)}
              x2={x(hover)}
              y1={PAD_T}
              y2={PAD_T + INNER_H}
              stroke="var(--ink-3)"
              strokeWidth={1}
              vectorEffect="non-scaling-stroke"
            />
          )}

          {points.map((point, i) => {
            const spot = spotFor(point);
            if (!spot) return null;
            const cx = x(i);
            const cy = y(point.stepped_in);
            const label = `${outcomeBreakdown(point)} — ${bucketFullLabel(point.start, bucket)}`;
            const shared = {
              role: 'button' as const,
              tabIndex: 0,
              'aria-label': label,
              className: 'cursor-pointer focus-visible:outline-2 focus-visible:outline-brand',
              onClick: () => onSelectBucket?.(point),
              onKeyDown: (event: KeyboardEvent) => {
                if (event.key === 'Enter' || event.key === ' ') {
                  event.preventDefault();
                  onSelectBucket?.(point);
                }
              },
            };
            if (spot === 'blocked') {
              return (
                <circle key={point.start} cx={cx} cy={cy} r={4} fill="var(--ink)" stroke="var(--surface)" strokeWidth={2} {...shared} />
              );
            }
            if (spot === 'to_human') {
              return (
                <circle key={point.start} cx={cx} cy={cy} r={4} fill="var(--surface)" stroke="var(--ink)" strokeWidth={2} {...shared} />
              );
            }
            return (
              <rect
                key={point.start}
                x={cx - 4.5}
                y={cy - 4.5}
                width={9}
                height={9}
                fill="var(--surface)"
                stroke="var(--ink)"
                strokeWidth={2}
                transform={`rotate(45 ${cx} ${cy})`}
                {...shared}
              />
            );
          })}

          {points.map((point, i) => (
            <rect
              key={`hit-${point.start}`}
              x={x(i) - slot / 2}
              y={PAD_T}
              width={slot}
              height={INNER_H}
              fill="transparent"
              // A real mousemove, not mouseenter — Chromium resynthesizes
              // hover events after a layout change under a stationary cursor
              // (e.g. an SPA nav landing new DOM under wherever the mouse
              // already was), which made mouseenter fire a phantom tooltip
              // on page load with no actual pointer motion.
              onMouseMove={() => setHover(i)}
              onMouseLeave={() => setHover(null)}
              onClick={() => onSelectBucket?.(point)}
            />
          ))}

          {points.map(
            (point, i) =>
              i % labelEvery === 0 && (
                <text
                  key={`label-${point.start}`}
                  x={x(i)}
                  y={H - 6}
                  textAnchor="middle"
                  style={{ font: '10.5px var(--font-sans)', fill: 'var(--ink-3)' }}
                >
                  {bucketLabel(point.start, bucket)}
                </text>
              ),
          )}
        </svg>

        {hover !== null && points[hover] && (
          <div
            className="pointer-events-none absolute top-2 -translate-x-1/2 rounded border border-hairline bg-popover px-2.5 py-1.5 text-[11.5px] whitespace-nowrap text-ink shadow-card-lg"
            style={{ left: `${(x(hover) / W) * 100}%` }}
          >
            <div className="font-medium">{bucketFullLabel(points[hover].start, bucket)}</div>
            <div className="text-ink-2">
              {points[hover].stepped_in} stepped in
              {points[hover].stepped_in > 0 ? ` — ${outcomeBreakdown(points[hover])}` : ''}
            </div>
          </div>
        )}
      </div>

      <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-[11.5px] text-ink-3">
        <span className="flex items-center gap-1.5">
          <span
            aria-hidden
            className="inline-block size-2 rounded-full"
            style={{ background: 'var(--ink)' }}
          />
          blocked or pulled back
        </span>
        <span className="flex items-center gap-1.5">
          <span
            aria-hidden
            className="inline-block size-2 rounded-full border-2"
            style={{ borderColor: 'var(--ink)' }}
          />
          sent to a human
        </span>
        <span className="flex items-center gap-1.5">
          <span
            aria-hidden
            className="inline-block size-2 rotate-45 border-2"
            style={{ borderColor: 'var(--ink)' }}
          />
          a check couldn’t run
        </span>
      </div>

      {allZero && (
        <p className="mt-2 text-[12px] text-ink-3">No checks stepped in during this window.</p>
      )}

      <table className="sr-only">
        <caption>Messages a check stepped in, per period</caption>
        <thead>
          <tr>
            <th>Period</th>
            <th>Stepped in</th>
            <th>Blocked or pulled back</th>
            <th>Sent to a human</th>
            <th>Couldn’t run</th>
          </tr>
        </thead>
        <tbody>
          {points.map((point) => (
            <tr key={point.start}>
              <td>{bucketFullLabel(point.start, bucket)}</td>
              <td>{point.stepped_in}</td>
              <td>{point.blocked}</td>
              <td>{point.to_human}</td>
              <td>{point.errored}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
