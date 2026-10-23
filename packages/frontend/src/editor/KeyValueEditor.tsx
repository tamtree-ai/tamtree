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

import { ArrowDown, ArrowLeft, ArrowUp, Check, Copy, MoreHorizontal, Trash2 } from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';

import { CountChip, Input, Label, Menu, MenuCheckboxItem, MenuContent, MenuItem, MenuSeparator, MenuTrigger, Textarea, Tooltip } from '../components/ui';
import type { StepContract } from '../lib/flows';
import { cn } from '../lib/utils';
import { ExpressionModeField } from './ExpressionModeField';
import type { VariableSpec } from './types';
import type { UpstreamRef } from './upstream-ref';
import { AccessorChip } from './steppanel/AccessorChip';
import type { DirectRead } from './steppanel/direct-read';
import { sampleText } from './steppanel/InputCard';
import { READ_ONLY_OK } from './steppanel/read-only';
import {
  duplicateKvNames,
  emptyKvRow,
  isKvEditable,
  kvRowsFromText,
  kvRowsFromValue,
  kvRowsLabel,
  kvValueFromRows,
  newKvId,
  type KvRow,
  type KvShape,
} from './key-value-rows';

export type KvMode = 'rows' | 'json';

/**
 * §G1 — how a row's name is read back by whatever consumes it.
 *
 * The Code node's Inputs rows become the `inputs` binding, and the report this
 * answers is that nothing in the card ever showed the author the one string
 * they have to type: `inputs["number1"]` lived only in the code editor, while
 * the card showed a bare key above a `{{ }}` expression. Given this spec, the
 * name field renders **inside** its own accessor and the row carries a copy of
 * the exact text.
 *
 * Optional, and supplied by exactly one caller. A Set field or an HTTP header
 * has no accessor — it is not read back by name anywhere — so those rows are
 * unchanged, which is the whole reason this is a prop rather than a behaviour.
 */
