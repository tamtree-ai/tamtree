/**
 * P10.3 (D-K13): where each entity sits on the canvas.
 *
 * A tiny force simulation rather than a layout dependency. The graph is capped
 * at a few hundred nodes server-side, which is small enough that repulsion over
 * every pair is a few million float operations — run once in a `useMemo`, not
 * per frame — and a layout library would be a second graph-shaped abstraction to
 * learn for a screen that draws circles and lines.
 *
 * **Deterministic, and that is a requirement rather than a convenience.** The
 * seed positions come from the node's index, never from `Math.random`, so the
 * same graph draws the same way every time it is opened. A layout that
 * reshuffles on refresh reads as the data having changed, and the whole point of
 * this screen is to let someone recognise a shape and come back to it.
 */

export interface LayoutNode {
  id: string;
  /** Drives the node's radius: how many chunks mention this entity. */
  weight: number;
}

export interface LayoutEdge {
  source: string;
  target: string;
}

export interface Placed {
  id: string;
  x: number;
  y: number;
  radius: number;
}

/** Canvas extent the simulation targets. Nodes are placed inside it and the
 *  view fits to whatever comes out, so this is a working scale rather than a
 *  pixel size — zoom is the viewer's. */
const EXTENT = 900;

/** Node radius bounds. The floor is a hit target you can actually click; the
 *  ceiling stops one hub entity from covering its own neighbourhood. */
const MIN_RADIUS = 9;
const MAX_RADIUS = 26;

/** How hard nodes push apart, how hard edges pull together, and how fast the
 *  simulation settles. Tuned for legibility rather than physical realism —
 *  what matters is that connected things end up near each other and nothing
 *  overlaps enough to hide a label. */
const REPULSION = 9000;
const ATTRACTION = 0.012;
const CENTERING = 0.006;

/** Iterations, capped by size. A big graph needs fewer passes to look settled
 *  than the O(n²) cost of giving it more would justify — and beyond a couple of
 *  hundred nodes the shape, not the exact spacing, is what anyone reads. */
function iterationsFor(count: number): number {
  if (count <= 40) return 220;
  if (count <= 150) return 140;
  return 90;
}

/**
 * Node radius from its weight, on a square-root scale.
 *
 * Square root because a circle's *area* is what the eye compares, so scaling
 * the radius linearly with the count would make a 4× entity look 16× bigger —
 * the classic size-encoding lie. Exported because the legend and the side panel
 * draw the same swatch and must agree with the canvas.
 */
export function radiusFor(weight: number, maxWeight: number): number {
  if (maxWeight <= 0) return MIN_RADIUS;
  const scale = Math.sqrt(Math.max(weight, 0) / maxWeight);
  return MIN_RADIUS + (MAX_RADIUS - MIN_RADIUS) * scale;
}

/**
 * Place `nodes` on a plane, pulling related ones together.
 *
 * Returns one `Placed` per input node, in input order. An empty input is an
 * empty output — the caller renders its own empty state rather than being
 * handed a canvas with nothing on it.
 */
export function layoutGraph(nodes: LayoutNode[], edges: LayoutEdge[]): Placed[] {
  if (nodes.length === 0) return [];
  const maxWeight = Math.max(...nodes.map((node) => node.weight), 0);
  const index = new Map(nodes.map((node, i) => [node.id, i]));

  // Seeded on a circle by index: spread out enough that repulsion has a
  // direction to work with, and identical on every run.
  const golden = Math.PI * (3 - Math.sqrt(5));
  const xs = new Float64Array(nodes.length);
  const ys = new Float64Array(nodes.length);
  nodes.forEach((_node, i) => {
    const radius = (EXTENT / 2) * Math.sqrt((i + 0.5) / nodes.length);
    xs[i] = Math.cos(i * golden) * radius;
    ys[i] = Math.sin(i * golden) * radius;
  });

  // Edges are resolved to indices once. An edge naming a node that is not on
  // the canvas is skipped rather than treated as an error: the server caps the
  // entity set, and an edge to something outside it is a fact about the cap.
  const links: Array<[number, number]> = [];
  for (const edge of edges) {
    const source = index.get(edge.source);
    const target = index.get(edge.target);
    if (source !== undefined && target !== undefined && source !== target) {
      links.push([source, target]);
    }
  }

  const iterations = iterationsFor(nodes.length);
  const dx = new Float64Array(nodes.length);
  const dy = new Float64Array(nodes.length);

  for (let step = 0; step < iterations; step += 1) {
    dx.fill(0);
    dy.fill(0);
    // Cooling: big moves early to untangle, small ones late to settle.
    const cool = 1 - step / iterations;

    for (let a = 0; a < nodes.length; a += 1) {
      for (let b = a + 1; b < nodes.length; b += 1) {
        let vx = xs[a] - xs[b];
        let vy = ys[a] - ys[b];
        let distanceSq = vx * vx + vy * vy;
        if (distanceSq < 0.01) {
          // Two nodes exactly on top of each other have no direction to
          // separate along. Nudge them apart by index so the tie is broken the
          // same way every run rather than by whichever floating-point noise
          // happens to be there.
          vx = (a % 2 === 0 ? 1 : -1) * 0.1;
          vy = 0.1;
          distanceSq = 0.02;
        }
        const force = REPULSION / distanceSq;
        const distance = Math.sqrt(distanceSq);
        const fx = (vx / distance) * force;
        const fy = (vy / distance) * force;
        dx[a] += fx;
        dy[a] += fy;
        dx[b] -= fx;
        dy[b] -= fy;
      }
    }

    for (const [a, b] of links) {
      const vx = xs[b] - xs[a];
      const vy = ys[b] - ys[a];
      dx[a] += vx * ATTRACTION;
      dy[a] += vy * ATTRACTION;
      dx[b] -= vx * ATTRACTION;
      dy[b] -= vy * ATTRACTION;
    }

    for (let i = 0; i < nodes.length; i += 1) {
      // A gentle pull to the middle keeps disconnected nodes — of which a real
      // graph has many — from drifting off into their own quadrant, where they
      // are technically placed and practically invisible.
      dx[i] -= xs[i] * CENTERING;
      dy[i] -= ys[i] * CENTERING;
      // Clamped so one very close pair cannot fling itself across the canvas.
      xs[i] += Math.max(-40, Math.min(40, dx[i])) * cool;
      ys[i] += Math.max(-40, Math.min(40, dy[i])) * cool;
    }
  }

  return nodes.map((node, i) => ({
    id: node.id,
    x: Math.round(xs[i] * 100) / 100,
    y: Math.round(ys[i] * 100) / 100,
    radius: radiusFor(node.weight, maxWeight),
  }));
}
