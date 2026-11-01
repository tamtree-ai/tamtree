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
 *
 * ## CF6: it speaks the agent editor's language, and tells the truth about
 * inheritance
 *
 * The body was a flat stack of eight micro-labels — Based on, Name,
 * Description, Instructions, Model, Tools, Skills, Persona, Policies — with a
 * raw checkbox column for two of them. The panel that edits the *lead* on this
 * same canvas (`AgentConfigDrawer` → `AgentConfigSections`) had long since
 * become titled cards with an icon, one plain sentence of explanation, and
 * `PickerDialog` behind an "Add" button. Two editors of two agents on one
 * canvas, in two dialects.
 *
 * This adopts the drawer's dialect verbatim — `Section density="compact"`, the
 * same headings ("Tools", "Skills", "Voice & rules"), the same explainer copy
 * where it applies, `AttachmentRow` + `PickerDialog` in place of the checkbox
 * columns. Nothing here is new drawing; the member panel simply stopped being
 * the one surface that hand-rolled its own.
 *
 * The other half is not cosmetic. A member with a base agent **inherits**
 * instructions, model, tools, skills and persona from it, field by field, on
 * key presence (`_resolve_member_agents`) — and the panel used to describe that
 * runtime in words that were, in two places, simply false: a persona dropdown
 * reading "No persona" for a member that speaks in its agent's voice, and
 * "Nothing attached" over a tools list the runtime fills from the agent. Every
 * section that can inherit now carries a state chip and, where it is the
 * member's own, a way to hand it back. `member-capabilities.ts` owns the
 * derivation and states each rule against the harness function it mirrors.
 *
 * What this panel deliberately did **not** take from the crew-panel design
 * (`changes/2026-08-22-crew-flow-ux/04-member-panel.md` has the full table):
 * a footer Save + dirty count (the editor is live-edit with one Publish), a
 * per-member colour picker (tile hue is derived from node kind), an inline
 * editable name in the header (CF3.1 decided that), an in-panel capability
 * strip and jump rail (`MemberReadthrough` already puts both on the canvas), a
 * Knowledge card (members have no knowledge field), and client-side skill tiles
 * (`PickerDialog` is this app's answer to the same problem, and it is
 * search-first).
 */

import { useQuery } from '@tanstack/react-query';
import {
  Blocks,
  BookOpen,
  Cpu,
  FileText,
  MessagesSquare,
  Mic2,
  Plus,
  ScrollText,
  Trash2,
  UserRound,
  Wrench,
  X,
} from 'lucide-react';
import { useEffect, useState } from 'react';

