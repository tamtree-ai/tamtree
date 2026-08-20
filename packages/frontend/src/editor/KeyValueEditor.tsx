/**
 * T3.13 — the Key/Value editor: named rows where a raw JSON textarea used to
 * be, with the same value control a `string` param gets.
 *
 * The gap it closes: T3.8/T3.9 wired the pill menu ("Insert data") into
 * exactly one control path, `ExpressionModeField`, which `FieldRow` reaches
 * only for `type: "string"`. Every `json`/`collection` param went through
 * `JsonControl` — a raw textarea with no upstream wiring, deliberately so,
 * because that module is shared with the connection-config form, which has no
 * upstream steps. The editor inherited the connection form's limitation
 * instead of the other way around, and the params it hits are the ones where
 * mapping matters most: Set's `Fields`, an HTTP request's query/headers/body,
 * a Code step's `input_data`.
 *
 * Three surfaces, one value — the shape `SchemaBuilder` established for
 * `input_schema` and this follows deliberately:
 * - **Rows** — name + value, where the value control is the very same
 *   `ExpressionModeField` (pill view, ƒx toggle, Insert data, typed pills).
 * - **JSON** — the same value as text, synced both ways, for someone pasting
 *   an object they already have.
 * - **Neither** — when the stored value is a whole-param expression or a shape
 *   rows cannot hold, the raw JSON is shown with the reason, rather than rows
 *   quietly dropping it.
 *
 * Conversion lives in `key-value-rows.ts` and is pure; this file is the
 * surface. `JsonControl` in `components/fields` is untouched — routing happens
 * in `ParamPanel` (T3.14), so the connection form keeps the control that is
 * right for it.
 */

import { ArrowDown, ArrowUp, Copy, MoreHorizontal, Trash2 } from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';

import { CountChip, Input, Label, Menu, MenuCheckboxItem, MenuContent, MenuItem, MenuSeparator, MenuTrigger, Textarea, Tooltip } from '../components/ui';
import type { StepContract } from '../lib/flows';
import { cn } from '../lib/utils';
import { ExpressionModeField } from './ExpressionModeField';
import type { VariableSpec } from './types';
import type { UpstreamRef } from './InsertDataMenu';
import { SCHEMA_GHOST_INPUT_CLASS } from './schema-types';
import {
  duplicateKvNames,
  emptyKvRow,
  isKvEditable,
  kvRowsFromText,
  kvRowsFromValue,
  kvValueFromRows,
  newKvId,
  type KvRow,
  type KvShape,
} from './key-value-rows';

type Mode = 'rows' | 'json';

export interface KeyValueEditorProps {
  label: string;
  description?: string | null;
  required?: boolean;
  /** How the param stores its pairs — see `KvShape`. */
  shape: KvShape;
  value: unknown;
  onChange: (value: unknown) => void;
  /** What one pair is called here: "field", "header", "input". Drives the
   *  placeholder, the add button and the count chip, so a Code node says
   *  "input" where Set says "field" without a second component. */
  noun?: string;
  /** The one sentence an empty editor gets. Node-specific, because "no fields
   *  yet" is not what a Code author needs to read — they need to know the rows
   *  become the `inputs` binding. */
  emptyHint?: string;
  /* The pill wiring, passed straight through to each row's value control. */
  nodeNames?: Record<string, string>;
  upstreamSteps?: UpstreamRef[];
  upstreamNames: string[];
  contracts?: Record<string, StepContract | undefined>;
  contractsLoading?: boolean;
  /** P2c/P2d: the two non-step sources. Passed straight through — this editor
   *  is the Code node's Input Data rows, which is the reported case for
   *  "$vars is not offered anywhere". */
  variables?: readonly VariableSpec[];
  onEditVariables?: () => void;
  payload?: StepContract;
  onWantContracts?: () => void;
}

