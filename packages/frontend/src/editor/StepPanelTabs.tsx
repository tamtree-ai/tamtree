import { Play, Settings2, SlidersHorizontal } from 'lucide-react';

import { cn } from '../lib/utils';

/** The three task-shaped tabs, in the order the work happens. */
export type StepPanelTabId = 'configure' | 'test' | 'advanced';

export const STEP_PANEL_TABS: {
  id: StepPanelTabId;
  label: string;
  icon: typeof Play;
}[] = [
  { id: 'configure', label: 'Configure', icon: SlidersHorizontal },
  { id: 'test', label: 'Test', icon: Play },
  { id: 'advanced', label: 'Advanced', icon: Settings2 },
];

function StepPanelTab({
  id,
  label,
  icon: Icon,
  active,
  onSelect,
}: {
  id: StepPanelTabId;
  label: string;
  icon: typeof Play;
  active: boolean;
  onSelect: () => void;
}) {
  return (
    <button
      type="button"
      role="tab"
      id={`step-tab-${id}`}
      aria-selected={active}
      aria-controls={`step-panel-${id}`}
      onClick={onSelect}
      className={cn(
        'touch-target -mb-px flex items-center gap-1.5 border-b-2 px-2.5 py-[11px] text-[13.5px] transition-colors duration-fast ease-standard',
        active
          ? 'border-brand font-extrabold text-brand-ink'
          : 'border-transparent font-bold text-ink-3 hover:border-line-2 hover:text-ink',
      )}
    >
      <Icon className="size-[15px]" aria-hidden />
      {label}
    </button>
  );
}

export interface StepPanelTabBarProps {
  activeTab: StepPanelTabId;
  onSelect: (tab: StepPanelTabId) => void;
  showAdvanced?: boolean;
}

/** Tab strip below the coloured header band. */
export function StepPanelTabBar({ activeTab, onSelect, showAdvanced = true }: StepPanelTabBarProps) {
  return (
    <div
      role="tablist"
      aria-label="Step panel sections"
      className="flex shrink-0 items-center gap-0.5 border-b border-line px-3.5"
    >
      {STEP_PANEL_TABS.filter((entry) => entry.id !== 'advanced' || showAdvanced).map((tab) => (
        <StepPanelTab
          key={tab.id}
          id={tab.id}
          label={tab.label}
          icon={tab.icon}
          active={activeTab === tab.id}
          onSelect={() => onSelect(tab.id)}
        />
      ))}
    </div>
  );
}
