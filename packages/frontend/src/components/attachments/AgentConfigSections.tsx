/**
 * The agent's configuration sections — job description, the three capability
 * sections, and the behaviour/rules cards. Rendered by both `AgentDetailPage`
 * and the canvas config drawer, so the two surfaces cannot drift; `variant`
 * changes only the layout (the page's two columns vs the drawer's single narrow
 * one), never which sections exist — every `anchorId` must resolve in both,
 * because the drawer scrolls to them.
 *
 * Task 1.5 turned the capability sections from checkbox lists of the entire
 * workspace catalog into attached rows plus a picker (AD1/AD2), and merged the
 * four scattered settings cards into one "Model & behaviour". The model, persona
 * and memory anchors moved onto blocks *inside* that card — the drawer's facet
 * scroll finds them by id either way.
 */

import { useState } from 'react';
import { Link } from 'react-router';

import { AttachmentPicker } from './AttachmentPicker';
import { AttachmentSection } from './AttachmentSection';
import { PickerDialog, type PickerOption } from './PickerDialog';
import { Section } from './Section';
import { AGENT_SECTION_ANCHORS } from './agent-anchors';
import {
  buildAttachmentItems,
  itemLookup,
  knowledgeItem,
  skillBadge,
  skillItem,
  toolItem,
  type AttachmentItem,
} from './attachment-items';
import { catalogPickerAdapter } from './catalog-picker';
import { toolPickerAdapter } from './tool-picker';
import { NONE, type AgentFormState } from './agent-form';
import type { useAttachmentCatalogs } from './useAttachmentCatalogs';
import type { AgentEditor } from './useAgentEditor';
import type { Agent } from '../../lib/agents';
import { Input } from '../ui/input';
import { Label } from '../ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../ui/select';
import { Switch } from '../ui/switch';
import {
  MEMORY_MODES,
  MEMORY_MODE_HINT,
  MEMORY_MODE_LABEL,
  type MemoryMode,
} from '../../lib/memories';
import { MODEL_TIERS, MODEL_TIER_HINT, MODEL_TIER_LABEL } from '../../lib/routing';
import { cn } from '../../lib/utils';

/** Which picker is open, if any — one at a time, by the field it fills. */
type OpenPicker = 'tool_ids' | 'skill_version_ids' | 'knowledge_base_ids' | null;

export interface AgentConfigSectionsProps {
  form: AgentFormState;
  set: AgentEditor['set'];
  toggle: AgentEditor['toggle'];
  attach: AgentEditor['attach'];
  /** Names for attachments added this session, before the next load. */
  picked: AgentEditor['picked'];
  /** The loaded agent — its D-AI4 summaries name the attached rows. */
  agent?: Agent;
  catalogs: ReturnType<typeof useAttachmentCatalogs>;
  /** `page` = two columns; `drawer` = one narrow column over the canvas. */
  variant?: 'page' | 'drawer';
}

