/**
 * AgentFacetCards — the cards that say what an agent *is* in this crew:
 * instructions, model, built-in tools, tools, skills, voice & rules. One
 * component for both the crew lead and a crew member (CE17).
 *
 * They were the member panel's alone (CF6), and the lead's panel had four
 * read-only chips and a pencil that left the editor. The two now share one
 * model and so one editor: a record of what this crew changes, read over a
 * base agent field by field. For a member the record is the member itself;
 * for the lead it is the lead node's `overrides` param (CE16). Both are read
 * by the same rules (`_inherit_from`, `_apply_lead_overrides`), and
 * `member-capabilities.ts` states those rules against the harness.
 *
 * Two things the member panel used to get wrong are fixed here, for both:
 *
 * - **What is inherited is shown, not described.** The base agent's brief,
 *   model, tools and skills are drawn as they are, read-only, under a card
 *   whose header says *Use base*.
 * - **Inheriting and overriding are one explicit choice per card.** Each
 *   card's header carries a *Use base | Override* switch. Override starts the
 *   crew's own value from the base agent's and only then shows the editor;
 *   Use base hands the field back. There is no way to edit a field by
 *   accident while it still follows the agent.
 * - **Editing starts from what is there.** Adding a tool under a base agent
 *   keeps the agent's tools and adds one; removing one removes that one. It
 *   used to replace the whole inherited set with the single tool added.
 *
 * Cards are `StepCard`s, so they draw exactly as the step panel's own cards
 * do at either scale — flat sections in the workbench drawer, framed cards in
 * the narrow inspector.
 */

import { useQuery } from '@tanstack/react-query';
import { Blocks, BookOpen, Cpu, FileText, Mic2, Plus, ScrollText, Wrench } from 'lucide-react';
import { useState } from 'react';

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
  SegmentedTabs,
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
  Textarea,
} from '../components/ui';
import { getAgent, type Agent } from '../lib/agents';
import {
  codeRunApprovalOf,
  memberBuiltinEntries,
  setBuiltinAutonomy,
  setCodeRunApproval,
  toggleBuiltinEntry,
} from '../lib/builtin-tools';
import { listTools } from '../lib/tools';
import { useAgentName } from './AgentReferenceControl';
import {
  attachPoliciesPatch,
  builtinsOrigin,
  clearPersonaPatch,
  facetOrigin,
  hasLegacyTools,
  hasUnreadableSkills,
  legacyToolIdsInCatalog,
  legacyToolsLostOnSwitch,
  memberPersonaId,
  memberPolicyIds,
  memberSkillIds,
  memberToolIds,
  noToolsPatch,
  resetFacetPatch,
  setPersonaPatch,
  switchToPickerTools,
  togglePolicyPatch,
  withoutSkillPatch,
  withoutToolPatch,
  withSkillsPatch,
  withToolsPatch,
  type InheritableFacet,
  type MemberFacetOrigin,
} from './member-capabilities';
import type { MemberRecord } from './members-projection';
import { ModelPickerControl } from './ModelPickerControl';
import { StepCard } from './steppanel/StepCard';

/* Radix Select has no empty-string value, so "no persona" needs a sentinel:
   `OWN_VOICE` writes the deliberate blank that stops the agent's voice. The
   other "nothing" — leave the key off and let the agent supply it — is the
   card's *Use base* side, not a choice in this list. */
const OWN_VOICE = '__none__';

/** Which picker is open, if any — one at a time, by the list it fills. */
type OpenPicker = 'tools' | 'skills' | 'policies' | null;

/** Scroll targets for the canvas's capability tiles. */
export interface FacetAnchors {
  model?: string;
  tools?: string;
  skills?: string;
  guardrails?: string;
  persona?: string;
}

function str(value: unknown): string {
  return typeof value === 'string' ? value : '';
}

export function Note({ children }: { children: React.ReactNode }) {
  return <p className="text-sm text-ink-3">{children}</p>;
}

/** The two sides of a card's switch, in the header's words. */
type FacetMode = 'base' | 'own';

const FACET_MODES = [
  { value: 'base', label: 'Use base' },
  { value: 'own', label: 'Override' },
] as const;