export interface KvAccessorSpec {
  /** The frame drawn around the editable name, from `accessorAffix`. */
  affix: { prefix: string; suffix: string };
  /** The exact accessor for a name — what copy hands over. Never a literal:
   *  `code-accessors.ts` is the only module allowed to spell a read. */
  spell: (name: string) => string;
}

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
  /** §G1: draw each row as the wire it is — the name inside the accessor it
   *  produces, an arrow into the value that feeds it. Code node only. */
  accessor?: KvAccessorSpec;
  /** §G2: what each row's expression actually came out as, keyed by row name —
   *  `CodeTestResult.inputs`, resolved by the engine that handed the same dict
   *  to the sandbox. Absent until something has run, and a row missing from it
   *  prints nothing rather than an empty value. */
  resolvedValues?: Record<string, unknown>;
  /** §G4: given a row's stored value, the direct read that makes the row
   *  redundant — or `null`, which is nearly always. The caller owns the
   *  question (it knows which step is upstream); the row only draws the
   *  answer. */
  directRead?: (value: string) => DirectRead | null;
  /** These values land as data, so a plain value that reads like a number,
   *  `true`/`false` or `null` says it will be sent as text, and offers to send
   *  it typed. See `KeyValueParamSpec.typedValues`. */
  typedValues?: boolean;
  /** The caller draws the title itself — as a disclosure summary, say — so the
   *  editor keeps `label` for its aria strings only and does not print a second
   *  heading one line under the first. The count travels with the title in that
   *  case, which is the half of the header that has to be readable while the
   *  section is shut. */
  hideLabel?: boolean;
  /** Controlled `Fields | JSON`, for a caller that draws the switch itself —
   *  `ParamPanel` renders it into the card header's `accessory` slot so the
   *  card title, the count and the view switch are one row rather than two.
   *  Supplying these means "I draw the tabs"; the editor then draws none.
   *  Uncontrolled and unchanged for every other caller. Same shape §G6 gave
   *  `InlineDisclosure` when its summary had to move into a card header. */
  mode?: KvMode;
  onModeChange?: (mode: KvMode) => void;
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
  /** §A3's dock frame, passed straight through to each row's value control —
   *  a mapping row is exactly the case it exists for: the fields and the value
   *  they are going into, side by side rather than one over the other. */
  wantsDock?: boolean;
  overlayHost?: HTMLElement | null;
  onDockOpenChange?: (open: boolean) => void;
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
  accessor,
  resolvedValues,
  directRead,
  typedValues = false,
  hideLabel = false,
  mode: controlledMode,
  onModeChange,
  nodeNames,
  upstreamSteps,
  upstreamNames,
  contracts,
  contractsLoading,
  variables,
  onEditVariables,
  payload,
  onWantContracts,
  wantsDock,
  overlayHost,
  onDockOpenChange,
}: KeyValueEditorProps) {
  const editable = isKvEditable(value, shape);
  const [ownMode, setOwnMode] = useState<KvMode>('rows');
  const mode = controlledMode ?? ownMode;
  const setMode = onModeChange ?? setOwnMode;
  /* Controlled means the caller has taken the switch — it is drawing it
     somewhere this component cannot reach (a card header), and drawing a
     second one here would be two controls over one piece of state. */
  const drawsOwnTabs = controlledMode === undefined;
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
      {(!hideLabel || drawsOwnTabs) && (
      <div
        className={cn(
          'flex flex-wrap items-center gap-2',
          hideLabel ? 'justify-end' : 'justify-between',
        )}
      >
        {!hideLabel && (
          <div className="flex items-center gap-2">
            <Label>
              {label}
              {required && <span className="ml-0.5 text-danger-ink">*</span>}
            </Label>
            {rows.length > 0 && <CountChip count={rows.length} label={plural(rows.length)} />}
          </div>
        )}
        {drawsOwnTabs && (
          <KvModeTabs
            mode={mode}
            onModeChange={setMode}
            rowsLabel={kvRowsLabel(noun, shape)}
            ariaLabel={`${label} view`}
          />
        )}
      </div>
      )}

      {mode === 'rows' ? (
        <div className="flex flex-col gap-2">
          {/* One card per row, not a divided list. A pair is a name, a value
              and two controls over it — four lines of unequal weight — and a
              hairline between two of those reads as "one long table" rather
              than "these belong together". */}
          {rows.length === 0 ? (
            <p className="rounded-lg border border-line bg-surface px-3.5 py-3 text-sm text-ink-3">
              {emptyHint ?? `No ${plural(2)} yet — add one to set a value here.`}
            </p>
          ) : (
            <div className="flex flex-col gap-2.5">
                {rows.map((row, index) => (
                  <PairRow
                    key={row.id}
                    row={row}
                    index={index}
                    shape={shape}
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
                    accessor={accessor}
                    resolvedValues={resolvedValues}
                    directRead={directRead}
                    typedValues={typedValues}
                    nodeNames={nodeNames}
                    upstreamSteps={upstreamSteps}
                    upstreamNames={upstreamNames}
                    contracts={contracts}
                    contractsLoading={contractsLoading}
                    variables={variables}
                    onEditVariables={onEditVariables}
                    payload={payload}
                    onWantContracts={onWantContracts}
                    wantsDock={wantsDock}
                    overlayHost={overlayHost}
                    onDockOpenChange={onDockOpenChange}
                  />
                ))}
            </div>
          )}
          <button
            type="button"
            className="touch-target self-start rounded-btn border border-dashed border-brand/40 bg-brand-soft/40 px-3 py-2 text-sm font-bold text-brand-ink hover:bg-brand-soft"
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
  shape,
  noun,
  label,
  clash,
  onPatch,
  onRemove,
  onDuplicate,
  onMove,
  isFirst,
  isLast,
  accessor,
  resolvedValues,
  directRead,
  typedValues,
  nodeNames,
  upstreamSteps,
  upstreamNames,
  contracts,
  contractsLoading,
  variables,
  onEditVariables,
  payload,
  onWantContracts,
  wantsDock,
  overlayHost,
  onDockOpenChange,
}: {
  row: KvRow;
  index: number;
  shape: KvShape;
  noun: string;
  /** The capitalized noun, for the row's aria labels. */
  label: string;
  clash: boolean;
  accessor?: KvAccessorSpec;
  resolvedValues?: Record<string, unknown>;
  directRead?: (value: string) => DirectRead | null;
  typedValues?: boolean;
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
  wantsDock?: boolean;
  overlayHost?: HTMLElement | null;
  onDockOpenChange?: (open: boolean) => void;
}) {
  // ƒx (raw-expression) mode, transient and per row — never persisted, exactly
  // as `FieldRow` treats it for a string param (invariant I1).
  const [fxMode, setFxMode] = useState(false);

  // A `list` row has no name to edit: its position is its name. So the header
  // states the position where the other shapes put an editable key, and the
  // row is addressed as "Cell 1" rather than "Cell value 1" — there is no
  // name/value pair here to distinguish the halves of.
  const nameless = shape === 'list';
  const rowLabel = nameless ? `${label} ${index + 1}` : `${label} value ${index + 1}`;

  return (
    // Two lines, both visibly fields: the name box over the value box. Each
    // box carries its own focus border, so the card itself draws none — one
    // focus mark per row, and it says which of the two has the caret.
    <div className="overflow-hidden rounded-lg border border-line bg-surface">
      <div className="touch-row flex items-center gap-2 px-2 pt-2 pb-1">
        {/* §G1a: the accessor's two halves sit *outside* the input, so the box
            that highlights on hover/focus is exactly the part you can type in,
            and the part your code must spell verbatim reads as fixed text.
            Without an accessor the row still says what the name *is* — a key —
            in the same fixed-text position, so all three shapes read alike. A
            `list` puts the position there instead ("cell 2"), because that is
            what this row's name is, and there is nothing to type. */}
        {(nameless || accessor) && (
          <span aria-hidden className="shrink-0 font-mono text-sm text-ink-3">
            {nameless ? `${noun} ${index + 1}` : accessor!.affix.prefix}
          </span>
        )}
        {nameless ? (
          // The spacer keeps the pill and the ⋯ menu at the right edge, where
          // every other row in the editor has them.
          <span className="min-w-0 flex-1" />
        ) : (
          <Input
            aria-label={`${label} name ${index + 1}`}
            placeholder={`${noun} name`}
            className={cn(
              // A bordered box, not a ghost input: a ghost beside fixed text
              // read as more fixed text, and nobody saw that the name could be
              // typed (F1 gate, 2026-10-02). The glow is dropped because the
              // box sits in a card; its border alone marks focus.
              'touch-target min-w-0 flex-1 py-1 font-mono text-sm font-semibold focus:shadow-none',
              accessor && 'px-1.5',
            )}
            value={row.name}
            spellCheck={false}
            onChange={(event) => onPatch({ name: event.target.value })}
          />
        )}
        {accessor && (
          <>
            <span aria-hidden className="shrink-0 font-mono text-sm text-ink-3">
              {accessor.affix.suffix}
            </span>
            <CopyAccessor code={accessor.spell(row.name)} disabled={row.name.trim() === ''} />
          </>
        )}
        {!row.json && <ValueKindPill kind={valueKind(row.value, fxMode)} />}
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
        <div className="px-3 py-2.5">
          <Textarea
            aria-label={rowLabel}
            rows={3}
            spellCheck={false}
            className="font-mono text-sm leading-relaxed"
            value={row.value}
            onChange={(event) => onPatch({ value: event.target.value })}
          />
        </div>
      ) : (
        // §G1b: the arrow is the whole statement of direction — this name is
        // *fed by* what is in the box. One glyph rather than a caption per row,
        // because five rows of "value comes from" is a card you stop reading;
        // the word is there for a screen reader and the card's description
        // says the rest once.
        <div className="flex items-start gap-1.5">
          {accessor && (
            <span className="shrink-0 pt-2.5 pl-2 text-ink-3">
              <ArrowLeft className="size-3.5" aria-hidden />
              <span className="sr-only">value comes from</span>
            </span>
          )}
          <div className="min-w-0 flex-1">
            <div className="mx-2 mb-2 overflow-hidden rounded-sm border border-line-2 bg-surface transition-[border-color] hover:border-line-strong focus-within:border-focus">
            <ExpressionModeField
              ariaLabel={rowLabel}
              paramType="string"
              // This wrapper draws the box, matching the name box above, so the
              // field's own frame (and its glow) stays off.
              frame="bare"
              // One line with ƒx and { } at its end: a footer band per row
              // made five inputs a screenful (F1 gate, 2026-10-02).
              compact
              toolbarPlacement="inline-end"
              // What the picker drops is an upstream *field*, whatever this row
              // is called — and "insert a cell" would name the box you are
              // typing into rather than the thing arriving in it.
              placeholder={`Type a value, or insert a ${nameless ? 'field' : noun} →`}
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
              wantsDock={wantsDock}
              overlayHost={overlayHost}
              onDockOpenChange={onDockOpenChange}
            />
            </div>
            {/* `empty:hidden`: with nothing resolved and no hint, this band
                would still add its padding under every row. */}
            <div className="px-3 pb-1.5 empty:hidden">
              <ResolvedValue name={row.name} values={resolvedValues} />
              <DirectReadHint hint={directRead?.(row.value) ?? null} />
              {typedValues && !fxMode && (
                <SentAsTextHint value={row.value} onSendTyped={() => onPatch({ json: true })} />
              )}
            </div>
          </div>
        </div>
      )}

      {clash && (
        <p className="px-3 pb-2 text-sm text-danger-ink">Two {noun}s can’t share a name.</p>
      )}
    </div>
  );
}

