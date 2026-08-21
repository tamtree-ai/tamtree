import { redo, undo, history, historyKeymap } from '@codemirror/commands';
import { python } from '@codemirror/lang-python';
import { EditorState } from '@codemirror/state';
import { EditorView, keymap } from '@codemirror/view';
import { describe, expect, it } from 'vitest';

import { itemAccessor, inputAccessor, variableAccessor, subscriptPath } from './code-accessors';
import {
  chipContextFromCatalog,
  chipsExtension,
  computeUses,
  findReferenceMatches,
  resolveChips,
  scanAccessors,
  type ChipStepRef,
} from './reference-chips';

const AWKWARD = ['order id', 'class', '2fa', 'say "hi"'];

describe('scanAccessors', () => {
  it('finds every form code-accessors.ts spells, for every awkward name it has to survive', () => {
    for (const name of AWKWARD) {
      const item = itemAccessor(subscriptPath(name));
      const [itemMatch] = scanAccessors(item);
      expect(itemMatch).toMatchObject({ from: 0, to: item.length, kind: 'item', index: 0, segments: [name] });

      const input = inputAccessor(name);
      const [inputMatch] = scanAccessors(input);
      expect(inputMatch).toMatchObject({ from: 0, to: input.length, kind: 'input', segments: [name] });

      const variable = variableAccessor(name);
      const [varMatch] = scanAccessors(variable);
      expect(varMatch).toMatchObject({ from: 0, to: variable.length, kind: 'variable', segments: [name] });
    }
  });

  it('finds the loop form (bare `item`, no index)', () => {
    const text = 'for item in items:\n    x = item["json"]["email"]';
    const matches = scanAccessors(text);
    expect(matches).toHaveLength(1);
    expect(matches[0]).toMatchObject({ kind: 'item', index: undefined, segments: ['email'] });
  });

  it('finds nested chains as one match', () => {
    const text = itemAccessor(subscriptPath('customer.address.zip'));
    const [match] = scanAccessors(text);
    expect(match.segments).toEqual(['customer', 'address', 'zip']);
    expect(match.to).toBe(text.length);
  });

  it('does not match a property read of the same name', () => {
    // `self.items[0]["json"]["x"]` — `items` here is somebody's attribute,
    // not the sandbox global. The `.` before it is the tell.
    const text = 'self.items[0]["json"]["x"]';
    expect(scanAccessors(text)).toEqual([]);
  });

  it('does not match `items` with no bracket at all', () => {
    expect(scanAccessors('print(items)')).toEqual([]);
  });

  it('finds several matches in one document, each at its own offset', () => {
    const text = `a = ${itemAccessor('["x"]')}\nb = ${inputAccessor('y')}`;
    const matches = scanAccessors(text);
    expect(matches).toHaveLength(2);
    expect(matches[0].kind).toBe('item');
    expect(matches[1].kind).toBe('input');
    expect(text.slice(matches[1].from, matches[1].to)).toBe(inputAccessor('y'));
  });
});

describe('findReferenceMatches — rule 3, string/comment exclusion', () => {
  const stateFor = (doc: string) => EditorState.create({ doc, extensions: [python()] });

  it('matches an accessor written as real code', () => {
    const doc = `x = ${itemAccessor('["email"]')}`;
    expect(findReferenceMatches(stateFor(doc))).toHaveLength(1);
  });

  it('does not chip an accessor sitting inside a string literal', () => {
    // The spec's own example: text *about* code, not code.
    const doc = `msg = "call ${itemAccessor('["email"]')} to read it"`;
    expect(findReferenceMatches(stateFor(doc))).toEqual([]);
  });

  it('does not chip an accessor sitting inside a comment', () => {
    const doc = `# see ${itemAccessor('["email"]')} above\nx = 1`;
    expect(findReferenceMatches(stateFor(doc))).toEqual([]);
  });

  it('does not chip an accessor inside a docstring', () => {
    const doc = `"""\nreads ${itemAccessor('["email"]')}\n"""\nx = 1`;
    expect(findReferenceMatches(stateFor(doc))).toEqual([]);
  });
});

const STEP_A: ChipStepRef = { id: 'set_1', name: 'set_1' };
const STEP_B: ChipStepRef = { id: 'fetch_user', name: 'fetch_user' };

