/**
 * CodeEditor — the CN1 rich code editor for the Code node (`code` params).
 *
 * A controlled wrapper over CodeMirror 6: line numbers, active-line highlight,
 * bracket matching, 2-space indent, and `Cmd/Ctrl-F` search. It owns the
 * `EditorView` imperatively (React never re-renders the doc) and reconciles the
 * `value` / `language` / `readOnly` props into the view through compartments.
 *
 * Undo-batching (P10.22 contract): every doc edit fires `onChange` live, exactly
 * like the old textarea did; the single history entry is recorded by the
 * ParamPanel FieldRow's `onBlur` boundary (focusout bubbles out of the editor).
 *
 * Theme: no bundled CodeMirror theme CSS — the view theme and the syntax
 * highlight map reference tamtree design tokens (`--surface`, `--ink*`,
 * `--code-*`), so light/dark follow the panel chrome with no JS theme switch.
 */

import { autocompletion, closeBrackets } from '@codemirror/autocomplete';
import { history, historyKeymap, indentWithTab, standardKeymap } from '@codemirror/commands';
import { javascript } from '@codemirror/lang-javascript';
import { python } from '@codemirror/lang-python';
import {
  HighlightStyle,
  bracketMatching,
  indentUnit,
  syntaxHighlighting,
} from '@codemirror/language';
import { search, searchKeymap } from '@codemirror/search';
import { Compartment, EditorState } from '@codemirror/state';
import {
  EditorView,
  drawSelection,
  highlightActiveLine,
  highlightActiveLineGutter,
  keymap,
  lineNumbers,
  placeholder as placeholderExt,
} from '@codemirror/view';
import { tags as t } from '@lezer/highlight';
import { useEffect, useRef } from 'react';

export type CodeLanguage = 'python' | 'javascript';

interface CodeEditorProps {
  language: CodeLanguage;
  value: string;
  onChange: (value: string) => void;
  readOnly?: boolean;
  placeholder?: string;
  /** `Cmd/Ctrl-Enter` handler (T1.5 Run code); returns true when it handled it. */
  onRun?: () => void;
}

const languageExtension = (language: CodeLanguage) =>
  language === 'javascript' ? javascript() : python();

/** Token-mapped syntax colors — `var(--code-*)` keeps highlighting theme-aware
 *  without a second CodeMirror theme for dark mode. */
const highlightStyle = HighlightStyle.define([
  { tag: [t.keyword, t.operatorKeyword, t.modifier], color: 'var(--code-kw)' },
  { tag: [t.controlKeyword, t.moduleKeyword], color: 'var(--code-kw)' },
  { tag: [t.string, t.special(t.string), t.regexp], color: 'var(--code-str)' },
  { tag: [t.number, t.bool, t.null], color: 'var(--code-num)' },
  { tag: [t.lineComment, t.blockComment, t.comment], color: 'var(--code-com)', fontStyle: 'italic' },
  { tag: [t.function(t.variableName), t.function(t.propertyName)], color: 'var(--code-fn)' },
  { tag: [t.definitionKeyword], color: 'var(--code-kw)' },
  { tag: [t.className, t.typeName, t.namespace], color: 'var(--code-type)' },
  { tag: [t.propertyName, t.attributeName], color: 'var(--ink)' },
  { tag: [t.variableName, t.name], color: 'var(--ink)' },
  { tag: [t.operator, t.punctuation, t.separator, t.bracket], color: 'var(--ink-2)' },
  { tag: [t.invalid], color: 'var(--critical-ink)' },
]);

