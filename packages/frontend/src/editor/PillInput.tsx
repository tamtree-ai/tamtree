/** Data-pill editor (P10.19) — a constrained `contentEditable` that renders
 *  `{{ $node(...).json[...] }}` references as atomic pills mixed with free text,
 *  and serializes back to the exact stored string via `expression-pills.ts`.
 *
 *  The DOM is managed imperatively (React renders only the empty editable root)
 *  so React reconciliation never clobbers the caret. `expression-pills.ts` is
 *  the correctness core; this file is rendering + input constraints around it.
 *  Real-browser caret precision (adjacent pills, backspace-atomic) is proven by
 *  the Playwright e2e — jsdom's contentEditable is only partial.
 */
import { useEffect, useImperativeHandle, useRef, type Ref } from 'react';

import { cn } from '../lib/utils';
import { CONTROL_CLASS } from './controls';
import { parseSegments, type Segment } from './expression-pills';
import { segmentFor, stepSource, type RefLookup, type RefSource } from './pill-types';

export interface PillInputHandle {
  /** Insert a reference pill at the caret (or append if the caret is elsewhere).
   *  Inserts exactly the pill — no surrounding spaces (invariant I3). `expression`
   *  is the §6.7 subscript path a contract carries: `["customer"]["name"]`. */
  /** Source-shaped (`RefSource`), not a node id — the handle is what the
   *  picker's chosen row lands through, and not every source is a step. */
  insertRef: (source: RefSource, expression: string) => void;
  /** Insert already-written text at the caret, pilling whatever in it parses
   *  as a reference.
   *
   *  The picker's contract is **text** — it hands its caller the string its
   *  `InsertStrategy` spelled and knows nothing about `RefSource`, which is
   *  what lets one picker serve a code editor and an expression field. So the
   *  handle needs a text door, and `insertRef` becomes the thin one: it spells
   *  through `segmentFor` and calls this. Safe by the P10.19 round-trip law
   *  (`serializeSegments(parseSegments(s)) === s`), which this now exercises on
   *  every insert rather than only on every edit. */
  insertRaw: (raw: string) => void;
  focus: () => void;
}

interface PillInputProps {
  value: string;
  onChange: (value: string) => void;
  multiline?: boolean;
  ariaLabel: string;
  /** id → display name for the current graph; unknown ids still render as pills
   *  showing the raw id, styled as a warning. */
  nodeNames: Record<string, string>;
  /** T3.9: what each referenced path is, from the upstream contracts. Absent
   *  (or answering `undefined`) leaves every pill in its plain state — knowing
   *  nothing must look different from knowing the field is wrong. */
  lookup?: RefLookup;
  /** Undecorated: no border/radius of its own. `ExpressionModeField` docks
   *  this inside a wrapper that already draws the box and the ƒx/Insert-data
   *  toolbar under it, so a second border here would nest two boxes. */
  bare?: boolean;
  /** Shorter padding for Key/Value rows and other inline slots. */
  compact?: boolean;
  ref?: Ref<PillInputHandle>;
}

const PILL_BASE =
  'inline-block align-baseline select-none rounded-sm border px-[7px] text-sm mx-[1px] max-w-[240px] overflow-hidden text-ellipsis whitespace-nowrap';
const REF_PILL = cn(PILL_BASE, 'bg-brand-soft text-brand-ink border-brand-soft-2 font-semibold');
const REF_PILL_UNKNOWN = cn(
  PILL_BASE,
  'bg-warn-soft text-warn-ink border-warn font-semibold',
);
const EXPR_PILL = cn(PILL_BASE, 'bg-neutral-soft text-ink-2 border-line-2 font-mono');

function setPillTitle(span: HTMLSpanElement, title: string): void {
  span.title = `${title}\nDouble-click to edit`;
}

/** The inner text of a `{{ … }}` expr chip, braces stripped and trimmed. */
function exprInner(raw: string): string {
  return raw.slice(2, -2).trim();
}

/** Paint one ref pill: its label, its state and its tooltip.
 *
 *  Two ways a ref can be wrong, and they read differently on purpose. A pill
 *  naming a step that is not in the graph has lost its target — the step was
 *  deleted or the flow was pasted in from elsewhere. A pill naming a *field*
 *  the step's contract does not mention is pointed at the right step and the
 *  wrong data, which is the far commoner mistake and the one that used to
 *  surface only as a null at run time. Both warn; the tooltip says which.
 *
 *  The type rides in the label when we know it (T3.9): a mapping is a
 *  type-matching exercise, and every competitor makes you remember. */