describe('resolveChips / computeUses', () => {
  it('attributes an item read to the direct step and a variable to no step', () => {
    const matches = scanAccessors(`${itemAccessor('["email"]')}\n${variableAccessor('retries')}`);
    const chips = resolveChips(matches, { directStep: STEP_A });
    expect(chips[0]).toMatchObject({ kind: 'item', step: STEP_A, label: 'email' });
    expect(chips[1]).toMatchObject({ kind: 'variable', label: 'retries' });
    expect(chips[1].step).toBeUndefined();
  });

  it('attributes an input read through inputSteps, and leaves an unknown row unattributed', () => {
    const matches = scanAccessors(`${inputAccessor('customer name')}\n${inputAccessor('typed by hand')}`);
    const chips = resolveChips(matches, { inputSteps: { 'customer name': STEP_B } });
    expect(chips[0].step).toEqual(STEP_B);
    expect(chips[1].step).toBeUndefined();
  });

  it('names distinct steps once each, in first-appearance order', () => {
    const matches = scanAccessors(
      [inputAccessor('a'), itemAccessor('["x"]'), inputAccessor('b'), inputAccessor('c')].join('\n'),
    );
    const chips = resolveChips(matches, {
      directStep: STEP_A,
      inputSteps: { a: STEP_B, b: STEP_B, c: STEP_A },
    });
    // First appearance is STEP_B (via `a`), then STEP_A (via the item read) —
    // `c` repeats STEP_A and contributes nothing new.
    expect(computeUses(chips)).toEqual([STEP_B, STEP_A]);
  });

  it('reports nothing used when every match is a variable', () => {
    const matches = scanAccessors(variableAccessor('retries'));
    expect(computeUses(resolveChips(matches, {}))).toEqual([]);
  });
});

describe('chipContextFromCatalog', () => {
  const catalog = {
    steps: [
      { id: 'set_1', name: 'set_1', direct: true, kindLabel: '', manifest: { category: '', kind: 'action' as const }, live: true, fields: [] },
      { id: 'fetch_user', name: 'fetch_user', direct: false, kindLabel: '', manifest: { category: '', kind: 'action' as const }, live: false, fields: [] },
    ],
  };

  it('picks the catalogue step marked direct', () => {
    const context = chipContextFromCatalog(catalog, []);
    expect(context.directStep?.id).toBe('set_1');
  });

  it('resolves an input row whose value is still the $node() expression an indirect pick wrote', () => {
    const context = chipContextFromCatalog(catalog, [
      { name: 'email', sample: '{{ $node("fetch_user").json["email"] }}' },
    ]);
    expect(context.inputSteps?.email?.id).toBe('fetch_user');
  });

  it('leaves a hand-typed row unresolved rather than guessing', () => {
    const context = chipContextFromCatalog(catalog, [{ name: 'email', sample: 'literal text' }]);
    expect(context.inputSteps?.email).toBeUndefined();
  });

  it('degrades to an empty context when there is no catalogue at all', () => {
    expect(chipContextFromCatalog(undefined, undefined)).toEqual({ directStep: undefined, inputSteps: {} });
  });
});

/** The properties the design spec calls load-bearing: the doc round-trips
 *  byte-identically, `Ln, Col` are unaffected, and `×` undoes with `⌘Z` —
 *  exercised against a real mounted `EditorView`, because these are claims
 *  about what CodeMirror's own model does under a decoration, not something
 *  `scanAccessors` alone can prove. */