/**
 * One card: the step panel's `StepCard` with the *Use base | Override* switch
 * in its accessory slot. A record with no base agent gets no switch: a choice
 * with one possible answer is decoration.
 */
export function FacetCard({
  title,
  icon,
  hint,
  anchorId,
  origin,
  onUseBase,
  onOverride,
  disabled,
  children,
}: {
  title: string;
  icon: React.ComponentProps<typeof StepCard>['icon'];
  hint: React.ReactNode;
  anchorId?: string;
  /** Omit for a card with nothing to inherit (a member's Role). */
  origin?: MemberFacetOrigin;
  /** Hand the field back to the base agent. */
  onUseBase?: () => void;
  /** Make the field this crew's, starting from the base agent's value. */
  onOverride?: () => void;
  /** Read-only, or the base agent has not loaded yet (nothing to start from). */
  disabled?: boolean;
  children: React.ReactNode;
}) {
  const switchable = origin && origin !== 'standalone' && onUseBase && onOverride;
  return (
    <StepCard
      title={title}
      icon={icon}
      description={hint}
      id={anchorId}
      className="scroll-mt-2"
      accessory={
        switchable ? (
          <fieldset disabled={disabled} className="contents">
            <SegmentedTabs<FacetMode>
              size="sm"
              aria-label={`${title}: use the base agent's or override it`}
              value={origin === 'own' ? 'own' : 'base'}
              options={FACET_MODES}
              onChange={(mode) => {
                if (mode === (origin === 'own' ? 'own' : 'base')) return;
                if (mode === 'base') onUseBase();
                else onOverride();
              }}
            />
          </fieldset>
        ) : undefined
      }
    >
      {children}
    </StepCard>
  );
}

/** The attached-rows body the capability cards share: how many, the add verb,
 *  then the rows or the one sentence that says what having none means. */
function Attached({
  items,
  summary,
  addLabel,
  onAdd,
  onRemove,
  icon,
  empty,
}: {
  items: AttachmentItem[];
  summary: React.ReactNode;
  /** Omit both for a read-only list (one the base agent supplies). */
  addLabel?: string;
  onAdd?: () => void;
  onRemove?: (id: string) => void;
  icon?: (item: AttachmentItem) => React.ReactNode;
  /** Shown in place of the rows when there are none. */
  empty: React.ReactNode;
}) {
  return (
    <>
      <div className="flex items-center justify-between gap-3">
        <span className="text-sm text-ink-3">{summary}</span>
        {onAdd && (
          <Button variant="ghost" size="sm" onClick={onAdd} icon={<Plus className="h-3.5 w-3.5" />}>
            {addLabel}
          </Button>
        )}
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
    </>
  );
}

/** The model a base agent thinks with, in words. */
function baseModelLabel(agent: Agent | undefined): string {
  if (!agent) return '…';
  if (agent.model_profile_name) return agent.model_profile_name;
  if (agent.model_tier) return `the ${agent.model_tier} collection`;
  return 'the workspace default';
}

export interface AgentFacetCardsProps {
  /** What this crew changes: a member record, or the lead's `overrides`. */
  record: MemberRecord;
  /** The agent the record is read over, or null for a member built here. */
  baseId: string | null;
  /** Whose cards these are, in the copy: "this member", "the lead". */
  subject: string;
  /** Live (per-keystroke) text edit — no history entry. */
  onInput: (patch: Partial<MemberRecord>) => void;
  /** Blur-time commit for a text edit — one history entry. */
  onCommit: () => void;
  /** A discrete edit (a picker, a toggle) — one history entry. */
  commit: (patch: Partial<MemberRecord>) => void;
  /** The model picker's two keys, which it sets one after the other. */
  onModelChange: (name: 'model_profile' | 'model_tier', value: string) => void;
  anchors?: FacetAnchors;
  readOnly?: boolean;
}