function paintRef(
  span: HTMLSpanElement,
  seg: Extract<Segment, { kind: 'ref' }>,
  nodeNames: Record<string, string>,
  lookup?: RefLookup,
): void {
  const name = nodeNames[seg.nodeId];
  const stepKnown = name !== undefined;
  const info = lookup?.(stepSource(seg.nodeId), seg.expression);
  const fieldMissing = info?.known === false;
  span.className = stepKnown && !fieldMissing ? REF_PILL : REF_PILL_UNKNOWN;
  const type = info?.known ? info.type : undefined;
  span.textContent = `${stepKnown ? name : seg.nodeId} · ${seg.field}${type ? ` · ${type}` : ''}`;
  span.title = !stepKnown
    ? `Unknown step "${seg.nodeId}" — ${seg.raw}`
    : fieldMissing
      ? `${name} doesn't produce ${seg.field} — ${seg.raw}`
      : seg.raw;
  setPillTitle(span, span.title);
}

/** Paint one `$vars` pill (P2c).
 *
 *  Same two-state rule as a ref, one state shorter: there is no "unknown
 *  source" case, because `$vars` always exists. **Known** is a name the flow
 *  declares, and carries its type; **unknown** is a name it does not, which is
 *  a typo rather than a variable — a flow cannot write an undeclared name
 *  (D-V7 refuses that at save), so nothing else could have put it there.
 *  Warned, never blocked, like everything else in `pill-types`. */
function paintVars(
  span: HTMLSpanElement,
  seg: Extract<Segment, { kind: 'vars' }>,
  lookup?: RefLookup,
): void {
  const info = lookup?.({ kind: 'vars' }, seg.name);
  const missing = info?.known === false;
  // `REF_PILL`, not a colour of its own. Every one of these is a reference
  // resolved at run time, and a third pill colour would be claiming a
  // distinction the reader does not need to act on — the *label* already
  // carries it (a bare variable name, against a step pill's `Step · field`).
  // The tokens that would have been available are spoken for: `compose-*` is
  // the Composer's violet and would read as "AI", and there is no neutral
  // accent ramp to take.
  span.className = missing ? REF_PILL_UNKNOWN : REF_PILL;
  const type = info?.known ? info.type : undefined;
  span.textContent = `${seg.name}${type ? ` · ${type}` : ''}`;
  span.title = missing
    ? `This flow declares no variable called "${seg.name}" — ${seg.raw}`
    : seg.raw;
  setPillTitle(span, span.title);
}

/** Paint one `$json` pill — the item this step receives (P2d).
 *
 *  Labelled **Input**, the same word the panel's own card uses, because that is
 *  what `$json` is on every step. On a trigger it is the payload the run starts
 *  with, and there it is the only reference form available: a trigger has no
 *  upstream, so `$node("…")` has nothing to name. */
function paintJson(
  span: HTMLSpanElement,
  seg: Extract<Segment, { kind: 'json' }>,
  lookup?: RefLookup,
): void {
  const info = lookup?.({ kind: 'trigger-payload' }, seg.expression);
  const missing = info?.known === false;
  span.className = missing ? REF_PILL_UNKNOWN : REF_PILL;
  const type = info?.known ? info.type : undefined;
  span.textContent = `Input · ${seg.field}${type ? ` · ${type}` : ''}`;
  span.title = missing ? `Nothing here produces ${seg.field} — ${seg.raw}` : seg.raw;
  setPillTitle(span, span.title);
}

/** Build the atomic pill element for any non-text segment. Labels are set via
 *  `textContent` (never innerHTML): step/field names come from user + run data
 *  and are treated as hostile. `data-raw` carries the verbatim source so
 *  serialization never reconstructs from the (possibly renamed) label. */
