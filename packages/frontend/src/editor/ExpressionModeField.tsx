/** ExpressionModeField (P10.20) — a `string` param that toggles between the
 *  P10.19 pill view and a raw `ƒx` expression editor. The stored value is the
 *  single source of truth; the toggle changes *rendering only* (PillInput already
 *  emits the serialized string on every edit, so pill↔ƒx is lossless by the
 *  P10.19 round-trip law — no separate parse/serialize step). Mode is transient
 *  component state (never persisted, invariant I1); the parent's per-node key
 *  resets it. Frontend-only.
 *
 *  T3.9 added the checking layer: with the upstream contracts in hand, a pill
 *  can say what type it carries, a pill pointing at a field nobody produces can
 *  say so, and a string path feeding a number param can warn before the run
 *  does. All three are hints — nothing here blocks an edit or a save. A
 *  contract is descriptive (P12.2 TR10e) and can be wrong or stale; refusing an
 *  expression on its word would make the editor's guess authoritative over the
 *  author's intent. */
import { useEffect, useMemo, useRef, useState } from 'react';

import { Textarea } from '../components/ui';
import type { StepContract } from '../lib/flows';
import { cn } from '../lib/utils';
import { toText } from './controls';
import { parseSegments } from './expression-pills';
import { InsertDataMenu, type UpstreamRef } from './InsertDataMenu';
import type { VariableSpec } from './types';
import { PillInput, type PillInputHandle } from './PillInput';
import {
  fieldLookup,
  mismatchHint,
  segmentFor,
  type RefLookup,
  type RefSource,
} from './pill-types';
import { useInsertTargetClaim } from './steppanel/insert-target';

interface ExpressionModeFieldProps {
  ariaLabel: string;
  value: unknown;
  onChange: (value: string) => void;
  /** ƒx (raw expression) vs pill view — owned by the parent (per-node state,
   *  invariant I1); this field renders the toggle itself, docked in the same
   *  box as the value, rather than leaving the caller to place it beside a
   *  label. */
  fxMode: boolean;
  onToggleFx: () => void;
  /** The param's declared type, for the T3.9 mismatch hint. */
  paramType?: string;
  nodeNames?: Record<string, string>;
  upstreamSteps?: UpstreamRef[];
  /** Display names of upstream steps — the ƒx-mode `{{ }}` hint line. */
  upstreamNames: string[];
  /** T3.8: resolved contracts by node id (the panel fetches them once). */
  contracts?: Record<string, StepContract | undefined>;
  contractsLoading?: boolean;
  /** P2c: the flow's §6.7 variables, from the draft. Undefined for a caller
   *  with no draft in hand (tests, the crew inspector) — which is not the same
   *  as `[]`, and the menu renders the two differently. */
  variables?: readonly VariableSpec[];
  /** P2c: open Flow settings from the menu's empty state. */
  onEditVariables?: () => void;
  /** P2d: this step's own payload contract, offered when the step is a trigger
   *  and its fields are what `$json` reads. */
  payload?: StepContract;
  onWantContracts?: () => void;
  /** Shorter box for inline contexts (Key/Value rows). Default keeps the
   *  agent-prompt height. */
  compact?: boolean;
  /** Where the ƒx / Insert-data affordances live. `bottom` is the rich-input
   *  pattern (Agent prompt, If condition). `inline-end` puts icon buttons on
   *  the value's right edge — for table-like rows where a footer per line is
   *  too tall. */
  toolbarPlacement?: 'bottom' | 'inline-end';
  /** When `inline-end`: show mapping controls only on focus, unless the value
   *  already carries an expression or ƒx mode is on. */
  toolbarReveal?: 'always' | 'focus';
}

