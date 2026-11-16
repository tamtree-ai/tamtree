/**
 * The Tamtree mark: a trunk, two 45° tiers and a ground bar, one round-capped
 * stroke (brand decision D4, 2026-10-14). The same drawing is on the website
 * (`tamtree-web-v3` `Mark.astro`); the exported asset set and its build script
 * live with the brand-identity subproject in the planning repo.
 *
 * The geometry is on a 100-unit grid and the tree fills 70% of the tile's
 * height. Below 24px it stops reading as two tiers — the favicon has its own
 * one-tier drawing (`public/favicon.svg`); don't render this smaller than that.
 */

const PATHS = ['M50 25V75', 'M39 30 50 41 61 30', 'M35 42 50 57 65 42', 'M34 75H66'];

/* The tree's visual box (caps included) is 39×57 from (30.5, 21.5); scale it
   to 70 units tall and centre it on the 100-unit tile. */
const TREE = 'translate(26.053 15) scale(1.22807) translate(-30.5 -21.5)';

type Variant =
  /** Solid `--brand` tile (via `currentColor`), paper tree. The default. */
  | 'tile'
  /** Translucent-white tile, white tree: for a brand-coloured surface. */
  | 'glass';

export function TamtreeMark({
  size = 30,
  variant = 'tile',
  className,
}: {
  size?: number;
  variant?: Variant;
  className?: string;
}) {
  const glass = variant === 'glass';
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 100 100"
      className={className ?? (glass ? undefined : 'text-brand')}
      aria-hidden
    >
      {/* Flat `currentColor`, not a gradient: the mark is identity, not
          decoration, and the class on the element is the one place that sets
          the hue. */}
      <rect width="100" height="100" rx="24" fill={glass ? 'rgba(255,255,255,.14)' : 'currentColor'} />
      <g
        transform={TREE}
        fill="none"
        stroke={glass ? 'white' : 'var(--mark-paper)'}
        strokeWidth="7"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        {PATHS.map((d) => (
          <path key={d} d={d} />
        ))}
      </g>
    </svg>
  );
}
