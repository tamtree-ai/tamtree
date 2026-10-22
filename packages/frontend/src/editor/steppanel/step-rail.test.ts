import { describe, expect, it } from 'vitest';

import { describeLine, diffValues, shapeDiff } from './attempt-diff';
import { railDirection, railFor } from './step-rail';

describe('step rail (4.3)', () => {
  it('names the port, not the canvas handle (out-main → main)', () => {
    const edges = [
      { source: 'seed', target: 'label', sourceHandle: 'out-main' },
      { source: 'route', target: 'seed', sourceHandle: 'out-true' },
    ];
    expect(railFor('seed', edges)).toEqual({
      previous: [{ id: 'route', port: 'true' }],
      next: [{ id: 'label', port: 'main' }],
    });
  });

  it('lists neighbours over data edges, by port, ignoring ai attachments', () => {
    const edges = [
      { source: 'route', target: 'send', sourceHandle: 'true' },
      { source: 'send', target: 'log', sourceHandle: null },
      { source: 'send', target: 'audit', sourceHandle: 'main' },
      { source: 'model', target: 'send', sourceHandle: 'ai_languageModel' },
    ];
    expect(railFor('send', edges)).toEqual({
      previous: [{ id: 'route', port: 'true' }],
      next: [
        { id: 'log', port: 'main' },
        { id: 'audit', port: 'main' },
      ],
    });
  });

  it('moves with ⌥[ and ⌥]', () => {
    const chord = { altKey: true, metaKey: false, ctrlKey: false };
    expect(railDirection({ ...chord, key: '[', code: 'BracketLeft' })).toBe('previous');
    expect(railDirection({ ...chord, key: '“', code: 'BracketRight' })).toBe('next');
    expect(railDirection({ ...chord, altKey: false, key: ']' })).toBeNull();
  });
});

describe('attempt diff (4.4)', () => {
  it('reports config and output changes leaf by leaf', () => {
    const lines = diffValues(
      { to: '{{ $json.email }}', subject: 'Hi', retries: 1 },
      { to: '{{ $json.customer.email }}', subject: 'Hi', cc: 'x' },
    );
    expect(lines.map(describeLine)).toEqual([
      '~ to: "{{ $json.email }}" → "{{ $json.customer.email }}"',
      '− retries (was 1)',
      '+ cc = "x"',
    ]);
  });

  it('reports fields the output gained or lost', () => {
    expect(
      shapeDiff(
        { main: [{ json: { status: 'dry_run' } }] },
        { main: [{ json: { status: 'dry_run', message_id: null } }] },
      ),
    ).toEqual([{ path: 'main.message_id', kind: 'added' }]);
  });
});