export function AgentConfigSections({
  form,
  set,
  toggle,
  attach,
  picked,
  agent,
  catalogs,
  variant = 'page',
}: AgentConfigSectionsProps) {
  const { models, personas, policies, skills, knowledgeBases: kbs } = catalogs;
  const [open, setOpen] = useState<OpenPicker>(null);
  const allPolicies = policies.data?.items ?? [];
  const mandatoryPolicies = allPolicies.filter((p) => p.enforcement === 'mandatory');
  const advisoryPolicies = allPolicies.filter((p) => p.enforcement !== 'mandatory');

  /* Rows come from the ids in form state, resolved through the agent's saved
     summaries plus anything this session's pickers introduced — so a just-added
     attachment has a name and a just-removed one is gone before Save. */
  const lookup = (saved: AttachmentItem[]) => new Map([...itemLookup(saved), ...picked]);
  const toolRows = buildAttachmentItems(
    form.tool_ids,
    lookup((agent?.tools ?? []).map(toolItem)),
  );
  const skillRows = buildAttachmentItems(
    form.skill_version_ids,
    lookup((agent?.skills ?? []).map(skillItem)),
  );
  const knowledgeRows = buildAttachmentItems(
    form.knowledge_base_ids,
    lookup((agent?.knowledge ?? []).map(knowledgeItem)),
  );

  const commit = (key: Exclude<OpenPicker, null>) => (options: PickerOption[]) =>
    attach(key, options);

  const skillOptions: PickerOption[] = (skills.data?.items ?? []).map((skill) => ({
    id: skill.skill_version_id,
    name: skill.name,
    detail: `v${skill.version}${skill.description ? ` · ${skill.description}` : ''}`,
    badge: skillBadge(skill),
    // IA4: only a clean scan can be attached; say so rather than hiding the row.
    disabledReason:
      skill.scan_status === 'clean'
        ? undefined
        : skill.scan_status === 'pending'
          ? 'Still being checked — try again shortly'
          : 'Quarantined — cannot be attached',
  }));

  const knowledgeOptions: PickerOption[] = (kbs.data?.items ?? []).map((kb) => ({
    id: kb.id,
    name: kb.name,
    detail: kb.description || `${kb.document_count} documents`,
  }));

  const capabilities = (
    <div className="flex flex-col gap-5">
      <Section title="Job description" hint="plain words work best">
        <div className="flex flex-col gap-4">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="name">Name</Label>
            <Input id="name" value={form.name} onChange={(e) => set('name', e.target.value)} />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="instructions">Instructions</Label>
            <textarea
              id="instructions"
              rows={variant === 'drawer' ? 8 : 16}
              value={form.instructions}
              onChange={(e) => set('instructions', e.target.value)}
              className={cn(
                'w-full rounded-[8px] border border-hairline-2 bg-surface px-[11px] py-[7px] text-[13px] text-ink',
                'placeholder:text-ink-3 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand',
              )}
            />
          </div>
        </div>
      </Section>

      <AttachmentSection
        title="Tools"
        hint="what it's allowed to do"
        anchorId={AGENT_SECTION_ANCHORS.tools}
        items={toolRows}
        empty="No tools yet — this agent can only read and write text."
        addLabel="Add tool"
        onAdd={() => setOpen('tool_ids')}
        onRemove={toggle('tool_ids')}
      />

      <AttachmentSection
        title="Skills"
        hint="written know-how it follows"
        anchorId={AGENT_SECTION_ANCHORS.skills}
        items={skillRows}
        empty="No skills yet — it works from its instructions alone."
        addLabel="Add skill"
        onAdd={() => setOpen('skill_version_ids')}
        onRemove={toggle('skill_version_ids')}
        footnote={
          <span>
            Skills are pinned to the version you attach.{' '}
            <Link to="/skills" className="text-brand hover:underline">
              Write a new one
            </Link>
            .
          </span>
        }
      />

      <AttachmentSection
        title="Knowledge"
        hint="what it can look things up in"
        anchorId={AGENT_SECTION_ANCHORS.knowledge}
        items={knowledgeRows}
        empty="No knowledge bases yet — it answers from instructions and skills only."
        addLabel="Add knowledge"
        onAdd={() => setOpen('knowledge_base_ids')}
        onRemove={toggle('knowledge_base_ids')}
      />
    </div>
  );

  const behaviour = (
    <div className="flex flex-col gap-5">
      <Section title="Model & behaviour">
        <div className="flex flex-col gap-4">
          <div id={AGENT_SECTION_ANCHORS.model} className="flex scroll-mt-20 flex-col gap-1.5">
            <Label htmlFor="model-profile">Which model it thinks with</Label>
            <Select value={form.model_profile_id} onValueChange={(v) => set('model_profile_id', v)}>
              <SelectTrigger id="model-profile" aria-label="Model">
                <SelectValue placeholder="Workspace default" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value={NONE}>Workspace default</SelectItem>
                {(models.data?.items ?? []).map((profile) => (
                  <SelectItem key={profile.id} value={profile.id}>
                    {profile.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="flex flex-col gap-1.5">
            <Label htmlFor="model-tier">Which model tier this agent uses</Label>
            <Select
              value={form.model_tier}
              onValueChange={(v) => set('model_tier', v as AgentFormState['model_tier'])}
            >
              <SelectTrigger id="model-tier" aria-label="Model tier">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value={NONE}>Use the model above</SelectItem>
                {MODEL_TIERS.map((tier) => (
                  <SelectItem key={tier} value={tier}>
                    {MODEL_TIER_LABEL[tier]}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <p className="text-xs text-ink-3">
              {form.model_tier === NONE
                ? 'Routing off — uses the pinned model, or the workspace default.'
                : MODEL_TIER_HINT[form.model_tier]}
            </p>
          </div>

          <div id={AGENT_SECTION_ANCHORS.persona} className="flex scroll-mt-20 flex-col gap-1.5">
            <Label htmlFor="persona">How it sounds</Label>
            <Select value={form.persona_id} onValueChange={(v) => set('persona_id', v)}>
              <SelectTrigger id="persona" aria-label="Persona">
                <SelectValue placeholder="None" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value={NONE}>Its own voice</SelectItem>
                {(personas.data?.items ?? []).map((persona) => (
                  <SelectItem key={persona.id} value={persona.id}>
                    {persona.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div id={AGENT_SECTION_ANCHORS.memory} className="flex scroll-mt-20 flex-col gap-1.5">
            <Label htmlFor="memory-mode">How much this agent remembers</Label>
            <Select
              value={form.memory_mode}
              onValueChange={(v) => set('memory_mode', v as MemoryMode)}
            >
              <SelectTrigger id="memory-mode" aria-label="Memory mode">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {MEMORY_MODES.map((mode) => (
                  <SelectItem key={mode} value={mode}>
                    {MEMORY_MODE_LABEL[mode]}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <p className="text-xs text-ink-3">{MEMORY_MODE_HINT[form.memory_mode]}</p>
          </div>

          <label className="flex items-center justify-between gap-3 border-t border-hairline pt-3 text-[13px] text-ink">
            <span>
              Let it create helpers on the fly
              <span className="mt-0.5 block text-[12px] text-ink-3">
                Ad-hoc general sub-agents for work you haven’t defined.
              </span>
            </span>
            <Switch
              checked={form.allow_general_subagents}
              onCheckedChange={(v) => set('allow_general_subagents', v)}
              aria-label="Allow general subagents"
            />
          </label>
        </div>
      </Section>

      <Section
        title="Rules that apply here"
        hint="mandatory rules can’t be switched off"
        anchorId={AGENT_SECTION_ANCHORS.guardrails}
      >
        {mandatoryPolicies.length > 0 && (
          <div className="mb-3 rounded-[8px] border border-hairline-2 bg-neutral-soft/40 p-3">
            <p className="mb-1.5 text-[12px] font-semibold tracking-wide text-ink-3 uppercase">
              Always applied
            </p>
            <ul className="flex flex-col gap-1">
              {mandatoryPolicies.map((policy) => (
                <li key={policy.id} className="flex items-center gap-2 text-[13px] text-ink-2">
                  <span className="rounded-full bg-critical-soft px-2 py-0.5 text-[11px] font-semibold text-critical-ink">
                    Mandatory
                  </span>
                  <span>{policy.name}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
        <AttachmentPicker
          choices={advisoryPolicies.map((policy) => ({ value: policy.id, label: policy.name }))}
          selected={form.policy_ids.filter((pid) =>
            advisoryPolicies.some((policy) => policy.id === pid),
          )}
          onToggle={toggle('policy_ids')}
          empty="No optional policies to attach."
        />
      </Section>
    </div>
  );

  const pickers = (
    <>
      <PickerDialog
        isOpen={open === 'tool_ids'}
        onClose={() => setOpen(null)}
        adapter={toolPickerAdapter()}
        attached={form.tool_ids}
        onCommit={commit('tool_ids')}
        description="Only approved tools can be attached. Search, or browse by where they come from."
        footerLeft={
          <span>
            Can’t find it?{' '}
            <Link to="/tools" className="text-brand hover:underline">
              Connect an MCP server
            </Link>{' '}
            — your edits stay here.
          </span>
        }
      />
      <PickerDialog
        isOpen={open === 'skill_version_ids'}
        onClose={() => setOpen(null)}
        adapter={catalogPickerAdapter({
          noun: 'skill',
          keyPrefix: 'skills',
          options: skillOptions,
        })}
        attached={form.skill_version_ids}
        onCommit={commit('skill_version_ids')}
        description="Attaching pins the version shown — a later edit won’t change this agent until you re-attach."
      />
      <PickerDialog
        isOpen={open === 'knowledge_base_ids'}
        onClose={() => setOpen(null)}
        adapter={catalogPickerAdapter({
          noun: 'knowledge base',
          plural: 'knowledge bases',
          keyPrefix: 'knowledge-bases',
          options: knowledgeOptions,
        })}
        attached={form.knowledge_base_ids}
        onCommit={commit('knowledge_base_ids')}
      />
    </>
  );

  if (variant === 'drawer') {
    return (
      <div className="flex flex-col gap-5">
        {capabilities}
        {behaviour}
        {pickers}
      </div>
    );
  }
  return (
    <>
      {/* `minmax(0, …)`, not a bare `1.2fr`: a bare fr track takes its *minimum*
          from the item's min-content width, and an attachment row's one-line
          description is `nowrap`, so a single long tool description sizes the
          left track to thousands of pixels and pushes "Model & behaviour" off
          the screen. Zeroing the minimum is what lets `truncate` truncate. */}
      <div
        className="grid gap-5"
        style={{ gridTemplateColumns: 'minmax(0, 1.2fr) minmax(0, 0.8fr)' }}
      >
        {capabilities}
        {behaviour}
      </div>
      {pickers}
    </>
  );
}