/**
 * What this row is holding, in one word.
 *
 * Derived on every render, never stored — the row has one value and this is a
 * reading of it, so there is nothing here that can go stale or disagree with
 * the box below it.
 *
 * `expression` is the one that is about the *view* rather than the value, and
 * deliberately so: ƒx mode is the mode where what you see is raw engine
 * dialect, and saying so beside the name is the difference between "why is
 * this box full of braces" and an answer.
 */
function valueKind(value: string, fxMode: boolean): 'expression' | 'reference' | 'text' {
  if (fxMode) return 'expression';
  return value.includes('{{') ? 'reference' : 'text';
}

function ValueKindPill({ kind }: { kind: ReturnType<typeof valueKind> }) {
  return (
    <span
      className={cn(
        'shrink-0 rounded-full px-2 py-0.5 text-xs font-semibold',
        kind === 'expression'
          ? 'bg-brand-soft text-brand-ink'
          : kind === 'reference'
            ? 'bg-surface-2 text-ink-2'
            : 'bg-surface-2 text-ink-3',
      )}
    >
      {kind}
    </span>
  );
}

/**
 * §G2 — what this row actually came out as, under the expression that produced
 * it.
 *
 * The single highest-leverage line on the card: two notations and no data is an
 * abstraction an author has to hold in their head, and `= 3` under the
 * expression turns it into something they can see. The value is the server's —
 * `resolve_inputs` handed the identical dict to the sandbox — never a
 * client-side evaluation of `{{ }}`, which would be a second answer to a
 * question the engine already answers, wrong exactly where it matters.
 *
 * Absent is silence, not `= undefined`: no run yet, a row added since the last
 * one, or a server predating this all take the same quiet path. Rendered as
 * text (never `innerHTML`) — run data is hostile input.
 */
