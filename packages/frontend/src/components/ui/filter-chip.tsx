/**
 * FilterChip / FilterChipGroup — the pill filters a listing toolbar uses
 * (task 6.1, L2). Two shapes on one pill class:
 *
 * - A plain toggle chip (`FilterChip` with no `options`) — one member of an
 *   exclusive row, e.g. "Any risk" / "Read-only" / "Needs approval".
 * - A dropdown chip (`FilterChip` with `options`) — e.g. "Model ▾" — opens
 *   the existing `Menu` to pick one value. No new popover implementation.
 *
 * `FilterChipGroup` renders a row of plain toggle chips sharing one selected
 * value — the common case (`ToolsPage`'s risk filter is the first consumer).
 */

import { ChevronDown } from 'lucide-react';

import { cn } from '../../lib/utils';
import { Menu, MenuContent, MenuItem, MenuTrigger } from './menu';

const CHIP_BASE =
  'inline-flex h-[30px] shrink-0 items-center gap-1 whitespace-nowrap rounded-full border px-3 text-[12.5px] font-medium transition-colors';

function chipTone(active: boolean) {
  return active
    ? 'border-brand-soft bg-brand-soft text-brand-ink'
    : 'border-hairline bg-surface text-ink-2 hover:text-ink';
}

export interface FilterChipOption {
  value: string;
  label: string;
}

export interface FilterChipProps {
  label: string;
  /** Plain toggle chip: whether it's the active member of its group. */
  active?: boolean;
  onClick?: () => void;
  /** Dropdown chip: choices shown in a `Menu`. */
  options?: FilterChipOption[];
  /** Dropdown chip: the currently selected option's value, if any. */
  selected?: string;
  onSelect?: (value: string) => void;
  className?: string;
}

export function FilterChip({
  label,
  active = false,
  onClick,
  options,
  selected,
  onSelect,
  className,
}: FilterChipProps) {
  if (options) {
    const isActive = selected !== undefined;
    return (
      <Menu>
        <MenuTrigger asChild>
          <button type="button" className={cn(CHIP_BASE, chipTone(isActive), className)}>
            {label}
            <ChevronDown size={13} strokeWidth={2.5} aria-hidden />
          </button>
        </MenuTrigger>
        <MenuContent align="start">
          {options.map((option) => (
            <MenuItem key={option.value} onSelect={() => onSelect?.(option.value)}>
              {option.label}
            </MenuItem>
          ))}
        </MenuContent>
      </Menu>
    );
  }
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className={cn(CHIP_BASE, chipTone(active), className)}
    >
      {label}
    </button>
  );
}

export interface FilterChipGroupProps<T extends string> {
  'aria-label': string;
  items: { value: T; label: string }[];
  value: T;
  onChange: (value: T) => void;
  className?: string;
}

export function FilterChipGroup<T extends string>({
  'aria-label': ariaLabel,
  items,
  value,
  onChange,
  className,
}: FilterChipGroupProps<T>) {
  return (
    <div aria-label={ariaLabel} className={cn('flex flex-wrap items-center gap-1.5', className)}>
      {items.map((item) => (
        <FilterChip
          key={item.value}
          label={item.label}
          active={value === item.value}
          onClick={() => onChange(item.value)}
        />
      ))}
    </div>
  );
}
