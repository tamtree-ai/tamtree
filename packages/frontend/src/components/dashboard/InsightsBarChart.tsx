/**
 * A dependency-free inline-SVG bar chart for the insights dashboard (P9.5).
 * One value axis (never two — see the dataviz method), thin bars with a 4px
 * rounded top on the last stacked segment, a 2px surface gap between segments,
 * recessive gridlines, and a native `<title>` tooltip per day. Colors are
 * passed in by the caller from the theme tokens so light/dark both work.
 *
 * Series stack bottom→top in array order; a single-series chart is just the
 * degenerate stack. Status colors (good/critical) carry a text legend at the
 * call site, so identity is never color-alone.
 */

export interface ChartSeries {
  label: string;
  color: string;
  values: number[];
}

interface Props {
  labels: string[];
  series: ChartSeries[];
  /** Axis tick + tooltip formatting (e.g. integer runs vs `$` spend). */
  formatAxis: (value: number) => string;
  formatValue: (value: number) => string;
  ariaLabel: string;
}

const W = 560;
const H = 200;
const PAD_L = 34;
const PAD_R = 8;
const PAD_T = 10;
const PAD_B = 22;
const INNER_W = W - PAD_L - PAD_R;
const INNER_H = H - PAD_T - PAD_B;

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

export function InsightsBarChart({ labels, series, formatAxis, formatValue, ariaLabel }: Props) {
  const count = labels.length;
  const totals = labels.map((_, i) => series.reduce((sum, s) => sum + (s.values[i] ?? 0), 0));
  const rawMax = Math.max(1, ...totals);
  const max = rawMax * 1.15;

  const slot = INNER_W / count;
  const barW = Math.min(24, slot * 0.6);
  const labelEvery = Math.max(1, Math.ceil(count / 8));

  const ticks = [0, 1, 2, 3];

  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      className="h-auto w-full"
      role="img"
      aria-label={ariaLabel}
      preserveAspectRatio="none"
    >
      {/* gridlines + y-axis labels */}
      {ticks.map((t) => {
        const value = (max * t) / 3;
        const gy = PAD_T + INNER_H - (INNER_H * t) / 3;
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
              style={{ font: '10.5px var(--font-sans)', fill: 'var(--ink-3)' }}
            >
              {formatAxis(value)}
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
                style={{ font: '10.5px var(--font-sans)', fill: 'var(--ink-3)' }}
              >
                {label}
              </text>
            )}
          </g>
        );
      })}
    </svg>
  );
}
