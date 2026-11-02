import { describe, expect, it } from 'vitest';

import { activeLine, joinAnd, liveTriggerNames, pausedTriggersTitle } from './live-triggers';
import type { FlowDefinition, NodeManifest } from './types';

function manifest(name: string, display_name: string, kind: NodeManifest['kind']): NodeManifest {
  return { name, display_name, description: '', category: '', kind } as NodeManifest;
}

const manifests = new Map(
  [
    manifest('tamtree.manual_trigger', 'Manual Trigger', 'trigger'),
    manifest('tamtree.subworkflow_trigger', 'Sub-workflow Trigger', 'trigger'),
    manifest('tamtree.schedule_trigger', 'Schedule', 'trigger'),
    manifest('tamtree.webhook_trigger', 'Webhook', 'trigger'),
    manifest('tamtree.set', 'Set Fields', 'action'),
  ].map((m) => [m.name, m]),
);

function definition(...types: string[]): FlowDefinition {
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes: types.map((type, index) => ({
      id: `step_${index}`,
      type,
      type_version: 1,
      params: {},
      position: [0, 0],
      settings: { retry_on_fail: false, max_retries: 0, on_error: 'stop', timeout_s: null },
      credentials: {},
    })),
    connections: [],
    nodes_in_order: [],
  };
}

describe('liveTriggerNames', () => {
  it('is empty without triggers, or before the live version loads', () => {
    expect(liveTriggerNames(definition('tamtree.set'), manifests)).toEqual([]);
    expect(liveTriggerNames(undefined, manifests)).toEqual([]);
  });

  it('leaves out the manual and sub-workflow triggers — nothing fires them by itself', () => {
    expect(
      liveTriggerNames(definition('tamtree.manual_trigger', 'tamtree.subworkflow_trigger', 'tamtree.set'), manifests),
    ).toEqual([]);
  });

  it('names several triggers once each, in canvas order', () => {
    expect(
      liveTriggerNames(
        definition('tamtree.schedule_trigger', 'tamtree.manual_trigger', 'tamtree.webhook_trigger', 'tamtree.schedule_trigger'),
        manifests,
      ),
    ).toEqual(['Schedule', 'Webhook']);
  });

  it('skips a step whose manifest has not loaded rather than guessing', () => {
    expect(liveTriggerNames(definition('acme.unknown'), manifests)).toEqual([]);
  });
});

describe('trigger copy', () => {
  it('says what the switch does in each state', () => {
    expect(activeLine(0, false, ['Schedule'])).toBe('Publish first');
    expect(activeLine(3, true, ['Schedule', 'Webhook'])).toBe('Triggers run v3 · Schedule, Webhook');
    expect(activeLine(3, false, ['Schedule', 'Webhook'])).toBe('Triggers are paused: Schedule, Webhook won’t fire');
    expect(activeLine(3, false, [])).toBe(
      'Runs by hand. Add a trigger like Schedule or Webhook to run it automatically',
    );
    expect(activeLine(3, true, [])).toBe('Nothing here fires by itself, so this has no effect');
    expect(activeLine(3, true, null)).toBe('Triggers run v3');
    expect(activeLine(3, false, null)).toBe('Triggers are paused');
  });

  it('joins names as a sentence for the amber hover', () => {
    expect(joinAnd(['Schedule'])).toBe('Schedule');
    expect(joinAnd(['Schedule', 'Webhook', 'Email'])).toBe('Schedule, Webhook and Email');
    expect(pausedTriggersTitle(['Schedule', 'Webhook'])).toBe(
      'Triggers are paused. Schedule and Webhook won’t fire until you activate.',
    );
  });
});