describe('the mounted plugin — rules 1, 2 and 4', () => {
  function mount(doc: string, context: Parameters<typeof chipsExtension>[1] = { directStep: STEP_A }) {
    const host = document.createElement('div');
    document.body.append(host);
    const view = new EditorView({
      state: EditorState.create({
        doc,
        extensions: [history(), keymap.of(historyKeymap), python(), chipsExtension(true, context)],
      }),
      parent: host,
    });
    return { view, host };
  }

  it('never rewrites the document — the doc after mount is byte-identical', () => {
    const doc = `x = ${itemAccessor('["email"]')}\ny = ${variableAccessor('retries')}`;
    const { view, host } = mount(doc);
    expect(view.state.doc.toString()).toBe(doc);
    view.destroy();
    host.remove();
  });

  it('leaves Ln, Col exactly what plain-text counting gives, chip or no chip', () => {
    const doc = `first line\nsecond ${itemAccessor('["email"]')} line\nthird`;
    const { view, host } = mount(doc);
    // The position right after the accessor, on line 2 — computed from the
    // plain string, independent of anything the plugin drew.
    const secondLineStart = doc.indexOf('\n') + 1;
    const afterAccessor = secondLineStart + `second ${itemAccessor('["email"]')}`.length;
    const line = view.state.doc.lineAt(afterAccessor);
    expect(line.number).toBe(2);
    expect(afterAccessor - line.from).toBe(`second ${itemAccessor('["email"]')}`.length);
    view.destroy();
    host.remove();
  });

  it('the × button deletes through a normal dispatch, so ⌘Z restores it', () => {
    const doc = `x = ${itemAccessor('["email"]')}`;
    const { view, host } = mount(doc);
    const button = host.querySelector('button[aria-label^="Remove"]') as HTMLButtonElement | null;
    expect(button).not.toBeNull();
    button!.dispatchEvent(new MouseEvent('mousedown', { bubbles: true }));
    expect(view.state.doc.toString()).toBe('x = ');
    undo(view);
    expect(view.state.doc.toString()).toBe(doc);
    redo(view);
    expect(view.state.doc.toString()).toBe('x = ');
    view.destroy();
    host.remove();
  });

  it('double-click expands one chip to the accessor; blur chips it again', () => {
    const accessor = itemAccessor('["email"]');
    const doc = `x = ${accessor}`;
    const { view, host } = mount(doc);
    const chip = host.querySelector('[data-testid="reference-chip"]') as HTMLElement | null;
    expect(chip).not.toBeNull();
    chip!.dispatchEvent(new MouseEvent('dblclick', { bubbles: true }));
    expect(host.querySelector('[data-testid="reference-chip"]')).toBeNull();
    expect(view.state.doc.toString()).toBe(doc);
    expect(host.textContent).toContain(accessor);
    view.contentDOM.blur();
    expect(host.querySelector('[data-testid="reference-chip"]')).not.toBeNull();
    expect(view.state.doc.toString()).toBe(doc);
    view.destroy();
    host.remove();
  });

  it('moving the caret off an expanded accessor chips it again', () => {
    const doc = `x = ${itemAccessor('["email"]')}`;
    const { view, host } = mount(doc);
    host.querySelector('[data-testid="reference-chip"]')!.dispatchEvent(
      new MouseEvent('dblclick', { bubbles: true }),
    );
    expect(host.querySelector('[data-testid="reference-chip"]')).toBeNull();
    view.dispatch({ selection: { anchor: 0 } });
    expect(host.querySelector('[data-testid="reference-chip"]')).not.toBeNull();
    expect(view.state.doc.toString()).toBe(doc);
    view.destroy();
    host.remove();
  });

  it('an edit while expanded is a normal dispatch, and leaving it chips the new accessor', () => {
    const before = itemAccessor('["email"]');
    const after = itemAccessor('["name"]');
    const doc = `x = ${before}`;
    const { view, host } = mount(doc);
    host.querySelector('[data-testid="reference-chip"]')!.dispatchEvent(
      new MouseEvent('dblclick', { bubbles: true }),
    );
    const from = doc.indexOf(before);
    view.dispatch({ changes: { from, to: from + before.length, insert: after } });
    expect(view.state.doc.toString()).toBe(`x = ${after}`);
    view.dispatch({ selection: { anchor: 0 } });
    expect(host.querySelector('[data-testid="reference-chip"]')).not.toBeNull();
    expect(view.state.doc.toString()).toBe(`x = ${after}`);
    view.destroy();
    host.remove();
  });

  it('is not drawn when chips is off, but the match is still reported', () => {
    const doc = `x = ${itemAccessor('["email"]')}`;
    const found: unknown[] = [];
    const host = document.createElement('div');
    document.body.append(host);
    const view = new EditorView({
      state: EditorState.create({
        doc,
        extensions: [python(), chipsExtension(false, { directStep: STEP_A }, (chips) => found.push(...chips))],
      }),
      parent: host,
    });
    expect(host.querySelector('button[aria-label^="Remove"]')).toBeNull();
    expect(host.textContent).toContain(itemAccessor('["email"]'));
    expect(found).toHaveLength(1);
    view.destroy();
    host.remove();
  });
});
