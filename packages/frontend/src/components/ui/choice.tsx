import type { ReactNode } from 'react';

import { cn } from '../../lib/utils';

/* A radio rendered as a choosable panel.

   Used wherever the choice deserves a sentence of explanation, which for
   model, runtime and storage pickers is always: the option names alone
   ("Managed", "Bring your own") do not tell anyone which one they want. */
export interface ChoiceProps {
  checked: boolean;
  onSelect: () => void;
  name: ReactNode;
  description?: ReactNode;
  disabled?: boolean;
  /** Set by `RadioGroup` for roving focus; leave unset for a standalone Choice. */
  tabIndex?: number;
  className?: string;
}

export function Choice({
  checked,
  onSelect,
  name,
  description,
  disabled,
  tabIndex,
  className,
}: ChoiceProps) {
  return (
    <button
      type="button"
      role="radio"
      aria-checked={checked}
      disabled={disabled}
      tabIndex={tabIndex}
      onClick={onSelect}
      className={cn(
        'flex w-full gap-2.5 rounded-md border p-3 text-left transition-[border-color,background-color]',
        'focus-visible:outline-none focus-visible:shadow-[0_0_0_3px_var(--brand-ring)]',
        'disabled:cursor-not-allowed disabled:opacity-45',
        checked
          ? 'border-brand bg-brand-soft'
          : 'border-line-2 bg-surface hover:border-line-strong hover:bg-nested',
        className,
      )}
    >
      <span
        aria-hidden
        className={cn(
          'mt-0.5 size-4 shrink-0 rounded-full bg-surface',
          checked ? 'border-[5px] border-brand' : 'border border-line-strong',
        )}
      />
      <span className="min-w-0">
        <span className="block text-sm font-[560] text-ink">{name}</span>
        {description && (
          <span className="mt-0.5 block text-sm text-ink-2">{description}</span>
        )}
      </span>
    </button>
  );
}
