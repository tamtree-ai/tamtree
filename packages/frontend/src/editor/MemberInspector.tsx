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
 *
 * ## CF3.1: it is the step panel's twin now
 *
 * It used to be a bare scrolling column — no frame, no identity band, its one
 * verb ("Remove member") a ghost button at the bottom of the scroll. A step's
 * panel beside it is a card with a washed header naming what you are looking
 * at and a sticky footer holding the verbs. Two inspectors of two objects on
 * one canvas, drawn as two different kinds of thing.
 *
 * So this is `StepPanelShell` + `PanelIdentityBand` + a sticky footer, floating
 * in its track on the same `FLOAT_INSET_PX` gutter the step panel's card keeps
 * — which is exactly what `RIGHT_DOCK_TRACK` being `--inspector-w` was for
 * (2026-08-16 / D-CF7: the track is the *form's* width plus that gutter on both
 * sides). What differs from a step's panel is content and only content: a
 * member has no run of its own to chip, and no id other steps reference, so its
 * name is a field in the body rather than an editable title.
 */

import { useQuery } from '@tanstack/react-query';
import { MessagesSquare, Plus, Trash2, X } from 'lucide-react';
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
import { FLOAT_INSET_CLASS } from './inspector-layout';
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
import { PanelIdentityBand } from './panel-identity';
import { StepPanelShell } from './StepPanelShell';
import { KIND_TILE } from './tiles';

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
  /** CF3.2 — **Test this member**. Focuses the crew's docked test chat and
   *  names this member in its placeholder. Absent on a canvas with no crew
   *  chat to focus, and the footer then carries no test verb rather than a
   *  dead one. */
  onTest?: () => void;
  /** Give the track back. Unlike the step panel's close, which keeps the step
   *  selected because the panel *floats* over the canvas and a lit tile reopens
   *  it, this one deselects: the member panel holds a real grid column, so
   *  closing it and deselecting the member are the same act. */
  onClose?: () => void;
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

/** The member's canvas tile, so the panel's band is the colour of the thing
 *  that was clicked — `MemberNode` draws from this same entry. */
const MEMBER_TILE = KIND_TILE.ai_sub;

/** What a crew member *is*, in the header's subtitle slot — the step panel's
 *  `display_name · description`, for an object that has no manifest to read
 *  either from. It was a two-line block at the top of the body until CF3.1,
 *  where it was the first thing scrolled away by a member with three tools. */
const MEMBER_SUBTITLE = 'Crew member · a delegate the lead can hand work to';

export function MemberInspector({
  member,
  onInput,
  onChange,
  onCommit,
  onCommitPatch,
  onRemove,
  onTest,
  onClose,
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

  const name = str(record.name) || 'Unnamed member';

  return (
    /* The card floats in its track on the one gutter every floating thing in
       the editor keeps — `RIGHT_DOCK_TRACK` is `--inspector-w`, which is the
       form's width *plus* this inset on both sides, so the form inside lands at
       exactly the width the step panel's does.

       `min-w-0` / `min-h-0` for the reason the agent config drawer carries
       them: a grid item defaults to `min-width:auto` and will not shrink under
       its content, so a panel in a track narrower than its widest row overflows
       the `overflow-hidden` editor instead of scrolling itself. */
    <div className={cn('flex h-full min-h-0 min-w-0 flex-col', FLOAT_INSET_CLASS)}>
      <StepPanelShell>
        <PanelIdentityBand
          tile={MEMBER_TILE}
          icon={
            <span className="text-xl leading-none" aria-hidden>
              {MEMBER_TILE.glyph}
            </span>
          }
          /* Plain text, not `StepName`. A member's name is a label, not an id
             another step references, so it is edited where it is *read* — the
             Name field a few rows down — and an editable title here would be a
             second, competing copy of one field. */
          title={
            <span className="block truncate text-base font-extrabold text-ink" title={name}>
              {name}
            </span>
          }
          subtitle={
            <p className="truncate text-xs text-ink-3" title={MEMBER_SUBTITLE}>
              {MEMBER_SUBTITLE}
            </p>
          }
          aside={
            onClose && (
              <Button
                variant="icon"
                onClick={onClose}
                aria-label="Close the member panel"
                className="size-[30px] shrink-0 rounded-btn pointer-coarse:size-11"
                icon={<X className="size-[19px]" aria-hidden />}
              />
            )
          }
        />

        {readOnly && (
          <p className="border-b border-line bg-surface-2 px-4 py-2 text-sm text-ink-3">
            The Composer is editing this flow — your changes are paused.
          </p>
        )}
        <div
          inert={readOnly || undefined}
          className={cn(
            'flex w-full flex-1 flex-col gap-4 overflow-y-auto p-4',
            readOnly && 'opacity-60',
          )}
        >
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
        </div>

        {/* C5's rhythm, for a member: the verb pinned at the foot where a primary
            action belongs, so it is reachable without scrolling past however many
            tools this member is carrying. `run` is the variant the step panel's
            own one-per-panel action beside a delete uses — outlined brand ink,
            not a filled primary, because the filled one on this screen is Publish.

            The remove confirm takes the whole strip rather than opening a dialog:
            it is a question about the thing the panel is already showing, and the
            answer is two buttons. */}
        <footer className="flex shrink-0 flex-col gap-2 border-t border-line bg-surface px-3 py-2.5">
          {confirming ? (
            <>
              <p className="text-sm text-ink-2">Remove this member from the crew?</p>
              <div className="flex items-center gap-2">
                <Button
                  variant="danger"
                  onClick={onRemove}
                  disabled={readOnly}
                  className="h-[38px] flex-1 rounded-md pointer-coarse:h-11"
                >
                  Remove member
                </Button>
                <Button
                  variant="secondary"
                  onClick={() => setConfirming(false)}
                  className="h-[38px] rounded-md pointer-coarse:h-11"
                >
                  Cancel
                </Button>
              </div>
            </>
          ) : (
            <div className="flex items-center gap-2">
              {onTest && (
                <Button
                  variant="run"
                  icon={<MessagesSquare className="size-3.5" aria-hidden />}
                  onClick={onTest}
                  disabled={readOnly}
                  /* Deferred #3 (D4), said out loud rather than implied. A crew
                     runs as a conversation, so there is no server route that
                     exercises one member on its own; this opens the crew's test
                     chat with the member named in it. A button that claimed to
                     run one agent and quietly ran the whole crew would be the
                     worse half of that trade. */
                  title={`Opens the crew's test chat with ${name} named in it. A crew runs as one conversation, so a member can't yet be tested on its own.`}
                  className="h-[38px] flex-1 rounded-md pointer-coarse:h-11"
                >
                  Test this member
                </Button>
              )}
              <Button
                variant="danger"
                onClick={() => setConfirming(true)}
                disabled={readOnly}
                aria-label="Remove member"
                title="Remove member"
                className="size-[38px] shrink-0 rounded-md px-0 pointer-coarse:size-11"
                icon={<Trash2 className="size-[18px]" aria-hidden />}
              />
            </div>
          )}
        </footer>
      </StepPanelShell>
    </div>
  );
}
