/**
 * The agent's configuration sections — job description, tools, skills,
 * knowledge, model, persona, policies, memory, routing, delegation. Lifted out
 * of `AgentDetailPage` (Task 3.1) so the page and the canvas config drawer
 * render the same form; `variant` changes only the layout (the page's two
 * columns vs the drawer's single narrow one), never which sections exist —
 * every `anchorId` must resolve in both, because the drawer scrolls to them.
 */

import { AttachmentPicker } from './AttachmentPicker';
import { Section } from './Section';
import { AGENT_SECTION_ANCHORS } from './agent-anchors';
import { NONE, type AgentFormState } from './agent-form';
import type { useAttachmentCatalogs } from './useAttachmentCatalogs';
import type { AgentEditor } from './useAgentEditor';
import { Input } from '../ui/input';
import { Label } from '../ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '../ui/select';
import { Switch } from '../ui/switch';
import {
  MEMORY_MODES,
  MEMORY_MODE_HINT,
  MEMORY_MODE_LABEL,
  type MemoryMode,
} from '../../lib/memories';
import {
  MODEL_TIERS,
  MODEL_TIER_HINT,
  MODEL_TIER_LABEL,
} from '../../lib/routing';
import { cn } from '../../lib/utils';

export interface AgentConfigSectionsProps {
  form: AgentFormState;
  set: AgentEditor['set'];
  toggle: AgentEditor['toggle'];
  catalogs: ReturnType<typeof useAttachmentCatalogs>;
  /** `page` = two columns; `drawer` = one narrow column over the canvas. */
  variant?: 'page' | 'drawer';
}

export function AgentConfigSections({
  form,
  set,
  toggle,
  catalogs,
  variant = 'page',
}: AgentConfigSectionsProps) {
  const { models, personas, policies, skills, tools, knowledgeBases: kbs } = catalogs;
  const allPolicies = policies.data?.items ?? [];
  const mandatoryPolicies = allPolicies.filter((p) => p.enforcement === 'mandatory');
  const advisoryPolicies = allPolicies.filter((p) => p.enforcement !== 'mandatory');

  const attachments = (
    <div className="flex flex-col gap-5">
      <Section title="Job description">
        <div className="flex flex-col gap-4">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="name">Name</Label>
            <Input id="name" value={form.name} onChange={(e) => set('name', e.target.value)} />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="instructions">Instructions</Label>
            <textarea
              id="instructions"
              rows={variant === 'drawer' ? 5 : 8}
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

      <Section title="Tools" hint="what it's allowed to do" anchorId={AGENT_SECTION_ANCHORS.tools}>
        <AttachmentPicker
          choices={(tools.data?.items ?? []).map((tool) => ({
            value: tool.id,
            label: tool.name,
            note: tool.side_effecting ? 'side-effecting' : undefined,
          }))}
          selected={form.tool_ids}
          onToggle={toggle('tool_ids')}
          empty="No approved tools yet."
        />
      </Section>

      <Section title="Skills" hint="prompt modules" anchorId={AGENT_SECTION_ANCHORS.skills}>
        <AttachmentPicker
          choices={(skills.data?.items ?? []).map((skill) => ({
            value: skill.skill_version_id,
            label: `${skill.name} · v${skill.version}`,
            disabled: skill.scan_status !== 'clean',
            note:
              skill.scan_status === 'clean'
                ? undefined
                : skill.scan_status === 'pending'
                  ? 'still checking'
                  : 'quarantined',
          }))}
          selected={form.skill_version_ids}
          onToggle={toggle('skill_version_ids')}
          empty="No skills yet."
        />
      </Section>

      <Section
        title="Knowledge"
        hint="consulted once knowledge search is wired to crews"
        anchorId={AGENT_SECTION_ANCHORS.knowledge}
      >
        <AttachmentPicker
          choices={(kbs.data?.items ?? []).map((kb) => ({ value: kb.id, label: kb.name }))}
          selected={form.knowledge_base_ids}
          onToggle={toggle('knowledge_base_ids')}
          empty="No knowledge bases yet."
        />
      </Section>
    </div>
  );

  const settings = (
    <div className="flex flex-col gap-5">
      <Section title="Model" anchorId={AGENT_SECTION_ANCHORS.model}>
        <Select value={form.model_profile_id} onValueChange={(v) => set('model_profile_id', v)}>
          <SelectTrigger aria-label="Model">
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
      </Section>

      <Section title="Persona" anchorId={AGENT_SECTION_ANCHORS.persona}>
        <Select value={form.persona_id} onValueChange={(v) => set('persona_id', v)}>
          <SelectTrigger aria-label="Persona">
            <SelectValue placeholder="None" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={NONE}>None</SelectItem>
            {(personas.data?.items ?? []).map((persona) => (
              <SelectItem key={persona.id} value={persona.id}>
                {persona.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </Section>

      <Section
        title="Policies"
        hint="Mandatory policies always apply — you can't opt out."
        anchorId={AGENT_SECTION_ANCHORS.guardrails}
      >
        {mandatoryPolicies.length > 0 && (
          <div className="mb-3 rounded-[8px] border border-hairline-2 bg-neutral-soft/40 p-3">
            <p className="mb-1.5 text-[12px] font-semibold uppercase tracking-wide text-ink-3">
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

      <Section title="Memory" anchorId={AGENT_SECTION_ANCHORS.memory}>
        <div className="flex flex-col gap-1.5">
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
      </Section>

      <Section title="Routing">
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
      </Section>

      <Section title="Delegation">
        <label className="flex items-center justify-between gap-3 text-[13px] text-ink">
          <span>Allow ad-hoc general sub-agents</span>
          <Switch
            checked={form.allow_general_subagents}
            onCheckedChange={(v) => set('allow_general_subagents', v)}
            aria-label="Allow general subagents"
          />
        </label>
      </Section>
    </div>
  );

  if (variant === 'drawer') {
    return (
      <div className="flex flex-col gap-5">
        {attachments}
        {settings}
      </div>
    );
  }
  return (
    <div className="grid gap-5" style={{ gridTemplateColumns: '1.2fr 0.8fr' }}>
      {attachments}
      {settings}
    </div>
  );
}