export function ExpressionModeField({
  ariaLabel,
  value,
  onChange,
  fxMode,
  onToggleFx,
  paramType,
  nodeNames = {},
  upstreamSteps = [],
  upstreamNames,
  contracts = {},
  contractsLoading = false,
  variables,
  onEditVariables,
  payload,
  onWantContracts,
  compact = false,
  toolbarPlacement = 'bottom',
  toolbarReveal = 'always',
}: ExpressionModeFieldProps) {
  const pillRef = useRef<PillInputHandle>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const firstRender = useRef(true);
  const [focused, setFocused] = useState(false);
  const text = toText(value);
  const lookup: RefLookup = useMemo(
    () => fieldLookup(contracts, { variables, payload }),
    [contracts, variables, payload],
  );
  const hint = useMemo(
    () => mismatchHint(parseSegments(text), lookup, paramType, nodeNames),
    [text, lookup, paramType, nodeNames],
  );

  // On a mode switch (not initial mount), move focus into the newly shown editor.
  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false;
      return;
    }
    if (fxMode) {
      const el = textareaRef.current;
      if (el) {
        el.focus();
        el.setSelectionRange(el.value.length, el.value.length);
      }
    } else {
      pillRef.current?.focus();
    }
  }, [fxMode]);

  /** Insert a canonical reference. In pill mode the PillInput handles the caret;
   *  in ƒx mode splice the raw `{{ … }}` at the textarea selection (I3: exactly
   *  the ref, no surrounding spaces) and return focus after it. */
  const insertRef = (source: RefSource, expression: string) => {
    if (!fxMode) {
      pillRef.current?.insertRef(source, expression);
      return;
    }
    const el = textareaRef.current;
    const raw = segmentFor(source, expression).raw;
    if (!el) {
      onChange(text + raw);
      return;
    }
    const start = el.selectionStart ?? el.value.length;
    const end = el.selectionEnd ?? el.value.length;
    onChange(el.value.slice(0, start) + raw + el.value.slice(end));
    const pos = start + raw.length;
    requestAnimationFrame(() => {
      el.focus();
      el.setSelectionRange(pos, pos);
    });
  };

  /* C1: while the caret is in this field, it is where the Input card's
     click-to-insert writes. `ariaLabel` is both the identity and the name the
     card prints — two fields in one panel cannot share a label without already
     being ambiguous to a screen reader. */
  const insertClaim = useInsertTargetClaim(ariaLabel, ariaLabel, insertRef);

  const hasMapping = fxMode || text.includes('{{');
  const showInlineToolbar = toolbarReveal !== 'focus' || hasMapping || focused;
  const inlineToolbar =
    toolbarPlacement === 'inline-end' && showInlineToolbar ? (
      <div className="flex shrink-0 items-center gap-0.5 border-l border-line bg-surface-2/60 px-0.5">
        <ToolbarButtons
          fxMode={fxMode}
          onToggleFx={onToggleFx}
          upstreamSteps={upstreamSteps}
          contracts={contracts}
          contractsLoading={contractsLoading}
          variables={variables}
          onEditVariables={onEditVariables}
          payload={payload}
          onWantContracts={onWantContracts}
          onPick={insertRef}
          iconOnly
        />
      </div>
    ) : null;

  const bottomToolbar =
    toolbarPlacement === 'bottom' ? (
      <div
        className={cn(
          'flex items-center gap-1 border-t border-line bg-surface-2/60 px-1.5',
          compact ? 'py-0.5' : 'py-1',
        )}
      >
        <ToolbarButtons
          fxMode={fxMode}
          onToggleFx={onToggleFx}
          upstreamSteps={upstreamSteps}
          contracts={contracts}
          contractsLoading={contractsLoading}
          variables={variables}
          onEditVariables={onEditVariables}
          payload={payload}
          onWantContracts={onWantContracts}
          onPick={insertRef}
        />
      </div>
    ) : null;

  return (
    <div className={cn('flex flex-col', compact ? 'gap-1' : 'gap-1.5')}>
      {/* Rich params: value on top, toolbar docked below (design mock 1a).
       *  Table-like rows: value + optional inline-end icons, one line tall. */}
      <div
        className={cn(
          'overflow-hidden rounded-btn border border-line-2 bg-surface transition-[border-color,box-shadow] focus-within:border-focus focus-within:shadow-[0_0_0_3px_var(--focus-ring)]',
          toolbarPlacement === 'inline-end' && 'flex min-w-0 items-stretch',
        )}
        onFocus={() => {
          setFocused(true);
          insertClaim.onFocus();
        }}
        onBlur={(event) => {
          if (!event.currentTarget.contains(event.relatedTarget as Node | null)) {
            setFocused(false);
            // The insert claim deliberately survives this — clicking the Input
            // card blurs the field it is about to write into.
          }
        }}
      >
        <div
          className={cn(
            'min-w-0 overflow-y-auto',
            toolbarPlacement === 'inline-end' ? 'flex-1' : 'w-full',
            compact ? 'max-h-[72px] min-h-[34px]' : 'max-h-[112px] min-h-[72px]',
          )}
        >
          {fxMode ? (
            <Textarea
              ref={textareaRef}
              rows={compact ? 1 : 3}
              className={cn(
                'resize-none border-0 bg-transparent font-mono text-sm leading-relaxed shadow-none focus:border-transparent focus:shadow-none focus:outline-none',
                compact ? 'min-h-[34px] py-2' : 'min-h-[72px]',
              )}
              aria-label={ariaLabel}
              spellCheck={false}
              value={text}
              onChange={(event) => onChange(event.target.value)}
            />
          ) : (
            <PillInput
              ref={pillRef}
              value={text}
              onChange={onChange}
              ariaLabel={ariaLabel}
              nodeNames={nodeNames}
              lookup={lookup}
              bare
              compact={compact}
              multiline={!compact}
            />
          )}
        </div>
        {inlineToolbar}
        {bottomToolbar}
      </div>
      {hint && <p className="text-sm text-warn-ink">{hint}</p>}
      {!compact && fxMode && upstreamNames.length > 0 && (
        <p className="text-sm text-ink-3">
          Use data with <code className="font-mono text-ink-2">{'{{ }}'}</code> from{' '}
          {upstreamNames.join(' · ')}
        </p>
      )}
    </div>
  );
}