function ResolvedValue({ name, values }: { name: string; values?: Record<string, unknown> }) {
  const key = name.trim();
  if (!values || key === '' || !Object.hasOwn(values, key)) return null;
  const raw = values[key];
  const text = sampleText(raw);
  return (
    <p
      className="mt-1 truncate px-0.5 font-mono text-xs text-ink-3"
      title={`${text} — from the last Run code`}
    >
      = {text}
    </p>
  );
}

/**
 * §G4 — "you did not need this row", said once, next to the row.
 *
 * See `direct-read.ts` for when this fires and why it never fires on a guess.
 * It offers the alternative as a copyable accessor and stops there: removing
 * the row is the author's call, from the row's own menu.
 */
/**
 * A plain value that reads like a number, `true`/`false` or `null` is still
 * sent as text — `0.8` arrives as `"0.8"` (F1 gate, 2026-10-02). Said under the
 * row, with the one-click way to send it typed: Value is JSON, which stores
 * the parsed value. Silent for anything else, so ordinary text gets no note.
 */
function SentAsTextHint({ value, onSendTyped }: { value: string; onSendTyped: () => void }) {
  const typed = typedReading(value);
  if (!typed) return null;
  return (
    <p className="mt-1 flex flex-wrap items-center gap-x-1.5 gap-y-0.5 px-0.5 text-sm text-ink-3">
      <span>
        Sent as the text <span className="font-mono text-ink-2">"{value.trim()}"</span>.
      </span>
      <button
        type="button"
        onClick={onSendTyped}
        className="touch-target font-medium text-brand-ink underline-offset-2 hover:underline"
      >
        Send as {typed}
      </button>
    </p>
  );
}

