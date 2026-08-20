/**
 * C3 — the Code step's editor, in the panel: a surface you can size, and a
 * status bar that says where you are in it.
 *
 * What was here before was `CodeEditor` dropped into a field row with a 340px
 * scroll cap baked into its theme. Three things followed from that, and all
 * three are what this frame exists to fix:
 *
 * - **No way to make it bigger.** The cap was in the editor's own theme, so the
 *   answer to "I need to see more than twenty lines" was to scroll, forever.
 *   The grip drags 120–620px and the height is remembered (per user, not per
 *   step — see `editor-prefs.ts`).
 * - **No idea where you were.** A traceback says `line 14`; a wrapped editor
 *   with no gutter readout leaves you counting. Wrap is now **off** by default
 *   and the status bar prints `Ln, Col`.
 * - **Nowhere bigger to go.** For anything past a screenful the answer is the
 *   workspace (⌘E), and a mode nobody can find is a mode nobody has. The
 *   button for it is in the status bar, next to the size controls, which is
 *   where someone who has just run out of room is already looking.
 *
 * The editor's own undo stack stays separate from the flow document's — that is
 * `keyboard.ts`'s `isEditableTarget` rule, and it is why ⌘Z inside the code
 * never reverts a canvas change.
 */

import { Braces, Maximize2, Play, WrapText } from 'lucide-react';
import { useCallback, useMemo, useRef, useState } from 'react';

