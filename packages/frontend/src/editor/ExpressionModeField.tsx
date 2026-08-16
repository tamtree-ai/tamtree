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
import { useEffect, useMemo, useRef } from 'react';

import { Textarea } from '../components/ui';
import type { StepContract } from '../lib/flows';
import { cn } from '../lib/utils';
import { toText } from './controls';
import { makePathRef, parseSegments } from './expression-pills';
import { InsertDataMenu, type UpstreamRef } from './InsertDataMenu';
import { PillInput, type PillInputHandle } from './PillInput';
import { fieldLookup, mismatchHint, type RefLookup } from './pill-types';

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
  onWantContracts?: () => void;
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
  onWantContracts,
}: ExpressionModeFieldProps) {
  const pillRef = useRef<PillInputHandle>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const firstRender = useRef(true);
  const text = toText(value);
  const lookup: RefLookup = useMemo(() => fieldLookup(contracts), [contracts]);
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
  const insertRef = (nodeId: string, expression: string) => {
    if (!fxMode) {
      pillRef.current?.insertRef(nodeId, expression);
      return;
    }
    const el = textareaRef.current;
    const raw = makePathRef(nodeId, expression).raw;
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

  return (
    <div className="flex flex-col gap-1.5">
      {/* One box: the value on top, a toolbar of the two ways to fill it
       *  (ƒx / Insert data) docked under it rather than floating beside the
       *  label or below the field as their own rows — the same shell for
       *  every string param, whatever node it belongs to. */}
      <div className="overflow-hidden rounded-btn border border-line-2 bg-surface transition-[border-color,box-shadow] focus-within:border-focus focus-within:shadow-[0_0_0_3px_var(--focus-ring)]">
        <div className="max-h-[112px] min-h-[72px] overflow-y-auto">
          {fxMode ? (
            <Textarea
              ref={textareaRef}
              rows={3}
              className="min-h-[72px] resize-none border-0 bg-transparent font-mono text-sm leading-relaxed shadow-none focus:border-transparent focus:shadow-none focus:outline-none"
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
              multiline
            />
          )}
        </div>
        <div className="flex items-center gap-1 border-t border-line px-1.5 py-1">
          <button
            type="button"
            aria-pressed={fxMode}
            aria-label="Edit as expression"
            title="Edit as expression"
            onClick={onToggleFx}
            className={cn(
              'touch-target rounded-sm px-2 py-1 font-mono text-xs font-semibold italic',
              fxMode ? 'bg-brand-soft text-brand-ink' : 'text-ink-2 hover:bg-surface-2',
            )}
          >
            ƒx
          </button>
          <InsertDataMenu
            steps={upstreamSteps}
            contracts={contracts}
            loading={contractsLoading}
            onOpen={onWantContracts}
            onPick={insertRef}
            bare
          />
        </div>
      </div>
      {hint && <p className="text-sm text-warn-ink">{hint}</p>}
      {fxMode && upstreamNames.length > 0 && (
        <p className="text-sm text-ink-3">
          Insert data with <code className="font-mono text-ink-2">{'{{ }}'}</code> from{' '}
          {upstreamNames.join(' · ')}
        </p>
      )}
    </div>
  );
}
