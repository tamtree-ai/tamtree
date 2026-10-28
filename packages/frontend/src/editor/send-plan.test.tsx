import { describe, expect, it } from 'vitest';

import { cannotDryRun, previewOf, sendingSteps } from './send-plan';
import type { NodeManifest, PortSpec } from './types';

const port = (name: string, type: PortSpec['type'] = 'main'): PortSpec => ({
  name,
  type,
  required: false,
});

const manifest = (name: string, overrides: Partial<NodeManifest> = {}): NodeManifest => ({
  name,
  display_name: name,
  description: '',
  category: 'test',
  kind: 'action',
  inputs: [port('main')],
  outputs: [port('main')],
  params: [],
  ...overrides,
});

const MANIFESTS = new Map<string, NodeManifest>([
  ['t.trigger', manifest('t.trigger', { kind: 'trigger', inputs: [] })],
  ['t.action', manifest('t.action')],
  ['t.send', manifest('t.send', { side_effecting: true, supports_dry_run: true })],
  [
    't.http',
    manifest('t.http', {
      side_effecting: true,
      supports_dry_run: true,
      safe_when: { method: ['GET', 'HEAD'] },
      params: [{ name: 'method', label: 'Method', type: 'options', default: 'GET' } as never],
    }),
  ],
]);

// trigger → topic → voice → s3 → upload; `get` is an HTTP GET (safe).
const NODES = [
  { id: 'trigger', type: 't.trigger' },
  { id: 'topic', type: 't.action' },
  { id: 'voice', type: 't.http', params: { method: 'POST' } },
  { id: 's3', type: 't.send' },
  { id: 'upload', type: 't.send' },
  { id: 'get', type: 't.http', params: { method: 'GET' } },
];

describe('sendingSteps', () => {
  it('lists side-effecting steps in order and leaves out a safe GET', () => {
    expect(sendingSteps(NODES, MANIFESTS)).toEqual(['voice', 's3', 'upload']);
  });

  it('names the sending steps that cannot dry-run', () => {
    const manifests = new Map(MANIFESTS);
    manifests.set('t.send', { ...manifests.get('t.send')!, supports_dry_run: false });
    expect(cannotDryRun(NODES, manifests)).toEqual(['s3', 'upload']);
  });
});

const plan = (overrides: Array<Partial<import('../lib/flows').PlanStep>>) =>
  overrides.map((step, index) => ({
    node_id: `s${index}`,
    node_type: 't',
    name: 'step',
    how: 'run' as const,
    from_run_id: null,
    side_effecting: false,
    mode: null,
    ...step,
  }));

describe('previewOf', () => {
  it('scopes to what runs or stands in, and forecasts each send', () => {
    const preview = previewOf(
      plan([
        { node_id: 'topic', how: 'pinned' },
        { node_id: 'voice', side_effecting: true, mode: 'dry_run' },
        { node_id: 's3', side_effecting: true, mode: 'live', fed_by_dry_run: ['voice'] },
        { node_id: 'yt', side_effecting: true, mode: 'blocked' },
        { node_id: 'rejected', how: 'skipped' },
      ]),
    );
    expect([...preview.scope]).toEqual(['topic', 'voice', 's3', 'yt']);
    expect(Object.fromEntries(preview.forecast)).toEqual({ voice: 'dry', s3: 'send', yt: 'blocked' });
    expect(preview.placeholderFrom.get('s3')).toEqual(['voice']);
  });
});
