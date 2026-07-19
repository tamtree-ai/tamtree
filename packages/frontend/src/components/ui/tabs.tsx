/**
 * Tabs — underline-style tab switcher (P2.1b Phase 4). A simple state component,
 * not an overlay: the active tab is tracked internally (or controlled via
 * `onChange` + `defaultKey`).
 */

import { useState, type ReactNode } from 'react';

import { cn } from '../../lib/utils';

export interface TabItem {
  key: string;
  label: string;
  icon?: ReactNode;
  badge?: ReactNode;
  content: ReactNode;
}

export interface TabsProps {
  items: TabItem[];
  defaultKey?: string;
  onChange?: (key: string) => void;
}

export function Tabs({ items, defaultKey, onChange }: TabsProps) {
  const [active, setActive] = useState(defaultKey ?? items[0]?.key);

  function select(key: string) {
    setActive(key);
    onChange?.(key);
  }

  const activeItem = items.find((item) => item.key === active) ?? items[0];

  return (
    <div>
      <div className="flex gap-1 overflow-x-auto border-b border-hairline" role="tablist">
        {items.map((item) => {
          const isActive = item.key === activeItem?.key;
          return (
            <button
              key={item.key}
              type="button"
              role="tab"
              aria-selected={isActive}
              onClick={() => select(item.key)}
              className={cn(
                'relative flex items-center gap-2 px-5 py-3 text-[13px] font-medium whitespace-nowrap',
                'after:absolute after:inset-x-0 after:-bottom-px after:h-[2px] after:rounded-[1px]',
                isActive
                  ? 'text-brand font-semibold after:bg-brand'
                  : 'text-ink-3 hover:text-ink',
              )}
            >
              {item.icon}
              {item.label}
              {item.badge != null && (
                <span
                  className={cn(
                    'min-w-5 rounded-full px-1.5 text-center text-[11px] font-semibold',
                    isActive ? 'bg-brand-soft text-brand-ink' : 'bg-nested text-ink-3',
                  )}
                >
                  {item.badge}
                </span>
              )}
            </button>
          );
        })}
      </div>
      <div className="pt-5" role="tabpanel">
        {activeItem?.content}
      </div>
    </div>
  );
}