/** Editor chrome bound to tamtree tokens (surface / ink / brand / hairline). */
const theme = EditorView.theme({
  '&': {
    fontSize: '12.5px',
    backgroundColor: 'var(--surface)',
    color: 'var(--ink)',
    borderRadius: '8px',
    border: '1px solid var(--hairline-2)',
  },
  '&.cm-focused': {
    outline: '2px solid var(--brand)',
    outlineOffset: '1px',
  },
  '.cm-scroller': {
    fontFamily: 'ui-monospace, SFMono-Regular, Menlo, monospace',
    lineHeight: '1.6',
    maxHeight: '340px',
  },
  '.cm-content': { padding: '8px 0', caretColor: 'var(--ink)' },
  '.cm-gutters': {
    backgroundColor: 'var(--surface)',
    color: 'var(--ink-3)',
    border: 'none',
    borderRight: '1px solid var(--hairline)',
  },
  '.cm-activeLineGutter': { backgroundColor: 'var(--surface-2)', color: 'var(--ink-2)' },
  '.cm-activeLine': { backgroundColor: 'color-mix(in srgb, var(--surface-2) 55%, transparent)' },
  '.cm-cursor, .cm-dropCursor': { borderLeftColor: 'var(--ink)' },
  '&.cm-focused .cm-matchingBracket': {
    backgroundColor: 'var(--brand-soft)',
    outline: '1px solid var(--brand-soft-2)',
  },
  '.cm-selectionBackground, &.cm-focused .cm-selectionBackground, .cm-content ::selection': {
    backgroundColor: 'var(--brand-soft-2)',
  },
  '.cm-searchMatch': { backgroundColor: 'var(--brand-soft-2)' },
  '.cm-searchMatch.cm-searchMatch-selected': { backgroundColor: 'var(--brand-soft)' },
  '.cm-panels': { backgroundColor: 'var(--surface-2)', color: 'var(--ink)' },
  '.cm-panel input': {
    backgroundColor: 'var(--surface)',
    color: 'var(--ink)',
    border: '1px solid var(--hairline-2)',
  },
  '.cm-placeholder': { color: 'var(--ink-3)' },
});

export function CodeEditor({
  language,
  value,
  onChange,
  readOnly = false,
  placeholder,
  onRun,
}: CodeEditorProps) {
  const hostRef = useRef<HTMLDivElement | null>(null);
  const viewRef = useRef<EditorView | null>(null);
  const languageCompartment = useRef(new Compartment());
  const readOnlyCompartment = useRef(new Compartment());
  // Latest callbacks without recreating the editor when they change identity.
  const onChangeRef = useRef(onChange);
  const onRunRef = useRef(onRun);
  onChangeRef.current = onChange;
  onRunRef.current = onRun;

  // Create the view once; the mount effect runs a single time.
  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;
    const runKeymap = keymap.of([
      {
        key: 'Mod-Enter',
        run: () => {
          onRunRef.current?.();
          return true;
        },
      },
    ]);
    const state = EditorState.create({
      doc: value,
      extensions: [
        lineNumbers(),
        // The inspector panel is narrow: wrap instead of scrolling sideways,
        // so a long line is readable without losing the gutter.
        EditorView.lineWrapping,
        highlightActiveLine(),
        highlightActiveLineGutter(),
        history(),
        drawSelection(),
        bracketMatching(),
        closeBrackets(),
        autocompletion(),
        search({ top: true }),
        indentUnit.of('  '),
        EditorState.tabSize.of(2),
        languageCompartment.current.of(languageExtension(language)),
        readOnlyCompartment.current.of([
          EditorState.readOnly.of(readOnly),
          EditorView.editable.of(!readOnly),
        ]),
        syntaxHighlighting(highlightStyle),
        theme,
        placeholder ? placeholderExt(placeholder) : [],
        runKeymap,
        keymap.of([...standardKeymap, ...historyKeymap, ...searchKeymap, indentWithTab]),
        EditorView.updateListener.of((update) => {
          if (update.docChanged) onChangeRef.current(update.state.doc.toString());
        }),
      ],
    });
    const view = new EditorView({ state, parent: host });
    viewRef.current = view;
    return () => {
      view.destroy();
      viewRef.current = null;
    };
    // Mount-only: prop changes are reconciled by the effects below. (The mount
    // effect reads the initial props by design; later prop changes flow through
    // the dedicated value/language/readOnly effects.)
  }, []);

  // External value → editor: replace the doc only when it actually diverged
  // (guards the onChange → setState → value round-trip from looping).
  useEffect(() => {
    const view = viewRef.current;
    if (!view) return;
    const current = view.state.doc.toString();
    if (current !== value) {
      view.dispatch({ changes: { from: 0, to: current.length, insert: value } });
    }
  }, [value]);

  useEffect(() => {
    const view = viewRef.current;
    if (!view) return;
    view.dispatch({
      effects: languageCompartment.current.reconfigure(languageExtension(language)),
    });
  }, [language]);

  useEffect(() => {
    const view = viewRef.current;
    if (!view) return;
    view.dispatch({
      effects: readOnlyCompartment.current.reconfigure([
        EditorState.readOnly.of(readOnly),
        EditorView.editable.of(!readOnly),
      ]),
    });
  }, [readOnly]);

  return <div ref={hostRef} data-testid="code-editor" />;
}
