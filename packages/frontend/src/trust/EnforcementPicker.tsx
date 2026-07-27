/**
 * The advisory/mandatory two-card picker, ported out of `PoliciesPage.tsx`
 * (T17) so the wizard's Write step (T17) and the old create drawer share one
 * implementation until T20 deletes the latter — same "port, don't duplicate"
 * call as T10's `ProtectionRow`/`OrphanRow`.
 */

import type { LucideIcon } from 'lucide-react';

import { ADVISORY_ICON, MANDATORY_ICON } from '../lib/icons';
import { cn } from '../lib/utils';
import type { PolicyEnforcement } from '../lib/policies';

export const ENFORCEMENT_CHOICES: {
  value: PolicyEnforcement;
  icon: LucideIcon;
  title: string;
  blurb: string;
  adminOnly: boolean;
}[] = [
  {
    value: 'advisory',
    icon: ADVISORY_ICON,
    title: 'Advisory',
    blurb: 'Guidance agents follow; teams can opt an agent out.',
    adminOnly: false,
  },
  {
    value: 'mandatory',
    icon: MANDATORY_ICON,
    title: 'Mandatory',
    blurb:
      'Applies to every agent, no opt-out; checked at publish and watched in production.',
    adminOnly: true,
  },
];

export function EnforcementPicker({
  value,
  onChange,
  canGovern,
}: {
  value: PolicyEnforcement;
  onChange: (value: PolicyEnforcement) => void;
  canGovern: boolean;
}) {
  return (
    <fieldset className="flex flex-col gap-1.5">
      <legend className="text-[12.5px] font-medium text-ink-2">Enforcement</legend>
      <div className="mt-1 grid gap-2 sm:grid-cols-2">
        {ENFORCEMENT_CHOICES.map((choice) => {
          const blocked = choice.adminOnly && !canGovern;
          const selected = value === choice.value;
          return (
            <button
              key={choice.value}
              type="button"
              aria-pressed={selected}
              disabled={blocked}
              title={blocked ? 'Only owners and admins can create a mandatory policy' : undefined}
              onClick={() => onChange(choice.value)}
              className={cn(
                'rounded-[10px] border p-3 text-left transition-colors',
                selected
                  ? 'border-brand bg-brand-soft'
                  : 'border-hairline-2 bg-surface hover:bg-hover',
                blocked && 'cursor-not-allowed opacity-55',
              )}
            >
              <span className="flex items-center gap-1.5 text-[13px] font-medium text-ink">
                <choice.icon aria-hidden size={15} strokeWidth={2} /> {choice.title}
              </span>
              <span className="mt-1 block text-[12px] text-ink-3">{choice.blurb}</span>
            </button>
          );
        })}
      </div>
      {!canGovern && (
        <p className="text-[12px] text-ink-3">
          Only owners and admins can set a policy as mandatory.
        </p>
      )}
    </fieldset>
  );
}
