/**
 * Sparkline — a minimal inline trend glyph (task 6.4, L8). Not a mode of
 * `InsightsBarChart` (that's a 560×200 axed, gridlined, stackable chart) —
 * this is a different, much smaller component: no axes, no gridlines, just
 * bars in a fixed-height slot.
 */

const HEIGHT = 14;
const BAR_W = 6;
const GAP = 2;

/** Rounded-top bar path (flat bottom) — same shape as InsightsBarChart's. */
function roundedTopBar(x: number, w: number, h: number): string {
  if (h <= 0) return '';
  const r = Math.min(2, w / 2, h);
  return (
    `M${x} ${HEIGHT}` +
    `v${-(h - r)}` +
    `q0 ${-r} ${r} ${-r}` +
    `h${w - 2 * r}` +
    `q${r} 0 ${r} ${r}` +
    `v${h - r}z`
  );
}

export interface SparklineProps {
  values: number[];
  ariaLabel: string;
  formatValue?: (value: number) => string;
}

export function Sparkline({ values, ariaLabel, formatValue = String }: SparklineProps) {
  if (values.length === 0 || values.every((v) => v === 0)) return null;

  const max = Math.max(...values);
  const width = values.length * BAR_W + (values.length - 1) * GAP;
  const lastIndex = values.length - 1;

  return (
    <svg
      viewBox={`0 0 ${width} ${HEIGHT}`}
      className="h-[14px] w-full"
      role="img"
      aria-label={ariaLabel}
      preserveAspectRatio="none"
    >
      {values.map((v, i) => {
        const x = i * (BAR_W + GAP);
        const h = (v / max) * HEIGHT;
        return (
          <path
            key={i}
            d={roundedTopBar(x, BAR_W, h)}
            fill="var(--brand)"
            opacity={i === lastIndex ? 1 : 0.45}
          >
            <title>{formatValue(v)}</title>
          </path>
        );
      })}
    </svg>
  );
}