import {
  Button,
  Label,
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '../../components/ui';
import { CodeEditor, type CodeCaret, type CodeEditorHandle, type CodeLanguage } from '../CodeEditor';
import { resolveFieldDragKey, type Catalog } from '../insertpicker/catalog';
import { codeInsertStrategy, commitField } from '../insertpicker/insert-strategy';
import { InsertPicker, type InsertPickerProps } from '../insertpicker/InsertPicker';
import { AccessorChip } from './AccessorChip';
import { inputAccessor } from './code-accessors';
import type { CodeDataSources } from './code-data';
import { clearCodeHeight, readCodeHeight, useLayoutReset, writeCodeHeight } from '../editor-prefs';
import { cn } from '../../lib/utils';
import { CODE_DEFAULT_PX, clampCodeHeight, codeHeightFromDrag } from './code-layout';
import { chipContextFromCatalog, computeUses, type ReferenceChip } from './reference-chips';
import { UsesLine } from './UsesLine';

/** Named values on this step, as chips under the editor — the function-signature
 *  form. Insert is how you add one; this row is only what already exists. */
export function CodeArgs({
  data,
  onInsert,
}: {
  data: CodeDataSources;
  onInsert?: (text: string) => void;
}) {
  const args = data.args ?? data.inputs.map((name) => ({ name, sample: '' }));
  if (args.length === 0) return null;
  return (
    <div className="flex flex-wrap items-center gap-1.5 px-0.5 pt-2 text-xs text-ink-3">
      <span className="text-[10.5px] font-bold tracking-[.04em] uppercase">This step</span>
      {args.map(({ name, sample }) => (
        <span key={name} className="inline-flex min-w-0 items-center gap-1">
          <AccessorChip code={inputAccessor(name)} onInsert={onInsert} />
          {sample ? (
            <span className="max-w-[10rem] truncate font-mono text-[11.5px]" title={sample}>
              = {sample}
            </span>
          ) : null}
        </span>
      ))}
    </div>
  );
}

/** The remembered editor height, and the drag that sets it. Mirrors
 *  `useRunDrawer`'s resize down to the pointer capture — one grip, one drag,
 *  one write on release rather than one per pixel — because it is the same
 *  gesture and a second dialect of it would be a second thing to get right. */
function useCodeHeight() {
  const [height, setHeight] = useState(() => clampCodeHeight(readCodeHeight() ?? CODE_DEFAULT_PX));
  const [resizing, setResizing] = useState(false);
  const drag = useRef<{ startY: number; startHeight: number } | null>(null);
  const latest = useRef(height);
  latest.current = height;

  const startResize = useCallback((event: React.PointerEvent) => {
    drag.current = { startY: event.clientY, startHeight: latest.current };
    setResizing(true);
    const target = event.currentTarget as HTMLElement;
    target.setPointerCapture(event.pointerId);

    const onMove = (move: PointerEvent) => {
      const origin = drag.current;
      if (!origin) return;
      setHeight(codeHeightFromDrag(origin.startHeight, origin.startY, move.clientY));
    };
    const onUp = () => {
      drag.current = null;
      setResizing(false);
      target.removeEventListener('pointermove', onMove);
      target.removeEventListener('pointerup', onUp);
      writeCodeHeight(latest.current);
    };
    target.addEventListener('pointermove', onMove);
    target.addEventListener('pointerup', onUp);
  }, []);

  // Double-click the grip, and **Reset layout** — back to "never dragged"
  // rather than to the default written down a second time.
  const reset = useCallback(() => {
    clearCodeHeight();
    setHeight(CODE_DEFAULT_PX);
  }, []);
  useLayoutReset(reset);

  return { height, resizing, startResize, reset };
}

export interface CodePaneProps {
  language: CodeLanguage;
  value: string;
  onChange: (value: string) => void;
  /** `Cmd/Ctrl-Enter`, and the header's own `▶ Run` button — the same
   *  sandbox probe (`CodeRunSection`'s old primary button, moved up here so
   *  it sits with the card's other actions rather than below every settings
   *  card). Omitted, no `▶ Run` button renders in the header at all. */
  onRun?: () => void;
  /** Button state while `onRun`'s call is in flight — "Running…", disabled. */
  running?: boolean;
  /** Disables the header's `▶ Run` button (an unsaved flow has no run to
   *  fire). Distinct from `readOnly`, which disables editing the code
   *  itself. */
  runDisabled?: boolean;
  /** So a Fix-with-AI apply can move focus to the run button (CP-C4 decision
   *  3) — this button, now that it lives here rather than in
   *  `CodeRunSection`. */
  runButtonRef?: React.Ref<HTMLButtonElement>;
  readOnly?: boolean;
  placeholder?: string;
  /** The last run of *this code*, in a few words. Rendered at the right of the
   *  status bar, which is the one line always visible under the editor. */
  lastRun?: string;
  /** Open the code workspace (⌘E). Omitted where there is no workspace to open
   *  — a non-canvas caller — and then the button is not rendered rather than
   *  rendered dead. */
  onOpenWorkspace?: () => void;
  /** What this step's code can see: the incoming items' fields, for the
   *  argument chips under the editor and the `@`/`items[0][` completion
   *  sources. Omitted by a caller with no draft to read it from — a
   *  non-canvas caller, a test. */
  data?: CodeDataSources;
  /** Design spec §A: the picker's own data — every upstream step, direct and
   *  indirect (D-CN1). Separate from `data` because `InsertPicker` is the
   *  reusable core and does not know `CodeDataSources` exists; `data` still
   *  drives `CodeArgs` and the editor's completion sources. Omitted the same
   *  way `data` is — then `{ } Insert data` is absent rather than empty. */
  catalog?: Catalog;
  /** Scopes the picker's recents/favourites (`field-prefs.ts`). */
  flowId?: string;
  /** D-CN1 option 2: an indirect pick asks the caller to create the visible
   *  Input Data row that makes the read real. */
  onIndirectInsert?: InsertPickerProps['onIndirectInsert'];
  /** Fired when the picker opens — the panel's contract fetch is lazy. */
  onWantData?: () => void;
  /** Design spec §A3: where the picker's `dock` frame portals to — the editor
   *  grid's own mount point (`FlowCanvas`'s `overlayHost`). The Code step is
   *  one of the two callers the dock frame is opt-in for; omitted (a
   *  non-canvas caller, a test) the picker degrades to `popover`. */
  overlayHost?: HTMLElement | null;
  /** Told when the picker's `dock` frame opens or closes, so the canvas can
   *  reserve the width it costs (`insertPickerDockInsetPx`,
   *  `inspector-layout.ts`) when framing a selected step. */
  onInsertDockOpenChange?: (open: boolean) => void;
  /** The field's own label/required mark and its "Generate with AI" action —
   *  design spec §B2's Code card header (`CODE` label, the language select,
   *  `✦ Generate`, `{ } Insert data`, all one row). Rendered here, not by the
   *  caller, because the picker's insert has to reach this pane's own editor
   *  ref, and because the header is one row: a language control drawn by the
   *  caller as an ordinary field (its own label, full width, below the
   *  editor) is a second row wearing the first row's clothes, not the same
   *  control moved. */
  label?: string;
  required?: boolean;
  onGenerate?: () => void;
  /** Design spec §B2: the compact language toggle in the card header.
   *  Omitted, the header has no language control at all — a non-Code caller,
   *  a test — rather than one that does nothing. */
  onLanguageChange?: (language: CodeLanguage) => void;
  /** Design spec §B4: clicking a name on the `Uses` line selects that step on
   *  the canvas. Omitted, the names render as plain text — the same
   *  degrade `StepPanelNav`'s own `onSelectStep` takes. */
  onSelectStep?: (id: string) => void;
}

/** `Ln 4, Col 12` — one space-free readout so the bar does not reflow as the
 *  numbers grow. Exported for the test that pins the 1-based counting. */
export function caretLabel(caret: CodeCaret): string {
  return `Ln ${caret.line}, Col ${caret.col}`;
}

export function CodePane({
  language,
  value,
  onChange,
  onRun,
  running,
  runDisabled,
  runButtonRef,
  readOnly,
  placeholder,
  lastRun,
  onOpenWorkspace,
  data,
  catalog,
  flowId,
  onIndirectInsert,
  onWantData,
  overlayHost,
  onInsertDockOpenChange,
  label,
  required,
  onGenerate,
  onLanguageChange,
  onSelectStep,
}: CodePaneProps) {
  const { height, resizing, startResize, reset } = useCodeHeight();
  // Wrap is per surface and per session, not a stored preference: it is a thing
  // you turn on to read one long line and turn off again, and remembering it
  // would hand the next step an editor whose line numbers no longer line up
  // with its traceback for reasons nobody could see.
  const [wrap, setWrap] = useState(false);
  // Design spec §B3 rule 5: chips are on everywhere by default; this is the
  // same per-surface-per-session toggle as `wrap`, not a stored preference.
  const [chips, setChips] = useState(true);
  const [caret, setCaret] = useState<CodeCaret>({ line: 1, col: 1 });
  const [references, setReferences] = useState<readonly ReferenceChip[]>([]);
  const editor = useRef<CodeEditorHandle | null>(null);

  const insert = (text: string) => editor.current?.insertAtCursor(text);
  const strategy = codeInsertStrategy();
  const chipContext = useMemo(
    () => chipContextFromCatalog(catalog, data?.args),
    [catalog, data?.args],
  );
  const uses = useMemo(() => computeUses(references), [references]);

  // Design spec §C: the drop side of drag-and-drop. `CodeEditor` resolved the
  // drop point already (`view.posAtCoords`) and hands back the raw
  // `stepId::fieldId` key — resolving it against the catalogue and spelling
  // the text through `commitField` is what keeps this identical to a tap or
  // an `⏎` on the same field, including the D-CN1 side effect for an
  // indirect pick.
  const onFieldDrop = ({ key, pos }: { key: string; pos: number }) => {
    if (!catalog) return;
    const resolved = resolveFieldDragKey(catalog, key);
    if (!resolved) return;
    const result = commitField(resolved.step, resolved.field, strategy);
    if (!result) return;
    editor.current?.insertAt(pos, result.text);
    if (result.sideEffect) {
      onIndirectInsert?.({ field: resolved.field, step: resolved.step, sideEffect: result.sideEffect });
    }
  };

  return (
    <div className="flex flex-col gap-1.5">
      {(label || onGenerate || catalog || onLanguageChange || onRun) && (
        // `flex-wrap`: at the inspector's narrow end (360px) four controls —
        // the label, the language toggle, Generate and Insert data — do not
        // fit one row without clipping. The trailing `ml-auto` group (Generate
        // + Insert data) is what wraps, staying right-aligned on its own line
        // rather than the row simply running past the card's edge.
        <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-1">

          {label && (
            <Label>
              {label}
              {required && <span className="ml-0.5 text-danger-ink">*</span>}
            </Label>
          )}
          {/* Design spec §B2: the language toggle sits in this same header
           *  row, right after the label — not as its own full-width field
           *  below the editor, which is where it rendered before this and
           *  read as an unrelated setting rather than what the editor above
           *  it is written in. */}
          {onLanguageChange && (
            <Select
              value={language}
              onValueChange={(next) => onLanguageChange(next === 'javascript' ? 'javascript' : 'python')}
            >
              <SelectTrigger
                aria-label="Language"
                className="h-auto w-auto shrink-0 gap-1 rounded-sm border-line-2 px-2 py-1 text-xs font-semibold"
              >
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="python">Python</SelectItem>
                <SelectItem value="javascript">JavaScript</SelectItem>
              </SelectContent>
            </Select>
          )}
          <span className="ml-auto flex shrink-0 items-center gap-1">
            {onGenerate && (
              <button
                type="button"
                onClick={onGenerate}
                className="touch-target flex items-center gap-1 rounded-sm px-1.5 py-[3px] text-sm font-semibold text-brand-ink hover:bg-brand-soft"
              >
                ✦ Generate with AI
                <span className="rounded-sm bg-brand-soft px-1 text-xs font-bold tracking-wide uppercase">
                  Beta
                </span>
              </button>
            )}
            {catalog && (
              <InsertPicker
                flowId={flowId ?? ''}
                catalog={catalog}
                strategy={strategy}
                onInsert={insert}
                onIndirectInsert={onIndirectInsert}
                onWantData={onWantData}
                onReturnFocus={() => editor.current?.focus()}
                // Design spec §A3: the Code step is one of the two dock
                // callers. `overlayHost` gates whether that opt-in actually
                // reaches a `dock` frame or degrades to `popover` — see
                // `InsertPickerProps.overlayHost`'s own comment.
                wantsDock
                overlayHost={overlayHost}
                onDockOpenChange={onInsertDockOpenChange}
              />
            )}
            {onRun && (
              <Button
                ref={runButtonRef}
                variant="run"
                size="sm"
                icon={<Play className="size-3" aria-hidden />}
                onClick={onRun}
                disabled={running || runDisabled}
                title={runDisabled ? 'Save this workflow first' : 'Run this step’s code (Cmd/Ctrl-Enter)'}
              >
                {running ? 'Running…' : 'Run code'}
              </Button>
            )}
          </span>
        </div>
      )}
      <div style={{ height }} className={cn(!resizing && 'transition-[height] duration-short ease-standard')}>
        <CodeEditor
          className="h-full"
          language={language}
          value={value}
          onChange={onChange}
          onRun={onRun}
          readOnly={readOnly}
          placeholder={placeholder}
          wrap={wrap}
          onCaret={setCaret}
          completion={data}
          chips={chips}
          chipContext={chipContext}
          onReferences={setReferences}
          onFieldDrop={onFieldDrop}
          // The mock's Code card is one continuous box — a hairline between
          // its header/editor/status-bar rows, never a second border nested
          // inside the card's own. `StepCard` already draws the outer frame.
          bordered={false}
          handleRef={editor}
        />
      </div>

      {/* The grip. 5px of hit area over the editor's own bottom edge — the run
          drawer's argument, unchanged: a 1px drag target is a target you miss.
          Double-click resets, which is the universal splitter gesture and the
          cheapest way out of a drag gone wrong. */}
      <div
        role="separator"
        aria-orientation="horizontal"
        aria-label="Resize the code editor"
        title="Drag to resize · double-click to reset"
        onPointerDown={startResize}
        onDoubleClick={reset}
        className={cn(
          '-mt-[3px] h-[7px] shrink-0 cursor-row-resize',
          'before:mx-auto before:mt-[3px] before:block before:h-[3px] before:w-8 before:rounded-full before:bg-line-2',
          'hover:before:bg-ink-3',
        )}
      />

      {data && <CodeArgs data={data} onInsert={insert} />}

      {/* The status bar. Everything on it answers a question you have *while*
          looking at the editor, which is why it is under the editor and not in
          the card header. A hairline above it, matching the mock's own — the
          editor itself draws no border (`bordered={false}` above), so this is
          what still tells the reader "the editor ended, this is new". Language
          doesn't repeat here: the header's own select (§B2) is now the one
          place it's said. */}
      <div className="flex items-center gap-2 border-t border-line px-0.5 pt-1.5 text-xs text-ink-3">
        <span className="shrink-0 font-mono tabular-nums" data-testid="code-caret">
          {caretLabel(caret)}
        </span>
        {/* Design spec §B4: what this step's code depends on, in the same
         *  breath as where the caret is — the answer today requires reading
         *  the code. Takes the flexible middle slot `lastRun` used to have
         *  alone; `lastRun` still shows when there is nothing to report,
         *  rather than the two fighting for one line. */}
        <span className="min-w-0 flex-1 truncate" data-testid="code-uses">
          {uses.length > 0 ? (
            <UsesLine steps={uses} onSelectStep={onSelectStep} />
          ) : lastRun ? (
            <span title={lastRun}>{lastRun}</span>
          ) : null}
        </span>
        <span className={cn('flex shrink-0 items-center gap-0.5', !lastRun && uses.length === 0 && 'ml-auto')}>
          <button
            type="button"
            onClick={() => setWrap((current) => !current)}
            aria-pressed={wrap}
            title={wrap ? 'Turn off soft wrap' : 'Soft-wrap long lines'}
            className={cn(
              'touch-target rounded-sm p-1 hover:bg-hover',
              wrap ? 'text-brand-ink' : 'text-ink-3',
            )}
          >
            <WrapText className="size-3.5" aria-hidden />
            <span className="sr-only">Soft wrap</span>
          </button>
          <button
            type="button"
            onClick={() => setChips((current) => !current)}
            aria-pressed={chips}
            title={chips ? 'Show the literal accessor text' : 'Show reference chips'}
            className={cn(
              'touch-target rounded-sm p-1 hover:bg-hover',
              chips ? 'text-brand-ink' : 'text-ink-3',
            )}
          >
            <Braces className="size-3.5" aria-hidden />
            <span className="sr-only">Reference chips</span>
          </button>
          {onOpenWorkspace && (
            <button
              type="button"
              onClick={onOpenWorkspace}
              title="Open the code workspace (⌘E)"
              className="touch-target rounded-sm p-1 text-ink-3 hover:bg-hover hover:text-ink-2"
            >
              <Maximize2 className="size-3.5" aria-hidden />
              <span className="sr-only">Open the code workspace</span>
            </button>
          )}
        </span>
      </div>
    </div>
  );
}