function buildPill(
  doc: Document,
  seg: Exclude<Segment, { kind: 'text' }>,
  nodeNames: Record<string, string>,
  lookup?: RefLookup,
): HTMLSpanElement {
  const span = doc.createElement('span');
  span.setAttribute('contenteditable', 'false');
  span.setAttribute('data-raw', seg.raw);
  span.setAttribute('data-kind', seg.kind);
  if (seg.kind === 'ref') {
    paintRef(span, seg, nodeNames, lookup);
  } else if (seg.kind === 'vars') {
    paintVars(span, seg, lookup);
  } else if (seg.kind === 'json') {
    paintJson(span, seg, lookup);
  } else {
    span.className = EXPR_PILL;
    span.textContent = `ƒx ${exprInner(seg.raw)}`;
    setPillTitle(span, seg.raw);
  }
  return span;
}

/** Replace the editable root's children with the rendered segments of `value`.
 *  Allowed to reset the caret to the end — only runs on external changes. */
function buildDom(
  el: HTMLElement,
  value: string,
  nodeNames: Record<string, string>,
  lookup?: RefLookup,
): void {
  const doc = el.ownerDocument;
  el.replaceChildren();
  for (const seg of parseSegments(value)) {
    el.append(
      seg.kind === 'text' ? doc.createTextNode(seg.text) : buildPill(doc, seg, nodeNames, lookup),
    );
  }
}

/** Update ref pills' visible labels (and known/unknown styling) after a step
 *  rename — labels only; `data-raw` is untouched, so serialization is unchanged
 *  and no `onChange` fires. The nodeId/field come from `data-raw` (the canonical
 *  source), so relabeling is idempotent regardless of what the label shows. */
function relabelPills(
  el: HTMLElement,
  nodeNames: Record<string, string>,
  lookup?: RefLookup,
): void {
  el.querySelectorAll<HTMLSpanElement>(
    'span[data-kind="ref"], span[data-kind="vars"], span[data-kind="json"]',
  ).forEach((span) => {
    const raw = span.getAttribute('data-raw') ?? '';
    const seg = parseSegments(raw)[0];
    if (!seg) return;
    if (seg.kind === 'ref') paintRef(span, seg, nodeNames, lookup);
    else if (seg.kind === 'vars') paintVars(span, seg, lookup);
    else if (seg.kind === 'json') paintJson(span, seg, lookup);
  });
}

/** Serialize the DOM back to the stored string. Text nodes contribute their
 *  text; pills contribute `data-raw`; browser-inserted `<br>`/block wrappers
 *  (from Enter in multiline) normalize to `\n` (or `""` when single-line). */
function serialize(root: HTMLElement, multiline: boolean): string {
  const parts: string[] = [];
  const walk = (node: Node): void => {
    node.childNodes.forEach((child) => {
      if (child.nodeType === Node.TEXT_NODE) {
        parts.push(child.textContent ?? '');
        return;
      }
      if (child.nodeType !== Node.ELEMENT_NODE) return;
      const el = child as HTMLElement;
      const raw = el.getAttribute('data-raw');
      if (raw !== null) {
        parts.push(raw);
        return;
      }
      if (el.tagName === 'BR') {
        if (multiline) parts.push('\n');
        return;
      }
      // Block wrapper (Chromium wraps each Enter line in a <div>): its content
      // starts a new line.
      if ((el.tagName === 'DIV' || el.tagName === 'P') && multiline && parts.length > 0) {
        parts.push('\n');
      }
      walk(el);
    });
  };
  walk(root);
  return parts.join('');
}

const ALLOWED_INPUT_TYPES = new Set([
  'insertText',
  'insertReplacementText',
  'insertFromPaste',
  'insertCompositionText',
  'historyUndo',
  'historyRedo',
]);