function ToolbarButtons({
  fxMode,
  onToggleFx,
  upstreamSteps,
  contracts,
  contractsLoading,
  variables,
  onEditVariables,
  payload,
  onWantContracts,
  onPick,
  iconOnly = false,
}: {
  fxMode: boolean;
  onToggleFx: () => void;
  upstreamSteps: UpstreamRef[];
  contracts: Record<string, StepContract | undefined>;
  contractsLoading: boolean;
  variables?: readonly VariableSpec[];
  onEditVariables?: () => void;
  payload?: StepContract;
  onWantContracts?: () => void;
  onPick: (source: RefSource, expression: string) => void;
  iconOnly?: boolean;
}) {
  return (
    <>
      {/* §G1d: the word, not just the glyph. This is the control that swaps a
          labelled reference pill for the raw engine dialect
          (`{{ $node("id").json["x"] }}`), which is exactly the text a Code
          author then can't reconcile with `inputs["x"]` — and a tablet has no
          hover title to explain it. Same argument, same shape as `CodePane`'s
          "As code" toggle. Icon-only rows (inline-end toolbars, one line tall)
          have no room for it and keep the glyph plus its `aria-label`. */}
      <button
        type="button"
        aria-pressed={fxMode}
        aria-label="Edit as expression"
        title="Edit as expression"
        onClick={onToggleFx}
        className={cn(
          'touch-target rounded-sm font-mono text-xs font-semibold italic',
          iconOnly ? 'flex size-7 items-center justify-center' : 'flex items-center gap-1 px-2 py-1',
          fxMode ? 'bg-brand-soft text-brand-ink' : 'text-ink-2 hover:bg-surface-2',
        )}
      >
        ƒx
        {!iconOnly && <span className="not-italic">As expression</span>}
      </button>
      {/* P2c/P2d: `upstreamSteps.length > 0` used to be the whole test, and on a
          trigger it is always false — which is exactly where the two new
          sources live. The menu is worth showing when *any* source has
          something to offer. */}
      {upstreamSteps.length > 0 || variables !== undefined || payload || !iconOnly ? (
        <InsertDataMenu
          steps={upstreamSteps}
          contracts={contracts}
          variables={variables}
          onEditVariables={onEditVariables}
          payload={payload}
          loading={contractsLoading}
          onOpen={onWantContracts}
          onPick={onPick}
          bare
          iconOnly={iconOnly}
        />
      ) : null}
    </>
  );
}
