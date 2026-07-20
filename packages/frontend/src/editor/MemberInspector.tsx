/**
 * MemberInspector — the side-panel editor for a selected crew-member node
 * (Task 2.2). Edits map to a `params.members` entry on the lead Agent node via
 * the mutation helpers in `members-projection.ts`; this component is pure UI and
 * never touches the members array itself. Text fields update live and commit
 * one history entry on blur (mirroring `ParamPanel`'s text controls); the model
 * pick is a discrete commit.
 *
 * CW-MC 1.3: tools and skills are now real pickers over the workspace catalogs
 * (the same `AttachmentPicker` the agent detail page uses), not read-only chips
 * — equipping a member no longer means hand-editing JSON (G1). Each toggle is a
 * discrete commit, so it is one undo step.
 *
 * A member still carrying pre-CW-MC inline `tools` dicts is shown read-only with
 * a one-click, confirm-guarded switch to picker-managed ids. We do not migrate
 * silently: the flow JSON is the user's, and rewriting it under them on mere
 * selection is the surprise IC7 exists to prevent.
 */

import { useState } from 'react';

import { AttachmentPicker } from '../components/attachments/AttachmentPicker';
import { useAttachmentCatalogs } from '../components/attachments/useAttachmentCatalogs';
import { Button } from '../components/ui/button';
import { Label } from '../components/ui/label';
import { cn } from '../lib/utils';
import { CONTROL_CLASS } from './controls';
import {
  hasLegacyTools,
  hasUnreadableSkills,
  legacyToolIdsInCatalog,
  legacyToolsLostOnSwitch,
  memberSkillIds,
  memberToolIds,
  switchToPickerTools,
  toggleSkillPatch,
  toggleToolPatch,
} from './member-capabilities';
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
  /** Discrete patch commit (a picker toggle, the legacy switch) — one entry. */
  onCommitPatch?: (patch: Partial<MemberRecord>) => void;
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

function Note({ children }: { children: React.ReactNode }) {
  return <p className="text-[12px] text-ink-3">{children}</p>;
}

export function MemberInspector({
  member,
  onInput,
  onChange,
  onCommit,
  onCommitPatch,
  onRemove,
}: MemberInspectorProps) {
  const record = member.member;
  const [confirming, setConfirming] = useState(false);
  const [switching, setSwitching] = useState(false);
  const { skills, tools } = useAttachmentCatalogs();

  const toolItems = tools.data?.items ?? [];
  const skillItems = skills.data?.items ?? [];
  const catalogToolIds = toolItems.map((tool) => tool.id);

  const legacyTools = hasLegacyTools(record);
  const unreadableSkills = hasUnreadableSkills(record);
  /* A legacy member's picker is disabled but not blank — showing which catalog
     rows its dicts correspond to is what makes the switch's effect legible. */
  const selectedTools = legacyTools
    ? legacyToolIdsInCatalog(record, catalogToolIds)
    : memberToolIds(record);
  const droppedOnSwitch = legacyTools ? legacyToolsLostOnSwitch(record, catalogToolIds) : 0;

  const commit = (patch: Partial<MemberRecord>) => onCommitPatch?.(patch);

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
        <Label>Tools</Label>
        {legacyTools ? (
          <>
            <Note>This member's tools are managed as JSON.</Note>
            {switching ? (
              <div className="flex flex-col gap-2">
                <p className="text-[12.5px] text-ink-2">
                  Manage this member's tools with the picker?
                  {droppedOnSwitch > 0 &&
                    ` ${droppedOnSwitch} of them ${
                      droppedOnSwitch === 1 ? 'is' : 'are'
                    } no longer in your workspace and will be dropped.`}
                </p>
                <div className="flex gap-2">
                  <Button
                    size="sm"
                    onClick={() => {
                      commit(switchToPickerTools(record, catalogToolIds));
                      setSwitching(false);
                    }}
                  >
                    Switch
                  </Button>
                  <Button variant="ghost" size="sm" onClick={() => setSwitching(false)}>
                    Cancel
                  </Button>
                </div>
              </div>
            ) : (
              <Button variant="ghost" size="sm" onClick={() => setSwitching(true)}>
                Switch to picker-managed tools
              </Button>
            )}
          </>
        ) : null}
        <AttachmentPicker
          choices={toolItems.map((tool) => ({
            value: tool.id,
            label: tool.name,
            disabled: legacyTools,
          }))}
          selected={selectedTools}
          onToggle={(value) => commit(toggleToolPatch(record, value))}
          empty="No approved tools yet."
          getBadge={(choice) =>
            toolItems.find((tool) => tool.id === choice.value)?.side_effecting ? (
              <span className="rounded-full bg-warning-soft px-1.5 py-0.5 text-[10px] font-semibold text-warning-ink">
                Needs your approval
              </span>
            ) : null
          }
        />
      </div>

      <div className="flex flex-col gap-2">
        <Label>Skills</Label>
        {unreadableSkills && <Note>This member's skills are managed as JSON.</Note>}
        <AttachmentPicker
          choices={skillItems.map((skill) => ({
            value: skill.skill_version_id,
            label: `${skill.name} · v${skill.version}`,
            disabled: unreadableSkills || skill.scan_status !== 'clean',
            note:
              skill.scan_status === 'clean'
                ? undefined
                : skill.scan_status === 'pending'
                  ? 'still checking'
                  : 'quarantined',
          }))}
          selected={memberSkillIds(record)}
          onToggle={(value) => commit(toggleSkillPatch(record, value))}
          empty="No skills yet."
        />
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
