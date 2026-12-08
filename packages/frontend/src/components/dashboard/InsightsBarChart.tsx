/**
 * A dependency-free inline-SVG bar chart for the insights dashboard.
 * One value axis (never two — see the dataviz method), thin bars with a 4px
 * rounded top on the last stacked segment, a 2px surface gap between segments,
 * recessive gridlines, and a native `<title>` tooltip per day. Colors are
 * passed in by the caller from the theme tokens so light/dark both work.
 *
 * The SVG is drawn in real pixels at its container's measured width (1 user
 * unit = 1 CSS px), never a fixed viewBox stretched to fit: stretching scaled
 * the axis text with the card, so a wide dashboard showed ~24px tick labels.
 *
 * Series stack bottom→top in array order; a single-series chart is just the
 * degenerate stack. Status colors (good/critical) carry a text legend at the
 * call site, so identity is never color-alone.
 */
import { useLayoutEffect, useRef, useState } from 'react';

export interface ChartSeries {
  label: string;
  color: string;
  values: number[];
}

interface Props {
  labels: string[];
  series: ChartSeries[];
  /** Axis tick formatting (e.g. integer runs vs `$` spend). `step` is the
   *  gap between ticks, so a caller can size its decimals to it. */
  formatAxis: (value: number, step: number) => string;
  /** Counts: never a fractional tick step ("0.5 runs"). */
  integerAxis?: boolean;
  formatValue: (value: number) => string;
  ariaLabel: string;
}

/** Width used until the container is measured (and in jsdom). */
const DEFAULT_W = 560;
const H = 200;
const PAD_L = 40;
const PAD_R = 8;
const PAD_T = 10;
const PAD_B = 22;
const INNER_H = H - PAD_T - PAD_B;
/** Axis labels use the micro-label size, the same as other small chart text. */
const LABEL_STYLE = { font: 'var(--t-micro) var(--font-sans)', fill: 'var(--ink-3)' } as const;

const TICK_COUNT = 3;
/** With only three ticks, 1-2-5 alone wastes up to half the plot (a $30 week
 *  on a $60 axis), so the ladder is finer. Every rung still reads as a round
 *  number at each multiple. */
const NICE_STEPS = [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10];

/**
 * The y-axis as three equal steps of a round size (`NICE_STEPS` × 10ⁿ), with a
 * little headroom over the tallest bar. It used to be thirds of `max × 1.15`,
 * which for a week under a dollar put ticks at $0.38 and $0.77, and a `$`
 * formatter rounding those printed "$0, $0, $1, $1".
 */
export function axisScale(rawMax: number, integer = false): { step: number; max: number } {
  const target = (rawMax > 0 ? rawMax * 1.05 : 1) / TICK_COUNT;
  const magnitude = 10 ** Math.floor(Math.log10(target));
  const fraction = target / magnitude;
  const nice = NICE_STEPS.find((candidate) => candidate >= fraction - 1e-9) ?? 10;
  const raw = nice * magnitude;
  const step = integer ? Math.max(1, Math.ceil(raw)) : raw;
  return { step, max: step * TICK_COUNT };
}

/** How many decimals a tick step needs to print every tick distinctly. */
export function stepDecimals(step: number): number {
  for (let decimals = 0; decimals < 8; decimals += 1) {
    const scaled = step * 10 ** decimals;
    if (Math.abs(scaled - Math.round(scaled)) < 1e-6) return decimals;
  }
  return 8;
}

/** Rounded-top bar path (flat bottom) — the rounded data-end the specs ask for. */
function roundedTopBar(x: number, y: number, w: number, h: number, radius: number): string {
  if (h <= 0) return '';
  const r = Math.min(radius, w / 2, h);
  return (
    `M${x} ${y + h}` +
    `v${-(h - r)}` +
    `q0 ${-r} ${r} ${-r}` +
    `h${w - 2 * r}` +
    `q${r} 0 ${r} ${r}` +
    `v${h - r}z`
  );
}

export function InsightsBarChart({
  labels,
  series,
  formatAxis,
  formatValue,
  ariaLabel,
  integerAxis = false,
}: Props) {
  const wrapRef = useRef<HTMLDivElement>(null);
  const [W, setW] = useState(DEFAULT_W);
  useLayoutEffect(() => {
    const el = wrapRef.current;
    if (!el) return;
    const measure = () => {
      const width = el.clientWidth;
      if (width > 0) setW(width);
    };
    measure();
    if (typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(measure);
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  const INNER_W = W - PAD_L - PAD_R;
  const count = labels.length;
  const totals = labels.map((_, i) => series.reduce((sum, s) => sum + (s.values[i] ?? 0), 0));
  const { step, max } = axisScale(Math.max(0, ...totals), integerAxis);

  const slot = INNER_W / count;
  const barW = Math.min(24, slot * 0.6);
  /** Roughly one date label per 64px, so a narrow card never overlaps them. */
  const labelEvery = Math.max(1, Math.ceil(count / Math.max(2, Math.floor(INNER_W / 64))));

  const ticks = Array.from({ length: TICK_COUNT + 1 }, (_, t) => t);

  return (
    <div ref={wrapRef} className="w-full">
      <svg
        width={W}
        height={H}
        viewBox={`0 0 ${W} ${H}`}
        className="block"
        role="img"
        aria-label={ariaLabel}
      >
        {/* gridlines + y-axis labels */}
        {ticks.map((t) => {
          const value = step * t;
          const gy = PAD_T + INNER_H - (INNER_H * t) / TICK_COUNT;
          return (
            <g key={t}>
              <line
                x1={PAD_L}
                x2={W - PAD_R}
                y1={gy}
                y2={gy}
                stroke="var(--grid)"
                strokeWidth={1}
              />
              <text
                x={PAD_L - 6}
                y={gy + 3.5}
                textAnchor="end"
                style={LABEL_STYLE}
              >
                {formatAxis(value, step)}
              </text>
            </g>
          );
        })}

        {/* bars */}
        {labels.map((label, i) => {
          const cx = PAD_L + slot * i + slot / 2;
          const baseline = PAD_T + INNER_H;
          let cursorY = baseline;
          const tip = `${label}: ${series
            .map((s) => `${formatValue(s.values[i] ?? 0)}${series.length > 1 ? ` ${s.label.toLowerCase()}` : ''}`)
            .join(' · ')}`;
          return (
            <g key={label} className="transition-opacity hover:opacity-80">
              <title>{tip}</title>
              {/* invisible full-height hit target for the tooltip */}
              <rect x={cx - slot / 2} y={PAD_T} width={slot} height={INNER_H} fill="transparent" />
              {series.map((s, si) => {
                const h = ((s.values[i] ?? 0) / max) * INNER_H;
                if (h <= 0) return null;
                cursorY -= h;
                const isTop = si === series.length - 1;
                return isTop ? (
                  <path key={s.label} d={roundedTopBar(cx - barW / 2, cursorY, barW, h, 4)} fill={s.color} />
                ) : (
                  <rect
                    key={s.label}
                    x={cx - barW / 2}
                    y={cursorY}
                    width={barW}
                    height={Math.max(h - 2, 0.5)}
                    fill={s.color}
                  />
                );
              })}
              {i % labelEvery === 0 && (
                <text
                  x={cx}
                  y={H - 6}
                  textAnchor="middle"
                  style={LABEL_STYLE}
                >
                  {label}
                </text>
              )}
            </g>
          );
        })}
      </svg>
    </div>
  );
}