/** What a plain value would be if it were not text, in words — or null. */
function typedReading(value: string): string | null {
  const trimmed = value.trim();
  if (/^-?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$/.test(trimmed)) return 'a number';
  if (trimmed === 'true' || trimmed === 'false') return 'true/false';
  if (trimmed === 'null') return 'null';
  return null;
}

function DirectReadHint({ hint }: { hint: DirectRead | null }) {
  if (!hint) return null;
  return (
    <p className="mt-1 flex flex-wrap items-center gap-x-1 gap-y-0.5 px-0.5 text-sm text-ink-3">
      <span className="font-mono text-ink-2">{hint.stepName}</span>
      <span>runs right before this step, so your code can read this directly as</span>
      <AccessorChip code={hint.accessor} />
      <span>— no input row needed.</span>
    </p>
  );
}

/**
 * §G1c — copy the row's accessor.
 *
 * `AccessorChip` is the product's control for "an accessor you can put in your
 * code" and is not reusable here: it owns its text, and this row's text is an
 * editable input the chip would have to render *around*. So this repeats that
 * chip's confirm-on-the-control pattern — the same inline
 * `clipboard.writeText` + timed `Check` that nine other call sites in the
 * frontend use — rather than inventing a toast for a 20px button.
 *
 * Insert-at-caret is deliberately absent. It exists one row under the editor
 * (`CodeArgs` draws every input name as an insertable chip), and reaching
 * `CodePane`'s editor handle from a card `ParamPanel` renders is plumbing for
 * an affordance the author already has in front of them.
 */
function CopyAccessor({ code, disabled }: { code: string; disabled?: boolean }) {
  const [copied, setCopied] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);
  return (
    <Tooltip content={disabled ? 'Name this input first' : `Copy ${code}`}>
      <button
        type="button"
        disabled={disabled}
        aria-label={disabled ? 'Copy accessor' : `Copy ${code}`}
        className="touch-target flex size-7 shrink-0 items-center justify-center rounded-sm text-ink-3 hover:bg-surface-2 hover:text-ink disabled:opacity-40"
        onClick={() => {
          void navigator.clipboard?.writeText(code);
          setCopied(true);
          clearTimeout(timer.current);
          timer.current = setTimeout(() => setCopied(false), 1200);
        }}
      >
        {copied ? (
          <Check className="size-4" aria-hidden />
        ) : (
          <Copy className="size-4" aria-hidden />
        )}
      </button>
    </Tooltip>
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

/**
 * The `Fields | JSON` switch, on its own so a caller that hosts it in a card
 * header renders the *same* control rather than a lookalike. Exported for
 * exactly one reason and it is a good one: two segmented switches over one
 * piece of state, drawn by two files, drift.
 */
export function KvModeTabs({
  mode,
  onModeChange,
  rowsLabel,
  ariaLabel,
}: {
  mode: KvMode;
  onModeChange: (mode: KvMode) => void;
  rowsLabel: string;
  ariaLabel: string;
}) {
  return (
    <div className="flex gap-0.5 rounded-btn border border-line-2 bg-surface-2 p-0.5" role="group" aria-label={ariaLabel}>
      <ModeTab active={mode === 'rows'} onClick={() => onModeChange('rows')}>
        {rowsLabel}
      </ModeTab>
      <ModeTab active={mode === 'json'} onClick={() => onModeChange('json')}>
        JSON
      </ModeTab>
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
      {...READ_ONLY_OK}
      className={cn(
        // The workbench panes' segmented control, exactly: a view switch is
        // not an action, so the active side is ink on white, not brand.
        'touch-target h-6 rounded-sm px-2 text-xs font-[650] transition-colors',
        active ? 'bg-surface text-ink shadow-sm' : 'text-ink-3 hover:text-ink',
      )}
    >
      {children}
    </button>
  );
}