export function AgentFacetCards({
  record,
  baseId,
  subject,
  onInput,
  onCommit,
  commit,
  onModelChange,
  anchors = {},
  readOnly,
}: AgentFacetCardsProps) {
  const { personas, policies, skills } = useAttachmentCatalogs();
  const [picking, setPicking] = useState<OpenPicker>(null);
  const [switching, setSwitching] = useState(false);
  /* Override on a base agent that uses the workspace default has no value to
     start from — both keys absent IS "follow the agent" — so the picker is
     open here until a model is chosen. */
  const [overridingModel, setOverridingModel] = useState(false);

  const hasBase = baseId !== null;
  const base = useQuery({
    queryKey: ['agent', baseId],
    queryFn: () => getAgent(baseId!),
    enabled: hasBase,
  }).data;
  const baseName = useAgentName(baseId);
  /* Every inherited-state sentence is about the agent, so it needs a stand-in
     before the lookup lands — "the base agent" is true, unlike a blank. */
  const baseLabel = baseName ?? 'the base agent';

  const origin = (facet: InheritableFacet) => facetOrigin(record, facet, hasBase);
  const reset = (facet: InheritableFacet) => () => commit(resetFacetPatch(facet));
  /* Nothing to start an override from until the base agent has loaded. */
  const switchDisabled = readOnly || (hasBase && !base);

  const skillItems = skills.data?.items ?? [];
  const personaItems = personas.data?.items ?? [];
  const policyItems = policies.data?.items ?? [];

  // -- tools ------------------------------------------------------------------
  const legacyTools = hasLegacyTools(record);
  const toolsOrigin = origin('tools');
  const inheritsTools = toolsOrigin === 'base';
  /* The whole workspace catalog, fetched ONLY for a legacy record: deciding
     which of its inline dicts survive the switch genuinely needs every id. */
  const catalog = useQuery({
    queryKey: ['tools'],
    queryFn: () => listTools(),
    enabled: legacyTools,
  });
  const catalogToolIds = (catalog.data?.items ?? []).map((tool) => tool.id);
  const ownToolIds = legacyTools
    ? legacyToolIdsInCatalog(record, catalogToolIds)
    : memberToolIds(record);
  const droppedOnSwitch = legacyTools ? legacyToolsLostOnSwitch(record, catalogToolIds) : 0;
  const { tools: attachedTools, resolved: toolsResolved } = useAttachedTools(
    inheritsTools ? [] : ownToolIds,
  );
  const usingToolIds = inheritsTools ? (base?.tool_ids ?? []) : ownToolIds;
  const toolRows = inheritsTools
    ? (base?.tools ?? []).map(toolItem)
    : toolsResolved
      ? buildAttachmentItems(ownToolIds, itemLookup(attachedTools.map(toolItem)))
      : ownToolIds.map(pendingItem); // until the bulk-get lands, "…", not "gone"

  // -- skills -----------------------------------------------------------------
  const unreadableSkills = hasUnreadableSkills(record);
  const skillsOrigin = origin('skills');
  const inheritsSkills = skillsOrigin === 'base';
  const usingSkillIds = inheritsSkills ? (base?.skill_version_ids ?? []) : memberSkillIds(record);
  const skillRows = inheritsSkills
    ? (base?.skills ?? []).map(skillItem)
    : buildAttachmentItems(usingSkillIds, itemLookup(skillItems.map(skillItem)));

  // -- built-ins --------------------------------------------------------------
  const builtinOrigin = builtinsOrigin(record, hasBase);
  const builtinEntries =
    builtinOrigin === 'base'
      ? memberBuiltinEntries(base?.builtin_tools ?? [])
      : memberBuiltinEntries(record.builtin_tools);

  // -- voice & rules ----------------------------------------------------------
  const personaOrigin = origin('persona');
  const personaValue = memberPersonaId(record) ?? OWN_VOICE;
  const mandatoryPolicies = policyItems.filter((policy) => policy.enforcement === 'mandatory');
  const advisoryPolicies = policyItems.filter((policy) => policy.enforcement !== 'mandatory');
  /* Advisory only, matching `AgentConfigSections`: a mandatory policy binds
     with no opt-out (P7.2) and is reported by the block below. */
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
    detail: `Optional guidance ${subject} follows`,
  }));

  const instructionsOrigin = origin('instructions');
  const modelOrigin = overridingModel && origin('model') === 'base' ? 'own' : origin('model');

  return (
    <>
      <FacetCard
        title="Instructions"
        icon={FileText}
        hint={`The brief ${subject} reads before every reply.`}
        origin={instructionsOrigin}
        disabled={switchDisabled}
        onUseBase={reset('instructions')}
        onOverride={() => commit({ instructions: base?.instructions ?? '' })}
      >
        {instructionsOrigin === 'base' ? (
          <p
            className="max-h-48 overflow-y-auto whitespace-pre-wrap rounded-btn border border-line bg-surface-2 px-3 py-2 text-sm leading-relaxed text-ink-2"
            aria-label={`${baseLabel}'s brief`}
          >
            {base ? base.instructions || 'No brief yet.' : '…'}
          </p>
        ) : (
          <Textarea
            rows={4}
            value={str(record.instructions)}
            aria-label={`Instructions for ${subject}`}
            placeholder={`How ${subject} should work`}
            onChange={(event) => onInput({ instructions: event.target.value })}
            onBlur={onCommit}
          />
        )}
      </FacetCard>

      <FacetCard
        title="Model"
        icon={Cpu}
        hint={`Which model ${subject} thinks with.`}
        anchorId={anchors.model}
        origin={modelOrigin}
        disabled={switchDisabled}
        onUseBase={() => {
          setOverridingModel(false);
          commit(resetFacetPatch('model'));
        }}
        onOverride={() => {
          if (base?.model_profile_name) commit({ model_profile: base.model_profile_name });
          else if (base?.model_tier) commit({ model_tier: base.model_tier });
          else setOverridingModel(true);
        }}
      >
        {/* On *Use base* the picker is not shown: with both keys absent it
            would decode to *Workspace default* (it has no "inherit" choice),
            which is not what runs. The card names the model instead. */}
        {modelOrigin === 'base' ? (
          <Note>
            Uses <span className="font-medium text-ink-2">{baseModelLabel(base)}</span>, from{' '}
            {baseLabel}.
          </Note>
        ) : (
          <ModelPickerControl
            profileValue={record.model_profile}
            tierValue={record.model_tier}
            hasTier
            onChange={onModelChange}
          />
        )}
      </FacetCard>

      <FacetCard
        title="Built-in tools"
        icon={Blocks}
        hint="Ready to use, with nothing to connect."
        origin={builtinOrigin}
        disabled={switchDisabled}
        onUseBase={() => commit({ builtin_tools: undefined })}
        onOverride={() =>
          commit({ builtin_tools: memberBuiltinEntries(base?.builtin_tools ?? []) })
        }
      >
        <BuiltinToolRows
          enabled={builtinEntries.map((entry) => entry.id)}
          allowAutonomous={Object.fromEntries(
            builtinEntries.map((entry) => [entry.id, entry.allow_autonomous]),
          )}
          disabled={readOnly || builtinOrigin === 'base'}
          onToggle={(id) => commit({ builtin_tools: toggleBuiltinEntry(builtinEntries, id) })}
          onAllowAutonomous={(id, allowed) =>
            commit({ builtin_tools: setBuiltinAutonomy(builtinEntries, id, allowed) })
          }
          codeRunApproval={codeRunApprovalOf(builtinEntries)}
          onCodeRunApproval={(approval) =>
            commit({ builtin_tools: setCodeRunApproval(builtinEntries, approval) })
          }
        />
        <p className="text-xs text-ink-3">{BUILTIN_TOOLS_FOOTNOTE}</p>
      </FacetCard>

      <FacetCard
        title="Tools"
        icon={Wrench}
        hint={`What ${subject} is allowed to do.`}
        anchorId={anchors.tools}
        origin={toolsOrigin}
        disabled={switchDisabled}
        onUseBase={reset('tools')}
        onOverride={() => {
          const ids = base?.tool_ids ?? [];
          commit(ids.length ? withToolsPatch(ids, []) : noToolsPatch());
        }}
      >
        {legacyTools ? (
          <>
            <Note>These tools are managed as JSON.</Note>
            {switching ? (
              <div className="flex flex-col gap-2">
                <p className="text-sm text-ink-2">
                  Manage these tools with the picker?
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
            onAdd={inheritsTools ? undefined : () => setPicking('tools')}
            onRemove={inheritsTools ? undefined : (id) => commit(withoutToolPatch(usingToolIds, id))}
            summary={
              inheritsTools
                ? `${toolRows.length} from ${baseLabel}`
                : toolRows.length > 0
                  ? `${toolRows.length} attached`
                  : 'Nothing attached'
            }
            empty={
              inheritsTools ? <p>{baseLabel} has no tools.</p> : <p>No tools attached.</p>
            }
          />
        )}
      </FacetCard>

      <FacetCard
        title="Skills"
        icon={BookOpen}
        hint="Written know-how it follows."
        anchorId={anchors.skills}
        origin={skillsOrigin}
        disabled={switchDisabled}
        onUseBase={reset('skills')}
        onOverride={() => commit({ skills: base?.skill_version_ids ?? [] })}
      >
        {unreadableSkills ? (
          <>
            <Note>These skills are managed as JSON.</Note>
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
            onAdd={inheritsSkills ? undefined : () => setPicking('skills')}
            onRemove={
              inheritsSkills ? undefined : (id) => commit(withoutSkillPatch(usingSkillIds, id))
            }
            summary={
              inheritsSkills
                ? `${skillRows.length} from ${baseLabel}`
                : skillRows.length > 0
                  ? `${skillRows.length} attached`
                  : 'Nothing attached'
            }
            empty={
              inheritsSkills ? <p>{baseLabel} has no skills.</p> : <p>No skills attached.</p>
            }
          />
        )}
      </FacetCard>

      <FacetCard
        title="Voice & rules"
        icon={Mic2}
        hint="How it sounds, and which rules apply."
        anchorId={anchors.guardrails}
        origin={personaOrigin}
        disabled={switchDisabled}
        onUseBase={reset('persona')}
        onOverride={() =>
          commit(base?.persona_id ? setPersonaPatch(base.persona_id) : clearPersonaPatch())
        }
      >
        {/* The switch governs the persona only: policies never override (see
            the note under them), so they stay editable either way. */}
        <div id={anchors.persona} className="flex scroll-mt-2 flex-col gap-1.5">
          <Label>Persona — how it sounds</Label>
          {personaOrigin === 'base' ? (
            <Note>
              Sounds like{' '}
              <span className="font-medium text-ink-2">
                {base ? (base.persona_name ?? 'its own voice') : '…'}
              </span>
              , from {baseLabel}.
            </Note>
          ) : (
            <Select
              value={personaValue}
              onValueChange={(next) => {
                if (next === OWN_VOICE) return commit(clearPersonaPatch());
                return commit(setPersonaPatch(next));
              }}
            >
              <SelectTrigger aria-label={`Persona for ${subject}`}>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value={OWN_VOICE}>Its own voice</SelectItem>
                {personaItems.map((persona) => (
                  <SelectItem key={persona.id} value={persona.id}>
                    {persona.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          )}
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
            summary={policyRows.length > 0 ? `${policyRows.length} attached` : 'Nothing attached'}
            empty={<p>No optional policies attached.</p>}
          />
          {/* Policies never override — see `POLICIES_ARE_ADDITIVE`: this list
              adds to what already binds, and must never read as the whole set. */}
          <Note>
            Policies stack: the crew's{hasBase ? `, ${baseLabel}'s,` : ''} and anything added here
            all apply.
          </Note>
        </div>
      </FacetCard>

      <PickerDialog
        isOpen={picking === 'tools'}
        onClose={() => setPicking(null)}
        adapter={toolPickerAdapter()}
        attached={usingToolIds}
        onCommit={(picked: PickerOption[]) =>
          commit(withToolsPatch(usingToolIds, picked.map((option) => option.id)))
        }
        description="Search or browse approved tools."
      />
      <PickerDialog
        isOpen={picking === 'skills'}
        onClose={() => setPicking(null)}
        adapter={catalogPickerAdapter({ noun: 'skill', keyPrefix: 'skills', options: skillOptions })}
        attached={usingSkillIds}
        onCommit={(picked: PickerOption[]) =>
          commit(withSkillsPatch(usingSkillIds, picked.map((option) => option.id)))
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
    </>
  );
}
