/**
 * The four names a Code step's sandbox binds, said on the surface where the
 * code is written.
 *
 * **Why this one line is the highest-value change in the subproject.** Today the
 * only place the sandbox's vocabulary is written down is the node's manifest
 * description — a string that reaches the palette tooltip and nowhere near the
 * editor. So an author opens a blank Python box and guesses. `input` is the
 * commonest guess and it raises `NameError`; `$json` is the second and it does
 * too. Nothing on screen says otherwise until the step fails.
 *
 * **And the assign form is the half nobody can discover.** `items` is bound
 * twice over: read it to see what arrived, assign it to say what goes on. Code
 * that reads `items`, computes something and never assigns runs perfectly
 * cleanly and passes its input straight through unchanged — which does not look
 * like a bug, it looks like the step working. That is a failure mode you cannot
 * reach by experiment, so it has to be stated, and stated beside the read form
 * rather than in a different card.
 *
 * The chips are the sentence's nouns, so reading the line and using it are the
 * same gesture (`AccessorChip`).
 */

import { AccessorChip } from './AccessorChip';
import { ITEMS_ASSIGN, inputAccessor, itemAccessor, subscriptPath, variableAccessor } from './code-accessors';

export interface CodeBindingsProps {
  /** ⌥-click on a chip writes at the caret. Omitted by a caller with no editor
   *  handle, and then the chips copy only. */
  onInsert?: (text: string) => void;
}

export function CodeBindings({ onInsert }: CodeBindingsProps) {
  return (
    <p className="flex flex-wrap items-center gap-x-1 gap-y-1 text-xs leading-relaxed text-ink-3">
      <span>Your code reads</span>
      <AccessorChip code={itemAccessor(subscriptPath('field'))} onInsert={onInsert} />
      <AccessorChip code={inputAccessor('name')} onInsert={onInsert} />
      <AccessorChip code={variableAccessor('name')} onInsert={onInsert} />
      {/* The turn in the sentence, and the reason the line is one sentence and
          not two bullets: the same name is on both sides of it. */}
      <span>— and passes on whatever it assigns to</span>
      <AccessorChip code={ITEMS_ASSIGN} onInsert={onInsert} />
    </p>
  );
}