export function KeyValueEditor({
  label,
  description,
  required = false,
  shape,
  value,
  onChange,
  noun = 'field',
  emptyHint,
  nodeNames,
  upstreamSteps,
  upstreamNames,
  contracts,
  contractsLoading,
  variables,
  onEditVariables,
  payload,
  onWantContracts,
}: KeyValueEditorProps) {
  const editable = isKvEditable(value, shape);
  const [mode, setMode] = useState<Mode>('rows');
  const [rows, setRows] = useState<KvRow[]>(() => kvRowsFromValue(value, shape));
  // What we last wrote out, so an external change (undo, a Composer edit, a
  // save round-trip) resyncs the rows while our own keystroke does not — that
  // would rebuild every row id mid-edit and steal focus. Same guard as
  // `SchemaBuilder`, for the same reason.
  const ours = useRef<string>(JSON.stringify(value ?? null));

  useEffect(() => {
    const incoming = JSON.stringify(value ?? null);
    if (incoming === ours.current) return;
    ours.current = incoming;
    setRows(kvRowsFromValue(value, shape));
  }, [value, shape]);

  const commit = (next: KvRow[]) => {
    setRows(next);
    const serialized = kvValueFromRows(next, shape);
    ours.current = JSON.stringify(serialized ?? null);
    onChange(serialized);
  };

  const patch = (index: number, next: Partial<KvRow>) =>
    commit(rows.map((row, i) => (i === index ? { ...row, ...next } : row)));

  const duplicates = duplicateKvNames(rows);
  const plural = (count: number) => `${noun}${count === 1 ? '' : 's'}`;
  // Aria labels read as sentences ("Input name 1"), so the noun leads them
  // capitalized while the buttons keep it mid-sentence ("+ Add input").
  const Noun = noun.charAt(0).toUpperCase() + noun.slice(1);

  // A value rows cannot hold — a whole-param `{{ }}` expression producing the
  // object, or a list where a map belongs. Rows would drop it, so they are not
  // offered at all: the raw JSON, and the reason, in place of a lie.
  if (!editable) {
    return (
      <div className="flex flex-col gap-1.5">
        <Label>
          {label}
          {required && <span className="ml-0.5 text-danger-ink">*</span>}
        </Label>
        <RawJson label={label} shape={shape} value={value} onChange={onChange} />
        <p className="text-sm text-ink-3">
          This is set as a whole — clear it to fill in {plural(2)} one at a time.
        </p>
        {description && <p className="text-sm text-ink-3">{description}</p>}
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Label>
            {label}
            {required && <span className="ml-0.5 text-danger-ink">*</span>}
          </Label>
          {rows.length > 0 && <CountChip count={rows.length} label={plural(rows.length)} />}
        </div>
        <div
          className="flex gap-0.5 rounded-btn bg-surface-2 p-0.5"
          role="group"
          aria-label={`${label} view`}
        >
          <ModeTab active={mode === 'rows'} onClick={() => setMode('rows')}>
            {noun === 'field' ? 'Fields' : 'Rows'}
          </ModeTab>
          <ModeTab active={mode === 'json'} onClick={() => setMode('json')}>
            JSON
          </ModeTab>
        </div>
      </div>

      {mode === 'rows' ? (
        <div className="flex flex-col gap-2">
          <div className="overflow-hidden rounded-lg border border-line bg-surface">
            {rows.length === 0 ? (
              <p className="px-3.5 py-3 text-sm text-ink-3">
                {emptyHint ?? `No ${plural(2)} yet — add one to set a value here.`}
              </p>
            ) : (
              <div className="divide-y divide-line">
                {rows.map((row, index) => (
                  <PairRow
                    key={row.id}
                    row={row}
                    index={index}
                    noun={noun}
                    label={Noun}
                    clash={row.name.trim() !== '' && duplicates.has(row.name.trim())}
                    onPatch={(next) => patch(index, next)}
                    onRemove={() => commit(rows.filter((_, i) => i !== index))}
                    onDuplicate={() =>
                      commit([
                        ...rows.slice(0, index + 1),
                        { ...row, id: newKvId() },
                        ...rows.slice(index + 1),
                      ])
                    }
                    onMove={(direction) => {
                      const target = direction === 'up' ? index - 1 : index + 1;
                      if (target < 0 || target >= rows.length) return;
                      const next = [...rows];
                      [next[index], next[target]] = [next[target], next[index]];
                      commit(next);
                    }}
                    isFirst={index === 0}
                    isLast={index === rows.length - 1}
                    nodeNames={nodeNames}
                    upstreamSteps={upstreamSteps}
                    upstreamNames={upstreamNames}
                    contracts={contracts}
                    contractsLoading={contractsLoading}
                    variables={variables}
                    onEditVariables={onEditVariables}
                    payload={payload}
                    onWantContracts={onWantContracts}
                  />
                ))}
              </div>
            )}
          </div>
          <button
            type="button"
            className="touch-target self-start rounded-btn border border-line-2 px-2.5 py-1.5 text-sm font-semibold text-ink-2 hover:bg-surface-2"
            onClick={() => commit([...rows, emptyKvRow()])}
          >
            + Add {noun}
          </button>
        </div>
      ) : (
        <RawJson
          label={label}
          shape={shape}
          value={kvValueFromRows(rows, shape)}
          onChange={(next) => {
            // The JSON tab edits the same document the rows do, so a value
            // typed here rebuilds them — and `ours` is stamped first, or the
            // resync effect would rebuild the rows a second time on the way
            // back through the parent's state.
            ours.current = JSON.stringify(next ?? null);
            if (isKvEditable(next, shape)) setRows(kvRowsFromValue(next, shape));
            onChange(next);
          }}
        />
      )}

      {description && <p className="text-sm text-ink-3">{description}</p>}
    </div>
  );
}

/** One name→value pair in a divided list. The value uses the same rich
 *  `ExpressionModeField` as the Approval gate's Headline / Context — multiline
 *  pill view with ƒx and Insert data docked below, not squeezed into one line. */
function PairRow({
  row,
  index,
  noun,
  label,
  clash,
  onPatch,
  onRemove,
  onDuplicate,
  onMove,
  isFirst,
  isLast,
  nodeNames,
  upstreamSteps,
  upstreamNames,
  contracts,
  contractsLoading,
  variables,
  onEditVariables,
  payload,
  onWantContracts,
}: {
  row: KvRow;
  index: number;
  noun: string;
  /** The capitalized noun, for the row's aria labels. */
  label: string;
  clash: boolean;
  onPatch: (next: Partial<KvRow>) => void;
  onRemove: () => void;
  onDuplicate: () => void;
  onMove: (direction: 'up' | 'down') => void;
  isFirst: boolean;
  isLast: boolean;
  nodeNames?: Record<string, string>;
  upstreamSteps?: UpstreamRef[];
  upstreamNames: string[];
  contracts?: Record<string, StepContract | undefined>;
  contractsLoading?: boolean;
  /** P2c/P2d: the two non-step sources. Passed straight through — this editor
   *  is the Code node's Input Data rows, which is the reported case for
   *  "$vars is not offered anywhere". */
  variables?: readonly VariableSpec[];
  onEditVariables?: () => void;
  payload?: StepContract;
  onWantContracts?: () => void;
}) {
  // ƒx (raw-expression) mode, transient and per row — never persisted, exactly
  // as `FieldRow` treats it for a string param (invariant I1).
  const [fxMode, setFxMode] = useState(false);

  return (
    <div className="flex flex-col gap-2 px-3 py-2.5">
      <div className="touch-row flex items-center gap-2">
        <Input
          aria-label={`${label} name ${index + 1}`}
          placeholder={`${noun} name`}
          className={cn(SCHEMA_GHOST_INPUT_CLASS, 'min-w-0 flex-1')}
          value={row.name}
          spellCheck={false}
          onChange={(event) => onPatch({ name: event.target.value })}
        />
        <Menu>
          <Tooltip content={`More actions for ${noun} ${index + 1}`}>
            <MenuTrigger asChild>
              <button
                type="button"
                aria-label={`More actions for ${noun} ${index + 1}`}
                className="touch-target flex size-7 shrink-0 items-center justify-center rounded-sm text-ink-3 hover:bg-surface-2 hover:text-ink"
              >
                <MoreHorizontal className="size-4" aria-hidden />
              </button>
            </MenuTrigger>
          </Tooltip>
          <MenuContent>
            <MenuCheckboxItem
              className="touch-row"
              checked={row.json}
              onCheckedChange={(checked) => onPatch({ json: checked })}
            >
              Value is JSON
            </MenuCheckboxItem>
            <MenuSeparator />
            <MenuItem className="touch-row" icon={<ArrowUp className="h-4 w-4" aria-hidden />} disabled={isFirst} onSelect={() => onMove('up')}>
              Move up
            </MenuItem>
            <MenuItem className="touch-row" icon={<ArrowDown className="h-4 w-4" aria-hidden />} disabled={isLast} onSelect={() => onMove('down')}>
              Move down
            </MenuItem>
            <MenuItem className="touch-row" icon={<Copy className="h-4 w-4" aria-hidden />} onSelect={onDuplicate}>
              Duplicate
            </MenuItem>
            <MenuSeparator />
            <MenuItem className="touch-row" danger icon={<Trash2 className="h-4 w-4" aria-hidden />} onSelect={onRemove}>
              Remove
            </MenuItem>
          </MenuContent>
        </Menu>
      </div>

      {row.json ? (
        <Textarea
          aria-label={`${label} value ${index + 1}`}
          rows={3}
          spellCheck={false}
          className="font-mono text-sm leading-relaxed"
          value={row.value}
          onChange={(event) => onPatch({ value: event.target.value })}
        />
      ) : (
        <ExpressionModeField
          ariaLabel={`${label} value ${index + 1}`}
          paramType="string"
          value={row.value}
          onChange={(next) => onPatch({ value: next })}
          fxMode={fxMode}
          onToggleFx={() => setFxMode((m) => !m)}
          nodeNames={nodeNames}
          upstreamSteps={upstreamSteps}
          upstreamNames={upstreamNames}
          contracts={contracts}
          contractsLoading={contractsLoading}
          variables={variables}
          onEditVariables={onEditVariables}
          payload={payload}
          onWantContracts={onWantContracts}
        />
      )}

      {clash && <p className="text-sm text-danger-ink">Two {noun}s can’t share a name.</p>}
    </div>
  );
}

/** The escape hatch: the same value as raw JSON. Unparseable text is kept and
 *  named rather than thrown away — it is either mid-edit or an expression the
 *  engine resolves at run time. */
function RawJson({
  label,
  shape,
  value,
  onChange,
}: {
  label: string;
  shape: KvShape;
  value: unknown;
  onChange: (value: unknown) => void;
}) {
  const asText = useCallback(
    (input: unknown) =>
      typeof input === 'string'
        ? input
        : JSON.stringify(input ?? (shape === 'map' ? {} : []), null, 2),
    [shape],
  );
  const [text, setText] = useState(() => asText(value));
  const [focused, setFocused] = useState(false);

  // Resync from the stored value while the box is not being typed into — the
  // rows tab, an undo and a save round-trip all reach it this way.
  useEffect(() => {
    if (focused) return;
    setText(asText(value));
  }, [value, focused, asText]);

  const parsed = kvRowsFromText(text, shape);
  const invalid = text.trim() !== '' && parsed === null;

  return (
    <div className="flex flex-col gap-1">
      <Textarea
        aria-label={`${label} as JSON`}
        rows={8}
        spellCheck={false}
        className="font-mono text-sm leading-relaxed"
        value={text}
        onFocus={() => setFocused(true)}
        onBlur={() => setFocused(false)}
        onChange={(event) => {
          const next = event.target.value;
          setText(next);
          if (!next.trim()) {
            onChange(shape === 'map' ? {} : []);
            return;
          }
          try {
            onChange(JSON.parse(next) as unknown);
          } catch {
            // Held: the rows keep their last valid value until the text parses.
          }
        }}
      />
      {invalid && (
        <p className="text-sm text-warn-ink">
          Not valid JSON yet — the rows still have your last saved value.
        </p>
      )}
    </div>
  );
}

function ModeTab({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className={cn(
        'touch-target rounded-btn px-2.5 py-1 text-sm font-semibold transition-colors',
        active
          ? 'bg-surface text-brand-ink shadow-sm'
          : 'text-ink-3 hover:text-ink-2',
      )}
    >
      {children}
    </button>
  );
}
