import { describe, expect, it } from 'vitest';

import { type LayoutEdge, type LayoutNode, layoutGraph, radiusFor } from './graph-layout';

const node = (id: string, weight = 1): LayoutNode => ({ id, weight });

function distance(a: { x: number; y: number }, b: { x: number; y: number }): number {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

describe('layoutGraph', () => {
  it('places every node, in input order', () => {
    const placed = layoutGraph([node('a'), node('b'), node('c')], []);
    expect(placed.map((p) => p.id)).toEqual(['a', 'b', 'c']);
    expect(placed.every((p) => Number.isFinite(p.x) && Number.isFinite(p.y))).toBe(true);
  });

  it('is deterministic, which is the whole reason it is not seeded randomly', () => {
    // A layout that reshuffles on refresh reads as the data having changed, and
    // recognising a shape and coming back to it is what this screen is for.
    const nodes = [node('a', 3), node('b', 1), node('c', 2), node('d', 1)];
    const edges: LayoutEdge[] = [{ source: 'a', target: 'b' }];
    expect(layoutGraph(nodes, edges)).toEqual(layoutGraph(nodes, edges));
  });

  it('pulls related nodes closer than unrelated ones', () => {
    // The one property a force layout exists to provide. Asserted as a
    // comparison rather than an absolute distance, because the exact spacing is
    // a tuning detail and the ordering is the meaning.
    const nodes = [node('a'), node('b'), node('c'), node('d')];
    const placed = layoutGraph(nodes, [{ source: 'a', target: 'b' }]);
    const at = (id: string) => placed.find((p) => p.id === id)!;
    expect(distance(at('a'), at('b'))).toBeLessThan(distance(at('c'), at('d')));
  });

  it('separates nodes rather than stacking them', () => {
    const placed = layoutGraph([node('a'), node('b'), node('c')], []);
    for (let i = 0; i < placed.length; i += 1) {
      for (let j = i + 1; j < placed.length; j += 1) {
        expect(distance(placed[i], placed[j])).toBeGreaterThan(
          placed[i].radius + placed[j].radius,
        );
      }
    }
  });

  it('ignores an edge naming a node that is not on the canvas', () => {
    // The server caps the entity set, so an edge to something outside it is a
    // fact about the cap rather than an error — and it must not crash a layout.
    const placed = layoutGraph([node('a'), node('b')], [{ source: 'a', target: 'gone' }]);
    expect(placed).toHaveLength(2);
  });

  it('is an empty layout for an empty graph', () => {
    expect(layoutGraph([], [])).toEqual([]);
  });
});

describe('radiusFor', () => {
  it('scales on the square root, because the eye compares area', () => {
    // Scaling the radius linearly with the count would make a 4x entity look
    // 16x bigger — the classic size-encoding lie.
    // The scale is a floor plus a span, so the square root governs the *span*
    // above that floor: a quarter of the maximum count is half the span, not
    // half the radius.
    const floor = radiusFor(0, 16);
    const quarter = radiusFor(4, 16);
    const full = radiusFor(16, 16);
    expect(quarter - floor).toBeCloseTo((full - floor) / 2, 5);
    // Linear scaling would have put a quarter of the count at a quarter of the
    // span — which is the encoding lie this exists to avoid.
    expect(quarter - floor).toBeGreaterThan((full - floor) / 4);
  });

  it('gives a clickable floor to the smallest node and a ceiling to the largest', () => {
    expect(radiusFor(0, 100)).toBeGreaterThanOrEqual(9);
    expect(radiusFor(100, 100)).toBeLessThanOrEqual(26);
    // A graph where nothing has been counted yet still draws.
    expect(radiusFor(0, 0)).toBeGreaterThan(0);
  });
});