import { AttachmentRow } from '../components/attachments/AttachmentRow';
import {
  BUILTIN_TOOLS_FOOTNOTE,
  BuiltinToolRows,
} from '../components/attachments/BuiltinToolsSection';
import {
  buildAttachmentItems,
  itemLookup,
  pendingItem,
  policyItem,
  skillBadge,
  skillItem,
  toolItem,
  type AttachmentItem,
} from '../components/attachments/attachment-items';
import { catalogPickerAdapter } from '../components/attachments/catalog-picker';
import { PickerDialog, type PickerOption } from '../components/attachments/PickerDialog';
import { toolPickerAdapter } from '../components/attachments/tool-picker';
import { useAttachedTools } from '../components/attachments/useAttachedTools';
import { useAttachmentCatalogs } from '../components/attachments/useAttachmentCatalogs';
import {
  Badge,
  Button,
  IconChip,
  Label,
  Section,
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '../components/ui';
import {
  codeRunApprovalOf,
  memberBuiltinEntries,
  setBuiltinAutonomy,
  setCodeRunApproval,
  toggleBuiltinEntry,
} from '../lib/builtin-tools';
import { listTools } from '../lib/tools';
import { cn } from '../lib/utils';
import { AgentReferenceControl, useAgentName } from './AgentReferenceControl';
import { CONTROL_CLASS } from './controls';
import { focusMemberFacet, MEMBER_FACET_ANCHORS } from './inspector-focus';
import { FLOAT_INSET_CLASS } from './inspector-layout';
import type { MemberFacet } from './member-readthrough';
import {
  attachPoliciesPatch,
  attachSkillsPatch,
  attachToolsPatch,
  clearPersonaPatch,
  hasLegacyTools,
  hasUnreadableSkills,
  legacyToolIdsInCatalog,
  legacyToolsLostOnSwitch,
  memberAgentId,
  memberFacetOrigin,
  memberPersonaId,
  memberPolicyIds,
  memberSkillIds,
  memberToolIds,
  noSkillsPatch,
  noToolsPatch,
  resetFacetPatch,
  setAgentPatch,
  setPersonaPatch,
  switchToPickerTools,
  toggleSkillPatch,
  togglePolicyPatch,
  toggleToolPatch,
  type InheritableFacet,
  type MemberFacetOrigin,
} from './member-capabilities';
import type { MemberRecord, SyntheticMemberNode } from './members-projection';
import { ModelPickerControl } from './ModelPickerControl';
import { MemberIcon } from './node-icons';
import { PanelIdentityBand } from './panel-identity';
import { StepPanelShell } from './StepPanelShell';
import { MEMBER_TILE, PANEL_TILE_ICON_SIZE } from './tiles';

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
  /** Give the track back while keeping the member selected on the canvas — the
   *  same contract as the step panel's close. */
  onClose?: () => void;
  /** A capability tile was clicked on the canvas: scroll to that facet's control
   *  and flash it. The `nonce` is what makes a *repeat* click on the same tile
   *  re-focus — the facet alone would be an unchanged prop. */
  focusFacet?: { facet: MemberFacet; nonce: number } | null;
  /** Soft freeze (§20.3): a Composer turn is in flight, so hold the user's
   *  edits — the same treatment `ParamPanel` gives the node inspector. */
  readOnly?: boolean;
  /** In the member workbench (the drawer a member opens in, like a step's):
   *  the drawer gives the inset and its bar carries the ✕, and Test this
   *  member focuses the chat pane beside the form rather than the dock. */
  inWorkbench?: boolean;
}

/* Radix Select has no empty-string value, so both "nothing" answers need a
   sentinel — and there are two of them for a member, which is the whole CF6
   point in one control. `SAME_AS_BASE` leaves the key off and lets the agent
   supply the voice; `OWN_VOICE` writes the deliberate blank that stops it. */
const OWN_VOICE = '__none__';
const SAME_AS_BASE = '__base__';

/** Which picker is open, if any — one at a time, by the list it fills. */
type OpenPicker = 'tools' | 'skills' | 'policies' | null;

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

/** An inline text action — brand ink, underline on hover, no button chrome.
 *  For a decline/reset affordance that reads better as part of the sentence
 *  beside it than as a boxed control competing with Add/Remove for
 *  attention (the "Setup guide" link's treatment, `ExtensionConfigForm`). */
function TextAction({
  onClick,
  className,
  ariaLabel,
  children,
}: {
  onClick: () => void;
  className?: string;
  /** The tools/skills empty states share the visible label "give it none" —
   *  this disambiguates them for assistive tech and `getByRole` alike. */
  ariaLabel?: string;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={ariaLabel}
      className={cn('font-semibold text-brand hover:underline', className)}
    >
      {children}
    </button>
  );
}

/**
 * Where this section's value comes from, in two words. The design's chip, in
 * this system's `Badge` — a state label, caps, square radius, tone never the
 * only signal (TC-D9): the words carry it and the colour agrees.
 *
 * Brand ink for the member's own value is the design's own token logic and
 * happens to be right here for a second reason: on a crew canvas, brand is the
 * ink of the thing you edited, and these chips exist to answer "what did I
 * change in this crew?" at a glance. A member with no base agent gets no chip
 * at all — a state with one possible value is decoration.
 */
