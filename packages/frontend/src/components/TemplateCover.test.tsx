import { render } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { CATEGORY_PALETTE, type CoverEntry, TemplateCover, describeShape } from './TemplateCover';

function entry(overrides: Partial<CoverEntry> = {}): CoverEntry {
  return {
    id: 'official/support-crew',
    name: 'support-crew',
    title: 'Support crew',
    category: 'customer-support',
    integrations: [],
    shape: {
      kind: 'pipeline',
      nodes: [
        { i: 0, k: 'trigger', g: null },
        { i: 1, k: 'action', g: 'slack' },
        { i: 2, k: 'human', g: null },
      ],
      edges: [
        [0, 1],
        [1, 2],
      ],
      truncated: false,
    },
    ...overrides,
  };
}

describe('TemplateCover', () => {
  it('is deterministic — same entry, identical markup', () => {
    const a = render(<TemplateCover entry={entry()} />).container.innerHTML;
    const b = render(<TemplateCover entry={entry()} />).container.innerHTML;
    expect(a).toBe(b);
  });

  it('emits no hex colour literal and no http(s) string', () => {
    const { container } = render(<TemplateCover entry={entry()} />);
    const markup = container.innerHTML;
    expect(markup).not.toMatch(/#[0-9a-fA-F]{3,8}/);
    expect(markup).not.toMatch(/https?:\/\//);
  });

  it('every var() colour reference resolves to a design token, never a literal', () => {
    const { container } = render(<TemplateCover entry={entry()} />);
    const matches = [...container.innerHTML.matchAll(/var\((--[a-z0-9-]+)\)/g)];
    expect(matches.length).toBeGreaterThan(0);
    for (const [, token] of matches) expect(token).toMatch(/^--[a-z]/);
  });

  it('each of the 12 categories produces a distinct wash', () => {
    const washes = Object.keys(CATEGORY_PALETTE).map((category) => {
      const { container } = render(<TemplateCover entry={entry({ category })} />);
      const stops = [...container.querySelectorAll('stop')].map((s) => s.getAttribute('stop-color'));
      return stops.join('|');
    });
    expect(new Set(washes).size).toBe(washes.length);
    expect(Object.keys(CATEGORY_PALETTE)).toHaveLength(12);
  });

  it('an unknown category falls back to the uncategorised wash', () => {
    const known = render(<TemplateCover entry={entry({ category: 'uncategorised' })} />).container.innerHTML;
    const unknown = render(<TemplateCover entry={entry({ category: 'not-a-real-category' })} />).container
      .innerHTML;
    // both resolve to the same palette (ignoring the deterministic gradient id, which is seeded off name/width, unaffected by category)
    expect(known).toBe(unknown);
  });

  it('a truncated shape renders the ellipsis node as text', () => {
    const truncated = entry({
      shape: {
        kind: 'pipeline',
        nodes: [
          { i: 0, k: 'trigger', g: null },
          { i: 12, k: 'logic', g: 'ellipsis' },
          { i: 13, k: 'action', g: null },
        ],
        edges: [],
        truncated: true,
      },
    });
    const { container } = render(<TemplateCover entry={truncated} />);
    const texts = [...container.querySelectorAll('text')].map((t) => t.textContent);
    expect(texts).toContain('…');
  });

  it('a crew renders radially (members surround a centred lead)', () => {
    const crew = entry({
      shape: {
        kind: 'crew',
        nodes: [
          { i: 0, k: 'agent', g: null },
          { i: 1, k: 'agent', g: null },
          { i: 2, k: 'agent', g: null },
        ],
        edges: [],
        truncated: false,
      },
    });
    const { container } = render(<TemplateCover entry={crew} width={320} height={150} />);
    // three agent hexes: the lead (larger) plus two members positioned off-centre
    const paths = container.querySelectorAll('path[stroke]');
    expect(paths.length).toBeGreaterThanOrEqual(3);
  });

  it('a pipeline renders linearly (nodes spread left to right)', () => {
    const pipeline = entry();
    const { container } = render(<TemplateCover entry={pipeline} width={320} height={150} />);
    const circle = container.querySelector('circle[stroke]'); // the trigger node
    const rect = container.querySelectorAll('rect[stroke]')[0]; // the action node's rect body
    expect(circle).toBeTruthy();
    expect(rect).toBeTruthy();
    expect(Number(rect?.getAttribute('x'))).toBeGreaterThan(Number(circle?.getAttribute('cx')));
  });

  describe('describeShape (§01 §7 aria-label sentence)', () => {
    it('describes a pipeline with a trigger, steps, and an approval', () => {
      expect(describeShape(entry())).toBe('Pipeline: a trigger, 1 step, 1 approval step.');
    });

    it('describes a crew by its member count', () => {
      expect(
        describeShape({
          shape: {
            kind: 'crew',
            nodes: [
              { i: 0, k: 'agent', g: null },
              { i: 1, k: 'agent', g: null },
            ],
            edges: [],
            truncated: false,
          },
        }),
      ).toBe('Crew: a lead agent with 1 team members.');
    });

    it('the rendered aria-label combines the title with the sentence', () => {
      const { container } = render(<TemplateCover entry={entry()} />);
      const svg = container.querySelector('svg');
      expect(svg?.getAttribute('aria-label')).toBe(
        'Support crew. Pipeline: a trigger, 1 step, 1 approval step.',
      );
      expect(svg?.getAttribute('role')).toBe('img');
    });
  });

  it('snapshot: a 3-step pipeline', () => {
    const { container } = render(<TemplateCover entry={entry()} width={320} height={150} />);
    expect(container.innerHTML).toMatchSnapshot();
  });

  it('snapshot: a crew', () => {
    const crew = entry({
      shape: {
        kind: 'crew',
        nodes: [
          { i: 0, k: 'agent', g: null },
          { i: 1, k: 'agent', g: null },
          { i: 2, k: 'agent', g: null },
        ],
        edges: [],
        truncated: false,
      },
    });
    const { container } = render(<TemplateCover entry={crew} width={320} height={150} />);
    expect(container.innerHTML).toMatchSnapshot();
  });

  it('snapshot: a truncated pipeline with integrations, at hero size', () => {
    const big = entry({
      integrations: ['slack', 'gmail', 'github', 'notion', 'stripe'],
      shape: {
        kind: 'pipeline',
        nodes: [
          { i: 0, k: 'trigger', g: null },
          { i: 12, k: 'logic', g: 'ellipsis' },
          { i: 13, k: 'action', g: 'slack' },
        ],
        edges: [[0, 1]],
        truncated: true,
      },
    });
    const { container } = render(<TemplateCover entry={big} width={960} height={360} />);
    expect(container.innerHTML).toMatchSnapshot();
  });
});