export function PillInput({
  value,
  onChange,
  multiline = false,
  ariaLabel,
  nodeNames,
  lookup,
  bare,
  compact = false,
  ref,
}: PillInputProps) {
  const editorRef = useRef<HTMLDivElement>(null);
  const lastEmittedRef = useRef<string | null>(null);
  const composingRef = useRef(false);
  // Latest props, read by the once-attached native listeners.
  const onChangeRef = useRef(onChange);
  const multilineRef = useRef(multiline);
  const nodeNamesRef = useRef(nodeNames);
  const lookupRef = useRef(lookup);
  onChangeRef.current = onChange;
  multilineRef.current = multiline;
  nodeNamesRef.current = nodeNames;
  lookupRef.current = lookup;

  const emitChange = () => {
    const el = editorRef.current;
    if (!el) return;
    const serialized = serialize(el, multilineRef.current);
    lastEmittedRef.current = serialized;
    onChangeRef.current(serialized);
  };

  // Controlled sync: rebuild only when `value` differs from what we last
  // emitted (external change — node switch, ƒx toggle, undo from parent).
  // Initial `lastEmittedRef` is null, so this also does the first render.
  useEffect(() => {
    const el = editorRef.current;
    if (!el) return;
    if (value !== lastEmittedRef.current) {
      buildDom(el, value, nodeNamesRef.current, lookupRef.current);
      lastEmittedRef.current = value;
    }
  }, [value]);

  // Step rename, or contracts arriving: relabel pills in place (never rebuild,
  // never emit). A pill that gains its type the moment the contract lands must
  // not cost the caret, and must not look like an edit to the parent.
  useEffect(() => {
    const el = editorRef.current;
    if (el) relabelPills(el, nodeNames, lookup);
  }, [nodeNames, lookup]);

  /* Insert at the caret, or append when the caret is elsewhere — exactly the
     inserted text and no surrounding spaces (invariant I3). A run of segments
     rather than one pill, because the text handed in is arbitrary: today's
     callers pass a single reference, but a plain-text drop or a paste is the
     same gesture and must not silently lose its literal parts. */
  const insertRawAt = (raw: string) => {
    const el = editorRef.current;
    if (!el) return;
    const doc = el.ownerDocument;
    const fragment = doc.createDocumentFragment();
    for (const seg of parseSegments(raw)) {
      fragment.append(
        seg.kind === 'text'
          ? doc.createTextNode(seg.text)
          : buildPill(doc, seg, nodeNamesRef.current, lookupRef.current),
      );
    }
    // Held before insertion: a fragment is emptied by `insertNode`, so this is
    // the only moment its last node can be named to put the caret after it.
    const last = fragment.lastChild;
    const sel = doc.getSelection();
    if (sel && sel.rangeCount > 0 && el.contains(sel.anchorNode)) {
      const range = sel.getRangeAt(0);
      range.deleteContents();
      range.insertNode(fragment);
      if (last) {
        range.setStartAfter(last);
        range.collapse(true);
      }
      sel.removeAllRanges();
      sel.addRange(range);
    } else {
      el.append(fragment);
    }
    emitChange();
  };

  useImperativeHandle(
    ref,
    (): PillInputHandle => ({
      insertRef: (source, expression) => insertRawAt(segmentFor(source, expression).raw),
      insertRaw: insertRawAt,
      focus: () => editorRef.current?.focus(),
    }),
  );

  // All contentEditable input handling is native (React's synthetic events are
  // unreliable for contentEditable). Attached once; handlers read latest props
  // from refs.
  useEffect(() => {
    const el = editorRef.current;
    if (!el) return;

    const onBeforeInput = (event: Event) => {
      const e = event as InputEvent;
      const t = e.inputType;
      const allowed =
        ALLOWED_INPUT_TYPES.has(t) ||
        t.startsWith('delete') ||
        ((t === 'insertParagraph' || t === 'insertLineBreak') && multilineRef.current);
      if (!allowed) e.preventDefault();
    };

    const onInput = () => {
      if (composingRef.current) return;
      emitChange();
    };

    const onCompositionStart = () => {
      composingRef.current = true;
    };
    const onCompositionEnd = () => {
      composingRef.current = false;
      emitChange();
    };

    const onPaste = (event: Event) => {
      const e = event as ClipboardEvent;
      e.preventDefault();
      const text = e.clipboardData?.getData('text/plain') ?? '';
      if (!text) return;
      const doc = el.ownerDocument;
      // execCommand is still the only reliable caret-preserving insert path.
      const inserted = doc.execCommand?.('insertText', false, text) ?? false;
      if (!inserted) {
        const sel = doc.getSelection();
        if (sel && sel.rangeCount > 0 && el.contains(sel.anchorNode)) {
          const range = sel.getRangeAt(0);
          range.deleteContents();
          range.insertNode(doc.createTextNode(text));
          range.collapse(false);
          sel.removeAllRanges();
          sel.addRange(range);
        } else {
          el.append(doc.createTextNode(text));
        }
        emitChange();
      }
    };

    // Atomic-delete fallback: contentEditable=false children are usually atomic,
    // but browsers differ — explicitly remove a pill when Backspace lands right
    // after it (or Delete right before it).
    const removeAdjacentPill = (forward: boolean): boolean => {
      const sel = el.ownerDocument.getSelection();
      if (!sel || sel.rangeCount === 0 || !sel.isCollapsed) return false;
      const range = sel.getRangeAt(0);
      let target: Node | null = null;
      const { startContainer: node, startOffset: offset } = range;
      if (node === el) {
        target = forward ? el.childNodes[offset] ?? null : el.childNodes[offset - 1] ?? null;
      } else if (node.nodeType === Node.TEXT_NODE) {
        const atEdge = forward ? offset === (node.textContent?.length ?? 0) : offset === 0;
        if (atEdge) target = forward ? node.nextSibling : node.previousSibling;
      }
      if (target && (target as HTMLElement).getAttribute?.('data-raw') !== null) {
        (target as HTMLElement).remove();
        return true;
      }
      return false;
    };

    const onKeyDown = (event: Event) => {
      const e = event as KeyboardEvent;
      if (e.key === 'Enter' && !multilineRef.current) {
        e.preventDefault();
        return;
      }
      if ((e.key === 'Backspace' && removeAdjacentPill(false)) || (e.key === 'Delete' && removeAdjacentPill(true))) {
        e.preventDefault();
        emitChange();
      }
    };

    // Pasted `{{ }}` text stays raw until blur, then becomes pills. Rebuild only
    // if the DOM's pill count disagrees with what the string parses to.
    const onBlur = () => {
      const s = serialize(el, multilineRef.current);
      const parsedPills = parseSegments(s).filter((seg) => seg.kind !== 'text').length;
      const domPills = el.querySelectorAll('[data-raw]').length;
      if (parsedPills !== domPills) {
        buildDom(el, s, nodeNamesRef.current, lookupRef.current);
        lastEmittedRef.current = s;
      }
    };

    // Short edit while pill view is on: unwrap this one pill to its stored
    // `{{ … }}` so it can be typed. `onBlur` above re-pills whatever still
    // parses. Serialize is unchanged until they type, so this is not an edit.
    const onDblClick = (event: Event) => {
      const target = event.target as Node | null;
      const from = target instanceof Element ? target : target?.parentElement;
      const pill = from?.closest?.('[data-raw]');
      if (!pill || !el.contains(pill) || pill === el) return;
      event.preventDefault();
      const raw = pill.getAttribute('data-raw') ?? '';
      const text = el.ownerDocument.createTextNode(raw);
      pill.replaceWith(text);
      const sel = el.ownerDocument.getSelection();
      if (!sel) return;
      const range = el.ownerDocument.createRange();
      range.setStart(text, raw.length);
      range.collapse(true);
      sel.removeAllRanges();
      sel.addRange(range);
    };

    el.addEventListener('beforeinput', onBeforeInput);
    el.addEventListener('input', onInput);
    el.addEventListener('compositionstart', onCompositionStart);
    el.addEventListener('compositionend', onCompositionEnd);
    el.addEventListener('paste', onPaste);
    el.addEventListener('keydown', onKeyDown);
    el.addEventListener('blur', onBlur);
    el.addEventListener('dblclick', onDblClick);
    return () => {
      el.removeEventListener('beforeinput', onBeforeInput);
      el.removeEventListener('input', onInput);
      el.removeEventListener('compositionstart', onCompositionStart);
      el.removeEventListener('compositionend', onCompositionEnd);
      el.removeEventListener('paste', onPaste);
      el.removeEventListener('keydown', onKeyDown);
      el.removeEventListener('blur', onBlur);
      el.removeEventListener('dblclick', onDblClick);
    };
  }, []);

  return (
    <div
      ref={editorRef}
      contentEditable
      suppressContentEditableWarning
      role="textbox"
      aria-multiline={multiline}
      aria-label={ariaLabel}
      spellCheck={false}
      className={cn(
        bare
          ? cn(
              'w-full bg-transparent text-sm text-ink placeholder:text-ink-3 focus-visible:outline-none',
              compact ? 'px-2 py-1.5' : 'px-3 py-2.5',
            )
          : CONTROL_CLASS,
        'whitespace-pre-wrap break-words caret-brand',
        multiline && !compact && 'min-h-[72px] leading-relaxed',
        compact && 'min-h-[34px]',
      )}
    />
  );
}