function InheritanceBadge({ origin }: { origin: MemberFacetOrigin }) {
  if (origin === 'standalone') return null;
  return origin === 'base' ? (
    <Badge tone="neutral">Same as base</Badge>
  ) : (
    <Badge tone="brand">Overridden here</Badge>
  );
}

/**
 * One card of the member's config — the lead's config drawer, at the member's
 * scale.
 *
 * `Section density="compact"` is used exactly as `AgentConfigSections` uses it,
 * with one departure: the explainer goes *under* the heading rather than into
 * `description`. Compact density renders `actions ?? description`, so a card
 * carrying a state chip would have to give up its teaching sentence to show it
 * — and the sentence is the half of the design's move that survives contact
 * with this codebase. Both fit when the sentence is a row of its own.
 */
function MemberSection({
  title,
  icon,
  hint,
  anchorId,
  origin,
  onReset,
  children,
}: {
  title: string;
  icon: React.ComponentProps<typeof Section>['icon'];
  hint: React.ReactNode;
  anchorId?: string;
  /** Omit for a card with nothing to inherit (Role — a member's name and
   *  description are its own however it was made). */
  origin?: MemberFacetOrigin;
  onReset?: () => void;
  children: React.ReactNode;
}) {
  return (
    <Section
      title={title}
      icon={icon}
      anchorId={anchorId}
      density="compact"
      actions={origin ? <InheritanceBadge origin={origin} /> : undefined}
    >
      <p className="-mt-2 mb-3 text-sm text-ink-3">{hint}</p>
      <div className="flex flex-col gap-3">{children}</div>
      {origin === 'own' && onReset && (
        <TextAction className="mt-2 self-start" onClick={onReset}>
          Reset to base agent
        </TextAction>
      )}
    </Section>
  );
}

/** The attached-rows body every capability card shares: how many, the add verb,
 *  then the rows or the one sentence that says what having none means. Lifted
 *  from `AttachmentSection`'s compact arm rather than imported from it, because
 *  a member's count line and empty state both have to vary by inheritance —
 *  three member-only props on a component the agent page also renders is the
 *  eleven-optional-props mistake `node-label.tsx` names. */
