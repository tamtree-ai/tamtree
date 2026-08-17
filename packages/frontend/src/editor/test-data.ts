/**
 * test-data — the fixture a trigger starts a test run with.
 *
 * ## One question, one place, one stored value
 *
 * "What does this run start with?" used to have three answers: `input_schema`
 * (a *shape*, which describes rather than supplies), the run control's Test
 * input (React state, lost on reload), and a pin on the trigger (saved, and
 * silently outranking the other two). An author could see a payload on one
 * screen that no run ever used, and a run could use a payload no screen showed.
 *
 * The fixture is now stored in exactly one place: **the trigger node's
 * `pinned_data[triggerId]`**. That channel already survives a reload, is one
 * undo entry, is keyed per node (so two triggers hold independent fixtures), is
 * stripped at publish (`publishing.py`) and at git-sync, and is already the
 * winning source for the pill data an author inserts. Adopting it removes a
 * conflict instead of adding a fourth channel.
 *
 * This module is the pure half: text ⇄ items, and finding the fixture in a
 * definition. Nothing here renders, so the parse rules are unit-testable
 * without the panel.
 */

import type { FlowDefinition, NodeManifest, PinnedItem } from './types';

export type TestDataParse =
  | { ok: true; items: PinnedItem[] }
  | { ok: false; problem: string };

/**
 * Text from the card's JSON view to the items the fixture stores.
 *
 * Empty means "run with no data" — a real, stated choice (the card says so out
 * loud), not an error, so the box can be cleared.
 *
 * Hand entry is **one object = one item**. A top-level array is refused for the
 * same reason it always has been: N items or one list-shaped item is ambiguous,
 * and Split Out already covers fanning one out. Fixtures that legitimately
 * carry several items arrive as *data* — from a previous run, or from a caught
 * request — where the item boundaries are already decided and nothing is
 * parsed.
 */
export function parseTestData(text: string): TestDataParse {
  if (!text.trim()) return { ok: true, items: [] };
  let parsed: unknown;
  try {
    parsed = JSON.parse(text);
  } catch {
    return { ok: false, problem: 'This isn’t valid JSON yet.' };
  }
  if (Array.isArray(parsed)) {
    return {
      ok: false,
      problem:
        'Test data is one object here. To start with several items, take them from a previous run.',
    };
  }
  if (parsed === null || typeof parsed !== 'object') {
    return {
      ok: false,
      problem: 'The payload has to be a JSON object, like {"topic": "the water cycle"}.',
    };
  }
  return { ok: true, items: [{ json: parsed as Record<string, unknown> }] };
}

/** The fixture as text for the JSON view. One item is its object — the shape an
 *  author typed and expects back — and several stay an array, which the editor
 *  shows but hand entry will not re-save (see `parseTestData`). */
export function testDataToText(items: PinnedItem[] | undefined): string {
  if (!items || items.length === 0) return '';
  const json = items.length === 1 ? items[0]?.json : items.map((item) => item.json);
  return JSON.stringify(json ?? {}, null, 2);
}

/** How many fields the fixture's first item carries — the card's footer count,
 *  and what the run control's chip is really promising. */
export function testDataFieldCount(items: PinnedItem[] | undefined): number {
  const first = items?.[0]?.json;
  return first ? Object.keys(first).length : 0;
}

export interface TriggerFixture {
  /** The trigger the fixture belongs to. */
  nodeId: string;
  items: PinnedItem[];
}

/**
 * The flow's trigger and the fixture pinned to it, when it has one.
 *
 * The run control reads this rather than holding a payload of its own: a
 * control that keeps its own copy is the third channel this design deleted.
 * The *first* trigger wins for a run started from the header, which is the same
 * node the engine starts at.
 */
export function triggerFixture(
  definition: FlowDefinition | null | undefined,
  manifests: ReadonlyMap<string, NodeManifest>,
): TriggerFixture | undefined {
  const trigger = definition?.nodes.find((node) => manifests.get(node.type)?.kind === 'trigger');
  if (!trigger) return undefined;
  const items = definition?.pinned_data?.[trigger.id] ?? [];
  return { nodeId: trigger.id, items };
}

/**
 * The payload a test run is sent, from the trigger's fixture.
 *
 * The engine takes one object (`RunFlowIn.input`) and wraps it as the trigger's
 * single item, so a multi-item fixture cannot travel this path yet — the first
 * item goes, and `testDataItemsDropped` is what the card uses to say so rather
 * than dropping items silently.
 */
export function testRunInput(
  items: PinnedItem[] | undefined,
): Record<string, unknown> | undefined {
  const first = items?.[0]?.json;
  return first && Object.keys(first).length > 0 ? first : undefined;
}

/** True when the fixture holds more items than a test run can currently carry. */
export function testDataItemsDropped(items: PinnedItem[] | undefined): boolean {
  return (items?.length ?? 0) > 1;
}
