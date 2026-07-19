/**
 * Menu — dropdown menu (P2.1b Phase 4, D9) built on Radix DropdownMenu for
 * proper keyboard nav and focus management. Exports Menu (Root + Trigger),
 * MenuContent, MenuItem, MenuSeparator.
 */

import * as DropdownMenu from '@radix-ui/react-dropdown-menu';
import { type ComponentPropsWithoutRef, type ReactNode } from 'react';

import { cn } from '../../lib/utils';

export const Menu = DropdownMenu.Root;
export const MenuTrigger = DropdownMenu.Trigger;

export function MenuContent({
  className,
  align = 'end',
  sideOffset = 6,
  children,
  ...props
}: ComponentPropsWithoutRef<typeof DropdownMenu.Content>) {
  return (
    <DropdownMenu.Portal>
      <DropdownMenu.Content
        align={align}
        sideOffset={sideOffset}
        className={cn(
          'z-50 max-h-80 min-w-[180px] max-w-[22rem] overflow-y-auto rounded-[8px] border border-hairline-2 bg-popover py-1 shadow-card-lg',
          'data-[state=open]:animate-[fadeInDown_150ms_ease]',
          className,
        )}
        {...props}
      >
        {children}
      </DropdownMenu.Content>
    </DropdownMenu.Portal>
  );
}

export interface MenuItemProps
  extends Omit<ComponentPropsWithoutRef<typeof DropdownMenu.Item>, 'onSelect'> {
  icon?: ReactNode;
  danger?: boolean;
  onSelect?: (event: Event) => void;
}

export function MenuItem({
  className,
  icon,
  danger,
  disabled,
  children,
  ...props
}: MenuItemProps) {
  return (
    <DropdownMenu.Item
      disabled={disabled}
      className={cn(
        'flex w-full cursor-pointer items-center gap-3 px-4 py-2 text-[13px] font-medium text-ink outline-none',
        'data-[highlighted]:bg-hover',
        danger && 'text-critical-ink data-[highlighted]:bg-critical-soft',
        disabled && 'pointer-events-none opacity-50',
        className,
      )}
      {...props}
    >
      {icon && <span className={cn('shrink-0', !danger && 'text-ink-3')}>{icon}</span>}
      {children}
    </DropdownMenu.Item>
  );
}

export function MenuSeparator() {
  return <DropdownMenu.Separator className="my-1 h-px bg-hairline" />;
}