function Attached({
  items,
  summary,
  addLabel,
  onAdd,
  onRemove,
  icon,
  empty,
  children,
}: {
  items: AttachmentItem[];
  summary: React.ReactNode;
  addLabel: string;
  onAdd: () => void;
  onRemove?: (id: string) => void;
  icon?: (item: AttachmentItem) => React.ReactNode;
  /** Shown in place of the rows when there are none — never the word "none". */
  empty: React.ReactNode;
  /** Extra controls under the list, e.g. the refuse-the-inheritance button. */
  children?: React.ReactNode;
}) {
  return (
    <>
      <div className="flex items-center justify-between gap-3">
        <span className="text-sm text-ink-3">{summary}</span>
        <Button
          variant="ghost"
          size="sm"
          onClick={onAdd}
          icon={<Plus className="h-3.5 w-3.5" />}
        >
          {addLabel}
        </Button>
      </div>
      {items.length === 0 ? (
        <div className="text-sm text-ink-3">{empty}</div>
      ) : (
        <div className="flex flex-col">
          {items.map((item) => (
            <AttachmentRow key={item.id} item={item} icon={icon?.(item)} onRemove={onRemove} />
          ))}
        </div>
      )}
      {children}
    </>
  );
}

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
  inWorkbench = false,
}: MemberInspectorProps) {
  const record = member.member;
  const [confirming, setConfirming] = useState(false);
  const [switching, setSwitching] = useState(false);
  const { personas, policies, skills } = useAttachmentCatalogs();
  const [picking, setPicking] = useState<OpenPicker>(null);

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
  /* The agent's name is what every inherited-state sentence below is about, so
     it needs a stand-in for the moment before the lookup lands — "the base
     agent" is true, unlike a blank. */
  const baseLabel = basedOnName ?? 'the base agent';

  const legacyTools = hasLegacyTools(record);
  const unreadableSkills = hasUnreadableSkills(record);

  const origin = (facet: InheritableFacet) => memberFacetOrigin(record, facet);
  const commit = (patch: Partial<MemberRecord>) => onCommitPatch?.(patch);
  const reset = (facet: InheritableFacet) => () => commit(resetFacetPatch(facet));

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

  const builtinEntries = memberBuiltinEntries(record.builtin_tools);

  const skillIds = memberSkillIds(record);
  const skillRows = buildAttachmentItems(skillIds, itemLookup(skillItems.map(skillItem)));

  const mandatoryPolicies = policyItems.filter((policy) => policy.enforcement === 'mandatory');
  const advisoryPolicies = policyItems.filter((policy) => policy.enforcement !== 'mandatory');
  /* Advisory only, matching `AgentConfigSections`: a mandatory policy binds
     every member with no opt-out (P7.2) and is reported by the block below, so
     a removable row for one would offer a choice that does not exist. */
  const policyRows = buildAttachmentItems(
    memberPolicyIds(record).filter((id) => advisoryPolicies.some((policy) => policy.id === id)),
    itemLookup(advisoryPolicies.map(policyItem)),
  );

  const toolIcon = (item: AttachmentItem) => (
    <IconChip icon={Wrench} tone={item.badge?.tone ?? 'neutral'} size={30} />
  );
  const skillIcon = (item: AttachmentItem) => (
    <IconChip icon={BookOpen} tone={item.badge?.tone ?? 'neutral'} size={30} />
  );
  const policyIcon = () => <IconChip icon={ScrollText} tone="neutral" size={30} />;

  const skillOptions: PickerOption[] = skillItems.map((skill) => ({
    id: skill.skill_version_id,
    name: skill.name,
    detail: [`v${skill.version}`, skill.description || null].filter(Boolean).join(' · '),
    badge: skillBadge(skill),
    // IA4: only a clean scan can be attached; say so rather than hiding the row.
    disabledReason:
      skill.scan_status === 'clean'
        ? undefined
        : skill.scan_status === 'pending'
          ? 'Still being checked — try again shortly'
          : 'Quarantined — cannot be attached',
  }));

  const policyOptions: PickerOption[] = advisoryPolicies.map((policy) => ({
    id: policy.id,
    name: policy.name,
    detail: 'Optional guidance this member follows',
  }));

  const toolsOrigin = origin('tools');
  const skillsOrigin = origin('skills');
  const personaOrigin = origin('persona');
  const personaValue =
    personaOrigin === 'base' ? SAME_AS_BASE : (memberPersonaId(record) ?? OWN_VOICE);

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
    <div className={cn('flex h-full min-h-0 min-w-0 flex-col', !inWorkbench && FLOAT_INSET_CLASS)}>
      <StepPanelShell>
        <PanelIdentityBand
          tile={MEMBER_TILE}
          /* The same drawing the canvas tile carries (CF5), at the band's own
             icon size — the panel is supposed to be the tile you clicked,
             enlarged, and a different mark here breaks that. */
          icon={<MemberIcon size={PANEL_TILE_ICON_SIZE} />}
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
            onClose && !inWorkbench && (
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
            'flex w-full flex-1 flex-col gap-5 overflow-y-auto p-4',
            readOnly && 'opacity-60',
          )}
        >
          <MemberSection
            title="Role"
            icon={UserRound}
            hint="Who this member is in the crew."
          >
            <Field label="Based on">
              <AgentReferenceControl
                value={basedOnId ?? ''}
                label="Based on agent"
                onChange={(next) => commit(setAgentPatch(next ? String(next) : null))}
              />
              {basedOnId ? (
                <Note>
                  <span className="font-medium text-ink-2">Same as base</span> fields inherit from{' '}
                  <span className="font-medium text-ink-2">{baseLabel}</span>; edits apply only here.
                </Note>
              ) : (
                <Note>Optional — reuse a published agent, or configure below.</Note>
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
          </MemberSection>

          <MemberSection
            title="Instructions"
            icon={FileText}
            hint="The brief this member reads before every reply."
            origin={origin('instructions')}
            onReset={reset('instructions')}
          >
            <textarea
              rows={4}
              className={cn(CONTROL_CLASS, 'leading-relaxed')}
              value={str(record.instructions)}
              aria-label="Member instructions"
              placeholder={
                origin('instructions') === 'base'
                  ? `Reading ${baseLabel}'s brief — type to replace it in this crew`
                  : 'How this member should work'
              }
              onChange={(event) => onInput({ instructions: event.target.value })}
              onBlur={onCommit}
            />
            {origin('instructions') === 'base' && (
              <Note>Empty follows {baseLabel}'s brief; typing replaces it here.</Note>
            )}
          </MemberSection>

          <MemberSection
            title="Model"
            icon={Cpu}
            hint="Which model this member thinks with."
            anchorId={MEMBER_FACET_ANCHORS.model}
            origin={origin('model')}
            onReset={reset('model')}
          >
            <ModelPickerControl
              profileValue={record.model_profile}
              tierValue={record.model_tier}
              hasTier
              onChange={onChange}
            />
            {/* The trigger cannot say this for itself, and the reason is worth
                recording. With both keys absent the effective model is the base
                agent's — but `ModelChoiceSelect` has no "inherit" choice kind,
                so an empty pair decodes to the *Workspace default* option and
                that is what the trigger shows. Relabelling that option was
                tried and rejected: it is a real, separately choosable answer,
                and renaming it would leave a member with no way to ask for it.
                Teaching `ModelChoice` a fourth kind is the actual fix and it
                reaches `_resolve_route`'s encode/decode contract (invariant
                I4), which is more than this card is worth on its own. */}
            {origin('model') === 'base' && (
              <Note>Following {baseLabel}'s model. Picking one pins it here.</Note>
            )}
          </MemberSection>

          {/* CE7: a blank member's own built-ins. A member based on an agent
              inherits the agent's (`_AGENT_INHERITED_FIELDS`), edited there. */}
          {!basedOnId && (
            <MemberSection
              title="Built-in tools"
              icon={Blocks}
              hint="Ready to use, with nothing to connect."
            >
              <BuiltinToolRows
                enabled={builtinEntries.map((entry) => entry.id)}
                allowAutonomous={Object.fromEntries(
                  builtinEntries.map((entry) => [entry.id, entry.allow_autonomous]),
                )}
                disabled={readOnly}
                onToggle={(id) =>
                  commit({ builtin_tools: toggleBuiltinEntry(builtinEntries, id) })
                }
                onAllowAutonomous={(id, allowed) =>
                  commit({ builtin_tools: setBuiltinAutonomy(builtinEntries, id, allowed) })
                }
                codeRunApproval={codeRunApprovalOf(builtinEntries)}
                onCodeRunApproval={(approval) =>
                  commit({ builtin_tools: setCodeRunApproval(builtinEntries, approval) })
                }
              />
              <p className="text-xs text-ink-3">{BUILTIN_TOOLS_FOOTNOTE}</p>
            </MemberSection>
          )}

          <MemberSection
            title="Tools"
            icon={Wrench}
            hint="What this member is allowed to do."
            anchorId={MEMBER_FACET_ANCHORS.tools}
            origin={toolsOrigin}
            onReset={reset('tools')}
          >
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
                <div className="flex flex-col">
                  {toolRows.map((item) => (
                    <AttachmentRow key={item.id} item={item} icon={toolIcon(item)} />
                  ))}
                </div>
              </>
            ) : (
              <Attached
                items={toolRows}
                icon={toolIcon}
                addLabel="Add tool"
                onAdd={() => setPicking('tools')}
                onRemove={(id) => commit(toggleToolPatch(record, id))}
                summary={
                  toolRows.length > 0
                    ? `${toolRows.length} attached`
                    : toolsOrigin === 'base'
                      ? `From ${baseLabel}`
                      : 'Nothing attached'
                }
                /* The lie CF6 was opened to fix. `_resolve_member_tool_ids`
                   skips a member whose `tool_ids` is EMPTY, so an empty list
                   under a base agent does not mean "no tools" — it means the
                   agent's tools, unchanged. Saying "Nothing attached" there was
                   wrong about what the run would do. */
                empty={
                  toolsOrigin === 'base' ? (
                    <p>
                      Uses {baseLabel}'s tools until you add one, or{' '}
                      <TextAction
                        ariaLabel="Give this member no tools"
                        onClick={() => commit(noToolsPatch())}
                      >
                        give it none
                      </TextAction>
                      .
                    </p>
                  ) : (
                    <p>No tools attached.</p>
                  )
                }
              />
            )}
          </MemberSection>

          <MemberSection
            title="Skills"
            icon={BookOpen}
            hint="Written know-how it follows."
            anchorId={MEMBER_FACET_ANCHORS.skills}
            origin={skillsOrigin}
            onReset={reset('skills')}
          >
            {unreadableSkills ? (
              <>
                <Note>This member's skills are managed as JSON.</Note>
                <div className="flex flex-col">
                  {skillRows.map((item) => (
                    <AttachmentRow key={item.id} item={item} icon={skillIcon(item)} />
                  ))}
                </div>
              </>
            ) : (
              <Attached
                items={skillRows}
                icon={skillIcon}
                addLabel="Add skill"
                onAdd={() => setPicking('skills')}
                onRemove={(id) => commit(toggleSkillPatch(record, id))}
                summary={
                  skillRows.length > 0
                    ? `${skillRows.length} attached`
                    : skillsOrigin === 'base'
                      ? `From ${baseLabel}`
                      : 'Nothing attached'
                }
                empty={
                  skillsOrigin === 'base' ? (
                    <p>
                      Uses {baseLabel}'s skills until you add one, or{' '}
                      <TextAction
                        ariaLabel="Give this member no skills"
                        onClick={() => commit(noSkillsPatch())}
                      >
                        give it none
                      </TextAction>
                      .
                    </p>
                  ) : (
                    <p>No skills attached.</p>
                  )
                }
              />
            )}
          </MemberSection>

          <MemberSection
            title="Voice & rules"
            icon={Mic2}
            hint="How it sounds, and which rules apply."
            anchorId={MEMBER_FACET_ANCHORS.guardrails}
            origin={personaOrigin}
            onReset={reset('persona')}
          >
            <div
              id={MEMBER_FACET_ANCHORS.persona}
              className="flex scroll-mt-2 flex-col gap-1.5"
            >
              <Label>Persona — how it sounds</Label>
              <Select
                value={personaValue}
                onValueChange={(next) => {
                  if (next === SAME_AS_BASE) return commit(resetFacetPatch('persona'));
                  if (next === OWN_VOICE) return commit(clearPersonaPatch());
                  return commit(setPersonaPatch(next));
                }}
              >
                <SelectTrigger aria-label="Member persona">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {/* Offered only where it is true. `persona` is one of
                      `_AGENT_INHERITED_FIELDS`, so a member that names no
                      persona speaks in its agent's voice — which is what the
                      old "No persona" was silently describing. */}
                  {basedOnId && <SelectItem value={SAME_AS_BASE}>Same as {baseLabel}</SelectItem>}
                  <SelectItem value={OWN_VOICE}>Its own voice</SelectItem>
                  {personaItems.map((persona) => (
                    <SelectItem key={persona.id} value={persona.id}>
                      {persona.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            {mandatoryPolicies.length > 0 && (
              <div className="rounded-btn border border-line-2 bg-neutral-soft/40 p-3">
                <p className="mb-1.5 text-xs font-semibold tracking-wide text-ink-3 uppercase">
                  Always applied
                </p>
                <ul className="flex flex-col gap-1">
                  {mandatoryPolicies.map((policy) => (
                    <li key={policy.id} className="flex items-center gap-2 text-sm text-ink-2">
                      <Badge tone="danger">Mandatory</Badge>
                      <span>{policy.name}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <div className="flex flex-col gap-2">
              <Label>Optional policies</Label>
              <Attached
                items={policyRows}
                icon={policyIcon}
                addLabel="Add policy"
                onAdd={() => setPicking('policies')}
                onRemove={(id) => commit(togglePolicyPatch(record, id))}
                summary={
                  policyRows.length > 0 ? `${policyRows.length} attached` : 'Nothing attached'
                }
                empty={<p>No optional policies attached.</p>}
              />
              {/* Policies are the one facet that never overrides — see
                  `POLICIES_ARE_ADDITIVE`. `_merge_policies` concatenates the
                  crew's, the base agent's, the member's own and every mandatory
                  one, so this list is an addition to what already binds it and
                  must never be read as the whole set. */}
              <Note>
                Policies stack: the crew's{basedOnId ? `, ${baseLabel}'s,` : ''} and anything added
                here all apply.
              </Note>
            </div>
          </MemberSection>
        </div>

        <PickerDialog
          isOpen={picking === 'tools'}
          onClose={() => setPicking(null)}
          adapter={toolPickerAdapter()}
          attached={toolIds}
          onCommit={(picked: PickerOption[]) =>
            commit(attachToolsPatch(record, picked.map((option) => option.id)))
          }
          description="Search or browse approved tools."
        />
        <PickerDialog
          isOpen={picking === 'skills'}
          onClose={() => setPicking(null)}
          adapter={catalogPickerAdapter({ noun: 'skill', keyPrefix: 'skills', options: skillOptions })}
          attached={skillIds}
          onCommit={(picked: PickerOption[]) =>
            commit(attachSkillsPatch(record, picked.map((option) => option.id)))
          }
          description="Attaching pins this version; edits won’t apply until you re-attach."
        />
        <PickerDialog
          isOpen={picking === 'policies'}
          onClose={() => setPicking(null)}
          adapter={catalogPickerAdapter({
            noun: 'policy',
            plural: 'policies',
            keyPrefix: 'policies',
            options: policyOptions,
          })}
          attached={memberPolicyIds(record)}
          onCommit={(picked: PickerOption[]) =>
            commit(attachPoliciesPatch(record, picked.map((option) => option.id)))
          }
          title="Add policies"
          description="Optional guidance — mandatory policies aren’t listed here."
        />

        {/* C5's rhythm, for a member: the verb pinned at the foot where a primary
            action belongs, so it is reachable without scrolling past however many
            tools this member is carrying. `run` is the variant the step panel's
            own one-per-panel action beside a delete uses — outlined brand ink,
            not a filled primary, because the filled one on this screen is Publish.

            The remove confirm takes the whole strip rather than opening a dialog:
            it is a question about the thing the panel is already showing, and the
            answer is two buttons.

            CF6 kept this footer as it is. The design proposed **Save changes**
            with a dirty count beside it, which is right for the agent editor it
            was borrowed from and wrong here: the flow editor is live-edit with
            undo history and one Publish, so a per-panel save would be a second,
            competing save model on the same screen. */}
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
                  title={
                    inWorkbench
                      ? `Focuses the test chat beside this panel, with ${name} named in it.`
                      : `Opens the crew's test chat with ${name} named in it.`
                  }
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
