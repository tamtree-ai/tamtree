/**
 * The failing-line marker for `CodeEditor` — the row a Code step's code broke
 * on, painted in the danger tint with its gutter number to match.
 *
 * One static marker, so a `StateField` and two computed facets rather than
 * `@codemirror/lint`: a linting pipeline (sources, debounce, a diagnostics
 * panel) would be a new dependency for a single decoration.
 *
 * **D1 — the marker does not survive an edit.** The first doc change clears it.
 * Once the author types, line 12 may no longer be the line that broke, and a
 * marker that has silently drifted is the wrong-line failure this exists to
 * end. Moving the caret, scrolling or searching leave it alone — none of those
 * change what line 12 is.
 */

import {
  RangeSet,
  StateEffect,
  StateField,
  type EditorState,
  type Extension,
} from '@codemirror/state';
import { Decoration, EditorView, GutterMarker, gutterLineClass } from '@codemirror/view';

/** Set (a 1-based line) or clear (`null`) the marker. */
export const setErrorLine = StateEffect.define<number | null>();

/** The marked line, or `null`. */
export const errorLineField = StateField.define<number | null>({
  create: () => null,
  update(line, tr) {
    for (const effect of tr.effects) if (effect.is(setErrorLine)) return effect.value;
    return tr.docChanged ? null : line;
  },
});

/** The marked line's start, or `null` when there is none or it is past the end
 *  of the doc — a line the buffer no longer has renders nothing rather than
 *  throwing. */
function markedLineStart(state: EditorState): number | null {
  const line = state.field(errorLineField, false);
  if (line == null || line < 1 || line > state.doc.lines) return null;
  return state.doc.line(line).from;
}

const lineDecoration = Decoration.line({ class: 'cm-errorLine' });

class ErrorGutterMarker extends GutterMarker {
  elementClass = 'cm-errorLineGutter';
}
const gutterMarker = new ErrorGutterMarker();

const errorLineTheme = EditorView.baseTheme({
  // Two classes so the row beats `.cm-activeLine` when the caret sits on it —
  // the caret landing on the failing line is the most common case, since the
  // result pane's "line N" puts it there.
  '.cm-line.cm-errorLine': { backgroundColor: 'var(--danger-soft)' },
  '.cm-gutterElement.cm-errorLineGutter': {
    backgroundColor: 'var(--danger-soft)',
    color: 'var(--danger-ink)',
    fontWeight: '650',
  },
});

/** The marker, ready to drop into an `EditorState`'s extensions. */
export function errorLineExtension(): Extension {
  return [
    errorLineField,
    EditorView.decorations.compute([errorLineField, 'doc'], (state) => {
      const from = markedLineStart(state);
      return from == null ? Decoration.none : Decoration.set([lineDecoration.range(from)]);
    }),
    gutterLineClass.compute([errorLineField, 'doc'], (state) => {
      const from = markedLineStart(state);
      return from == null ? RangeSet.empty : RangeSet.of([gutterMarker.range(from)]);
    }),
    errorLineTheme,
  ];
}
