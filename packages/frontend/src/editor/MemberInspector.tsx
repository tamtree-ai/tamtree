/**
 * MemberInspector — the side-panel editor for a selected crew-member node
 * (Task 2.2). Edits map to a `params.members` entry on the lead Agent node via
 * the mutation helpers in `members-projection.ts`; this component is pure UI and
 * never touches the members array itself. Text fields update live and commit
 * one history entry on blur (mirroring `ParamPanel`'s text controls); the model
 * pick is a discrete commit. Tools/skills are read-only chips in v1 — the full
 * per-member pickers arrive with CW3, and land into this panel for free.
 */

import { useState } from 'react';

import { Button } from '../components/ui/button';
import { Label } from '../components/ui/label';
import { cn } from '../lib/utils';
import { CONTROL_CLASS } from './controls';
import type { MemberRecord, SyntheticMemberNode } from './members-projection';
import { ModelPickerControl } from './ModelPickerControl';

export interface MemberInspectorProps {
  member: SyntheticMemberNode;
  /** Live (per-keystroke) text edit — updates the draft, no history entry. */
  onInput: (patch: Partial<MemberRecord>) => void;
  /** Discrete edit (model pick) — its own history entry. */
  onChange: (name: 'model_profile' | 'model_tier', value: string) => void;
  /** Blur-time commit for a text edit — exactly one history entry per edit. */
  onCommit: () => void;
  /** Remove this member (already confirmed by the caller's dialog). */
  onRemove: () => void;
}

function str(value: unknown): string {
  return typeof value === 'string' ? value : '';
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-1.5">
      <Label>{label}</Label>
      {children}
    </div>
  );
}

export function MemberInspector({
  member,
  onInput,
  onChange,
  onCommit,
  onRemove,
}: MemberInspectorProps) {
  const record = member.member;
  const [confirming, setConfirming] = useState(false);

  return (
    <div className="flex min-h-0 flex-col gap-4 overflow-y-auto p-4">
      <div>
        <div className="text-[13.5px] font-[650] text-ink">Crew member</div>
        <p className="mt-0.5 text-[12px] text-ink-3">
          A delegate subagent the lead can hand work to.
        </p>
      </div>

      <Field label="Name">
        <input
          className={CONTROL_CLASS}
          value={str(record.name)}
          aria-label="Member name"
          placeholder="e.g. Researcher"
          onChange={(event) => onInput({ name: event.target.value })}
          onBlur={onCommit}
        />
      </Field>

      <Field label="Description">
        <input
          className={CONTROL_CLASS}
          value={str(record.description)}
          aria-label="Member description"
          placeholder="What this member is for"
          onChange={(event) => onInput({ description: event.target.value })}
          onBlur={onCommit}
        />
      </Field>

      <Field label="Instructions">
        <textarea
          rows={4}
          className={cn(CONTROL_CLASS, 'leading-relaxed')}
          value={str(record.instructions)}
          aria-label="Member instructions"
          placeholder="How this member should work"
          onChange={(event) => onInput({ instructions: event.target.value })}
          onBlur={onCommit}
        />
      </Field>

      <Field label="Model">
        <ModelPickerControl
          profileValue={record.model_profile}
          tierValue={record.model_tier}
          hasTier
          onChange={onChange}
        />
      </Field>

      <div className="flex flex-col gap-2">
        <Label>Tools &amp; skills</Label>
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="rounded-full bg-neutral-soft px-2 py-0.5 text-[11px] font-semibold text-ink-2">
            {member.toolCount} {member.toolCount === 1 ? 'tool' : 'tools'}
          </span>
          <span className="rounded-full bg-neutral-soft px-2 py-0.5 text-[11px] font-semibold text-ink-2">
            {member.skillCount} {member.skillCount === 1 ? 'skill' : 'skills'}
          </span>
        </div>
        <p className="text-[12px] text-ink-3">
          Manage this member's tools and skills in the lead's{' '}
          <span className="font-medium text-ink-2">Advanced: edit as JSON</span>.
        </p>
      </div>

      <div className="mt-auto border-t border-hairline pt-4">
        {confirming ? (
          <div className="flex flex-col gap-2">
            <p className="text-[12.5px] text-ink-2">Remove this member from the crew?</p>
            <div className="flex gap-2">
              <Button variant="danger" size="sm" onClick={onRemove}>
                Remove member
              </Button>
              <Button variant="ghost" size="sm" onClick={() => setConfirming(false)}>
                Cancel
              </Button>
            </div>
          </div>
        ) : (
          <Button variant="ghost" size="sm" onClick={() => setConfirming(true)}>
            Remove member
          </Button>
        )}
      </div>
    </div>
  );
}
