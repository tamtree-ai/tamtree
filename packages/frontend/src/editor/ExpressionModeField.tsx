/** ExpressionModeField (P10.20) — a `string` param that toggles between the
 *  P10.19 pill view and a raw `ƒx` expression editor. The stored value is the
 *  single source of truth; the toggle changes *rendering only* (PillInput already
 *  emits the serialized string on every edit, so pill↔ƒx is lossless by the
 *  P10.19 round-trip law — no separate parse/serialize step). Mode is transient
 *  component state (never persisted, invariant I1); the parent's per-node key
 *  resets it. Frontend-only. */
import { useEffect, useRef } from 'react';

import { cn } from '../lib/utils';
import { CONTROL_CLASS, toText } from './controls';
import { makeRef } from './expression-pills';
import { InsertDataMenu, type UpstreamRef } from './InsertDataMenu';
import { PillInput, type PillInputHandle } from './PillInput';
import type { PinnedData } from './types';

interface ExpressionModeFieldProps {
  ariaLabel: string;
  value: unknown;
  onChange: (value: string) => void;
  /** ƒx (raw expression) vs pill view — owned by the parent's label-row toggle. */
  fxMode: boolean;
  nodeNames?: Record<string, string>;
  upstreamSteps?: UpstreamRef[];
  /** P12.2 TR10e (c): lets the menu read a trigger's stored payload sample. */
  flowId?: string;
  /** Display names of upstream steps — the ƒx-mode `{{ }}` hint line. */
  upstreamNames: string[];
  runId?: string;
  pinnedData?: PinnedData;
}

export function ExpressionModeField({
  ariaLabel,
  value,
  onChange,
  fxMode,
  nodeNames = {},
  upstreamSteps = [],
  upstreamNames,
  runId,
  flowId,
  pinnedData = {},
}: ExpressionModeFieldProps) {
  const pillRef = useRef<PillInputHandle>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const firstRender = useRef(true);
  const text = toText(value);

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
  const insertRef = (nodeId: string, field: string) => {
    if (!fxMode) {
      pillRef.current?.insertRef(nodeId, field);
      return;
    }
    const el = textareaRef.current;
    const raw = makeRef(nodeId, field).raw;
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
      {fxMode ? (
        <textarea
          ref={textareaRef}
          rows={2}
          className={cn(CONTROL_CLASS, 'font-mono text-[12px] leading-relaxed')}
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
        />
      )}
      <div>
        <InsertDataMenu
          steps={upstreamSteps}
          runId={runId}
          flowId={flowId}
          pinnedData={pinnedData}
          onPick={insertRef}
        />
      </div>
      {fxMode && upstreamNames.length > 0 && (
        <p className="text-[12px] text-ink-3">
          Insert data with <code className="font-mono text-ink-2">{'{{ }}'}</code> from{' '}
          {upstreamNames.join(' · ')}
        </p>
      )}
    </div>
  );
}
