/**
 * B2 — the Code card's variables picker.
 *
 * The `@` popup in `variable-completion.ts` is the fast path, and it has the
 * flaw every trigger character has: **you have to already know it exists.** An
 * author who has never typed `@` in this editor gets nothing, which is the
 * discoverability problem the whole subproject is about, moved one level down.
 *
 * So the picker is the visible half of the same feature. It sits in the status
 * bar under the editor, next to soft-wrap and the workspace button, and it
 * carries the affordance's own hint (`@`) on its title — the pattern every
 * editor uses to graduate people from clicking to typing.
 *
 * **It shows when the flow has no variables; the popup does not.** A popup that
 * opens to say "nothing here" teaches you to stop typing the character. A
 * button that says it, with a link to where variables are declared, teaches you
 * the feature exists and where to start — the same warn-don't-hide rule
 * `InsertDataMenu`'s own variables group follows, and for the same reason.
 */

import { Braces } from 'lucide-react';
import { useState } from 'react';

import { Popover, PopoverContent, PopoverTrigger } from '../../components/ui';
import { cn } from '../../lib/utils';
import type { VariableSpec } from '../types';

export interface VariablePickerProps {
  variables?: readonly VariableSpec[];
  /** Opens Flow settings, from the empty state. Without it the empty state
   *  still says what is missing — it just cannot offer the way there. */
  onEditVariables?: () => void;
  /** Insert this variable's accessor at the caret. The caller owns the
   *  accessor's spelling (`variableAccessor`), so the picker and the `@` popup
   *  cannot drift into writing two different forms of the same read. */
  onPick: (name: string) => void;
  className?: string;
}

export function VariablePicker({
  variables,
  onEditVariables,
  onPick,
  className,
}: VariablePickerProps) {
  const [open, setOpen] = useState(false);
  const specs = variables ?? [];

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <button
          type="button"
          title="Insert a flow variable — or type @ in the editor"
          className={cn(
            'touch-target rounded-sm p-1 text-ink-3 hover:bg-hover hover:text-ink-2',
            open && 'text-brand-ink',
            className,
          )}
        >
          <Braces className="size-3.5" aria-hidden />
          <span className="sr-only">Insert a flow variable</span>
        </button>
      </PopoverTrigger>
      <PopoverContent aria-label="Insert a flow variable">
        <div className="py-1">
          <div className="px-3 py-1">
            <p className="text-xs font-semibold tracking-[.06em] text-ink-3 uppercase">This run</p>
            {/* Names the binding, because the picker writes code rather than an
                expression: what lands in the editor is `variables[…]`, and an
                author who reads that word here recognises it there. */}
            <p className="text-xs text-ink-3">
              Values this flow remembers while it runs. Your code reads them as{' '}
              <code className="font-mono">variables</code>.
            </p>
          </div>
          {specs.length === 0 ? (
            <p className="px-3 py-1 text-sm text-ink-3">
              This flow has no variables.{' '}
              {onEditVariables && (
                <button
                  type="button"
                  onClick={() => {
                    setOpen(false);
                    onEditVariables();
                  }}
                  className="font-semibold text-brand-ink underline"
                >
                  Add one in Flow settings
                </button>
              )}
            </p>
          ) : (
            specs.map((spec) => (
              <button
                key={spec.name}
                type="button"
                onClick={() => {
                  setOpen(false);
                  onPick(spec.name);
                }}
                className="touch-row flex w-full flex-wrap items-baseline gap-x-2 px-3 py-[7px] text-left hover:bg-surface-2"
              >
                <span className="text-sm font-medium text-ink">{spec.name}</span>
                <span className="text-xs text-ink-3">{spec.type}</span>
                {/* `undefined` and a declared `null` are both "nothing yet",
                    and neither earns a word — the same rule the insert menu's
                    variables rows apply to the same value. */}
                {spec.default != null && (
                  <span className="ml-auto truncate font-mono text-xs text-ink-3">
                    {JSON.stringify(spec.default)}
                  </span>
                )}
                {spec.description && (
                  <span className="w-full truncate text-xs text-ink-3" title={spec.description}>
                    {spec.description}
                  </span>
                )}
              </button>
            ))
          )}
        </div>
      </PopoverContent>
    </Popover>
  );
}
