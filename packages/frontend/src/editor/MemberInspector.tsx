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
 *
 * CW-MC 3.3: each facet's control group carries its `MEMBER_FACET_ANCHORS` id,
 * so clicking that facet's tile on the canvas strip scrolls here and flashes it
 * — the inline counterpart of the drawer's scroll-to-section.
 */

import { useQuery } from '@tanstack/react-query';
import { Plus } from 'lucide-react';
import { useEffect, useState } from 'react';

import { AttachmentPicker } from '../components/attachments/AttachmentPicker';
import { AttachmentRow } from '../components/attachments/AttachmentRow';
import {
  buildAttachmentItems,
  itemLookup,
  pendingItem,
  toolItem,
} from '../components/attachments/attachment-items';
import { PickerDialog, type PickerOption } from '../components/attachments/PickerDialog';
import { toolPickerAdapter } from '../components/attachments/tool-picker';
import { useAttachedTools } from '../components/attachments/useAttachedTools';
import { useAttachmentCatalogs } from '../components/attachments/useAttachmentCatalogs';
import { Button, Label, Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../components/ui';
import { listTools } from '../lib/tools';
import { cn } from '../lib/utils';
import { AgentReferenceControl, useAgentName } from './AgentReferenceControl';
import { CONTROL_CLASS } from './controls';
import { focusMemberFacet, MEMBER_FACET_ANCHORS } from './inspector-focus';
import type { MemberFacet } from './member-readthrough';
import {
  attachToolsPatch,
  hasLegacyTools,
  hasUnreadableSkills,
  legacyToolIdsInCatalog,
  legacyToolsLostOnSwitch,
  memberAgentId,
  memberPersonaId,
  memberPolicyIds,
  memberSkillIds,
  memberToolIds,
  setAgentPatch,
  setPersonaPatch,
  switchToPickerTools,
  toggleSkillPatch,
  togglePolicyPatch,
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
  /** A capability tile was clicked on the canvas: scroll to that facet's control
   *  and flash it. The `nonce` is what makes a *repeat* click on the same tile
   *  re-focus — the facet alone would be an unchanged prop. */
  focusFacet?: { facet: MemberFacet; nonce: number } | null;
  /** Soft freeze (§20.3): a Composer turn is in flight, so hold the user's
   *  edits — the same treatment `ParamPanel` gives the node inspector. */
  readOnly?: boolean;
}

/** Radix Select has no empty-string value, so "none" needs a sentinel. */
const NO_PERSONA = '__none__';

function str(value: unknown): string {
  return typeof value === 'string' ? value : '';
}

/** A labelled control group. `anchor` is the facet id the canvas strip scrolls
 *  to — set it on every group a read-through tile can point at. */
function Field({
  label,
  anchor,
  children,
}: {
  label: string;
  anchor?: string;
  children: React.ReactNode;
}) {
  return (
    <div id={anchor} className="flex scroll-mt-2 flex-col gap-1.5">
      <Label>{label}</Label>
      {children}
    </div>
  );
}

function Note({ children }: { children: React.ReactNode }) {
  return <p className="text-sm text-ink-3">{children}</p>;
}

export function MemberInspector({
  member,
  onInput,
  onChange,
  onCommit,
  onCommitPatch,
  onRemove,
  focusFacet,
  readOnly,
}: MemberInspectorProps) {
  const record = member.member;
  const [confirming, setConfirming] = useState(false);
  const [switching, setSwitching] = useState(false);
  const { personas, policies, skills } = useAttachmentCatalogs();
  const [picking, setPicking] = useState(false);

  /* Keyed on the nonce alone: clicking the same tile twice must re-focus, and
     the facet is read fresh each time. Catalogs may still be loading, but the
     control groups render regardless, so there is nothing to wait for. */
  const focusNonce = focusFacet?.nonce;
  const focusTarget = focusFacet?.facet;
  useEffect(() => {
    if (focusNonce === undefined || !focusTarget) return;
    focusMemberFacet(focusTarget);
  }, [focusNonce, focusTarget]);

  const skillItems = skills.data?.items ?? [];
  const personaItems = personas.data?.items ?? [];
  const policyItems = policies.data?.items ?? [];
  const basedOnId = memberAgentId(record);
  const basedOnName = useAgentName(basedOnId);

  const legacyTools = hasLegacyTools(record);
  const unreadableSkills = hasUnreadableSkills(record);

  /* The whole workspace tool catalog, fetched ONLY for a legacy member: deciding
     which of its inline dicts survive the switch genuinely needs every valid id.
     Every other member reads its own attached ids instead — that is the D-AI3
     point, and at 618 tools the difference is 618 rows versus three. */
  const catalog = useQuery({
    queryKey: ['tools'],
    queryFn: () => listTools(),
    enabled: legacyTools,
  });
  const catalogToolIds = (catalog.data?.items ?? []).map((tool) => tool.id);
  /* A legacy member's rows are read-only but not blank — showing which catalog
     tools its dicts correspond to is what makes the switch's effect legible. */
  const toolIds = legacyTools ? legacyToolIdsInCatalog(record, catalogToolIds) : memberToolIds(record);
  const droppedOnSwitch = legacyTools ? legacyToolsLostOnSwitch(record, catalogToolIds) : 0;

  const { tools: attachedTools, resolved: toolsResolved } = useAttachedTools(toolIds);
  // Until the bulk-get lands, a row says "…", not "no longer exists".
  const toolRows = toolsResolved
    ? buildAttachmentItems(toolIds, itemLookup(attachedTools.map(toolItem)))
    : toolIds.map(pendingItem);

  const commit = (patch: Partial<MemberRecord>) => onCommitPatch?.(patch);

  return (
    <div
      inert={readOnly || undefined}
      /* `min-w-0` for the same reason the agent config drawer carries it: a
         grid item defaults to `min-width:auto` and will not shrink under its
         content, so a panel in a track narrower than its widest row overflows
         the `overflow-hidden` editor instead of scrolling itself. */
      className={cn(
        'flex min-h-0 min-w-0 flex-col gap-4 overflow-y-auto p-4',
        readOnly && 'opacity-60',
      )}
    >
      {readOnly && (
        <p className="-mx-4 -mt-4 border-b border-line bg-surface-2 px-4 py-2 text-sm text-ink-3">
          The Composer is editing this flow — your changes are paused.
        </p>
      )}
      <div>
        <div className="text-sm font-[650] text-ink">Crew member</div>
        <p className="mt-0.5 text-sm text-ink-3">
          A delegate subagent the lead can hand work to.
        </p>
      </div>

      <Field label="Based on">
        <AgentReferenceControl
          value={basedOnId ?? ''}
          label="Based on agent"
          onChange={(next) => commit(setAgentPatch(next ? String(next) : null))}
        />
        {basedOnId ? (
          <Note>
            Based on <span className="font-medium text-ink-2">{basedOnName ?? 'an agent'}</span> —
            changes here apply only in this crew.
          </Note>
        ) : (
          <Note>Optional. Reuse a published agent, or configure this member below.</Note>
        )}
      </Field>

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

      <Field label="Model" anchor={MEMBER_FACET_ANCHORS.model}>
        <ModelPickerControl
          profileValue={record.model_profile}
          tierValue={record.model_tier}
          hasTier
          onChange={onChange}
        />
      </Field>

      <div id={MEMBER_FACET_ANCHORS.tools} className="flex scroll-mt-2 flex-col gap-2">
        <Label>Tools</Label>
        {legacyTools ? (
          <>
            <Note>This member's tools are managed as JSON.</Note>
            {switching ? (
              <div className="flex flex-col gap-2">
                <p className="text-sm text-ink-2">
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
        {!legacyTools && (
          <div className="flex items-center justify-between gap-3">
            <span className="text-sm text-ink-3">
              {toolRows.length === 0 ? 'Nothing attached' : `${toolRows.length} attached`}
            </span>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setPicking(true)}
              icon={<Plus className="h-3.5 w-3.5" />}
            >
              Add tool
            </Button>
          </div>
        )}
        {toolRows.length === 0 ? (
          <p className="text-sm text-ink-3">
            No tools yet — this member can only read and write text.
          </p>
        ) : (
          <div className="flex flex-col">
            {toolRows.map((item) => (
              <AttachmentRow
                key={item.id}
                item={item}
                onRemove={
                  legacyTools ? undefined : (id) => commit(toggleToolPatch(record, id))
                }
              />
            ))}
          </div>
        )}
        <PickerDialog
          isOpen={picking}
          onClose={() => setPicking(false)}
          adapter={toolPickerAdapter()}
          attached={toolIds}
          onCommit={(picked: PickerOption[]) =>
            commit(attachToolsPatch(record, picked.map((option) => option.id)))
          }
          description="Only approved tools can be attached. Search, or browse by where they come from."
        />
      </div>

      <div id={MEMBER_FACET_ANCHORS.skills} className="flex scroll-mt-2 flex-col gap-2">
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

      <Field label="Persona" anchor={MEMBER_FACET_ANCHORS.persona}>
        <Select
          value={memberPersonaId(record) ?? NO_PERSONA}
          onValueChange={(next) =>
            commit(setPersonaPatch(next === NO_PERSONA ? null : next))
          }
        >
          <SelectTrigger aria-label="Member persona">
            <SelectValue placeholder="No persona" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={NO_PERSONA}>No persona</SelectItem>
            {personaItems.map((persona) => (
              <SelectItem key={persona.id} value={persona.id}>
                {persona.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </Field>

      <div id={MEMBER_FACET_ANCHORS.guardrails} className="flex scroll-mt-2 flex-col gap-2">
        <Label>Policies</Label>
        <AttachmentPicker
          choices={policyItems.map((policy) => ({
            value: policy.id,
            label: policy.name,
            note: policy.enforcement === 'mandatory' ? 'always applies' : undefined,
            // A mandatory policy binds every member with no opt-out (P7.2), so
            // offering a checkbox for it would be a lie.
            disabled: policy.enforcement === 'mandatory',
          }))}
          selected={memberPolicyIds(record)}
          onToggle={(value) => commit(togglePolicyPatch(record, value))}
          empty="No policies yet."
        />
        <Note>This member also follows the crew's policies.</Note>
      </div>

      <div className="mt-auto border-t border-line pt-4">
        {confirming ? (
          <div className="flex flex-col gap-2">
            <p className="text-sm text-ink-2">Remove this member from the crew?</p>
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
