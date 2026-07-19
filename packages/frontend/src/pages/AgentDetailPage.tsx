/**
 * /agents/:id — configure a reusable agent (P-AGENTS): instructions, model,
 * persona, policies, and skill/tool/knowledge attachments. Every save publishes
 * a new agent version; crews referencing this agent pick up the change.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router';

import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '../components/ui/select';
import { Switch } from '../components/ui/switch';
import { AGENT_SECTION_ANCHORS } from '../editor/palette-mode';
import { type Agent, type AgentUpdate, getAgent, updateAgent } from '../lib/agents';
import { listKnowledgeBases } from '../lib/knowledge';
import {
  MEMORY_MODES,
  MEMORY_MODE_HINT,
  MEMORY_MODE_LABEL,
  type MemoryMode,
} from '../lib/memories';
import { listModelProfiles } from '../lib/models';
import { listPersonas } from '../lib/personas';
import {
  MODEL_TIERS,
  MODEL_TIER_HINT,
  MODEL_TIER_LABEL,
  type ModelTier,
} from '../lib/routing';
import { listPolicies } from '../lib/policies';
import { listSkills } from '../lib/skills';
import { listTools } from '../lib/tools';
import { cn } from '../lib/utils';

const NONE = '__none__'; // Radix Select has no empty-string value

interface FormState {
  name: string;
  instructions: string;
  model_profile_id: string;
  persona_id: string;
  policy_ids: string[];
  skill_version_ids: string[];
  tool_ids: string[];
  knowledge_base_ids: string[];
  allow_general_subagents: boolean;
  memory_mode: MemoryMode;
  model_tier: ModelTier | typeof NONE;
}

function toForm(agent: Agent): FormState {
  return {
    name: agent.name,
    instructions: agent.instructions,
    model_profile_id: agent.model_profile_id ?? NONE,
    persona_id: agent.persona_id ?? NONE,
    policy_ids: agent.policy_ids,
    skill_version_ids: agent.skill_version_ids,
    tool_ids: agent.tool_ids,
    knowledge_base_ids: agent.knowledge_base_ids,
    allow_general_subagents: agent.allow_general_subagents,
    memory_mode: agent.memory_mode,
    model_tier: agent.model_tier ?? NONE,
  };
}

function toUpdate(form: FormState): AgentUpdate {
  return {
    name: form.name.trim(),
    instructions: form.instructions,
    // '' detaches on the server; NONE is the UI's empty sentinel.
    model_profile_id: form.model_profile_id === NONE ? '' : form.model_profile_id,
    persona_id: form.persona_id === NONE ? '' : form.persona_id,
    policy_ids: form.policy_ids,
    skill_version_ids: form.skill_version_ids,
    tool_ids: form.tool_ids,
    knowledge_base_ids: form.knowledge_base_ids,
    allow_general_subagents: form.allow_general_subagents,
    memory_mode: form.memory_mode,
    // null turns routing off on the server; NONE is the UI's empty sentinel.
    model_tier: form.model_tier === NONE ? null : form.model_tier,
  };
}

interface Choice {
  value: string;
  label: string;
  disabled?: boolean;
  note?: string;
}

function CheckboxList({
  choices,
  selected,
  onToggle,
  empty,
}: {
  choices: Choice[];
  selected: string[];
  onToggle: (value: string) => void;
  empty: string;
}) {
  if (choices.length === 0) {
    return <p className="text-[13px] text-ink-3">{empty}</p>;
  }
  return (
    <div className="flex flex-col gap-1.5">
      {choices.map((choice) => (
        <label
          key={choice.value}
          className={cn(
            'flex items-center gap-2 text-[13px] text-ink',
            choice.disabled ? 'cursor-not-allowed opacity-60' : 'cursor-pointer',
          )}
        >
          <input
            type="checkbox"
            className="accent-brand"
            checked={selected.includes(choice.value)}
            disabled={choice.disabled}
            onChange={() => onToggle(choice.value)}
          />
          <span>{choice.label}</span>
          {choice.note && <span className="text-[12px] text-ink-3">· {choice.note}</span>}
        </label>
      ))}
    </div>
  );
}

function Section({
  title,
  hint,
  anchorId,
  children,
}: {
  title: string;
  hint?: string;
  /** Anchor the crew palette's "Attach to the lead" links target (scroll-mt
   *  clears the sticky page header). */
  anchorId?: string;
  children: React.ReactNode;
}) {
  return (
    <div
      id={anchorId}
      className="scroll-mt-20 rounded border border-hairline bg-surface p-5 shadow-card"
    >
      <div className="mb-3 flex items-baseline justify-between">
        <h2 className="text-[14px] font-semibold text-ink">{title}</h2>
        {hint && <span className="text-[12px] text-ink-3">{hint}</span>}
      </div>
      {children}
    </div>
  );
}

export function AgentDetailPage() {
  const { id = '' } = useParams<{ id: string }>();
  const queryClient = useQueryClient();
  const agentQuery = useQuery({ queryKey: ['agent', id], queryFn: () => getAgent(id) });
  const models = useQuery({ queryKey: ['models'], queryFn: listModelProfiles });
  const personas = useQuery({ queryKey: ['personas'], queryFn: listPersonas });
  const policies = useQuery({ queryKey: ['policies'], queryFn: listPolicies });
  const skills = useQuery({ queryKey: ['skills'], queryFn: listSkills });
  const tools = useQuery({ queryKey: ['tools'], queryFn: () => listTools() });
  const kbs = useQuery({ queryKey: ['knowledge-bases'], queryFn: listKnowledgeBases });

  const [form, setForm] = useState<FormState | null>(null);
  useEffect(() => {
    if (agentQuery.data) setForm(toForm(agentQuery.data));
  }, [agentQuery.data]);

  const save = useMutation({
    mutationFn: () => updateAgent(id, form ? toUpdate(form) : {}),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['agent', id] });
      void queryClient.invalidateQueries({ queryKey: ['agents'] });
    },
  });

  if (agentQuery.isLoading || !form || !agentQuery.data) {
    return <p className="p-8 text-sm text-ink-3">Loading…</p>;
  }
  const agent = agentQuery.data;
  if (agentQuery.isError) {
    return (
      <div className="p-8">
        <Link to="/agents" className="text-sm text-brand hover:underline">
          ← Agents
        </Link>
        <p className="mt-4 text-sm text-critical-ink">Couldn’t load this agent.</p>
      </div>
    );
  }

  const allPolicies = policies.data?.items ?? [];
  const mandatoryPolicies = allPolicies.filter((p) => p.enforcement === 'mandatory');
  const advisoryPolicies = allPolicies.filter((p) => p.enforcement !== 'mandatory');

  const set = <K extends keyof FormState>(key: K, value: FormState[K]) =>
    setForm((prev) => (prev ? { ...prev, [key]: value } : prev));
  const toggle = (key: 'policy_ids' | 'skill_version_ids' | 'tool_ids' | 'knowledge_base_ids') =>
    (value: string) =>
      setForm((prev) =>
        prev
          ? {
              ...prev,
              [key]: prev[key].includes(value)
                ? prev[key].filter((v) => v !== value)
                : [...prev[key], value],
            }
          : prev,
      );

  return (
    <div className="p-8">
      <div className="flex items-center justify-between">
        <div>
          <Link to="/agents" className="text-sm text-brand hover:underline">
            ← Agents
          </Link>
          <h1 className="mt-1 text-xl font-semibold text-ink">{agent.name}</h1>
          <p className="mt-1 text-sm text-ink-3">
            Version {agent.version} · edits apply to every crew that references this agent.
          </p>
        </div>
        <div className="flex items-center gap-3">
          {save.isError && (
            <span className="text-sm text-critical-ink">
              {save.error instanceof Error ? save.error.message : 'Save failed.'}
            </span>
          )}
          {save.isSuccess && !save.isPending && (
            <span className="text-sm text-good-ink">Saved</span>
          )}
          <Button disabled={save.isPending || form.name.trim() === ''} onClick={() => save.mutate()}>
            Save changes
          </Button>
        </div>
      </div>

      <div className="mt-6 grid gap-5" style={{ gridTemplateColumns: '1.2fr 0.8fr' }}>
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
                  rows={8}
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
            <CheckboxList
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
            <CheckboxList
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
            <CheckboxList
              choices={(kbs.data?.items ?? []).map((kb) => ({ value: kb.id, label: kb.name }))}
              selected={form.knowledge_base_ids}
              onToggle={toggle('knowledge_base_ids')}
              empty="No knowledge bases yet."
            />
          </Section>
        </div>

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
                    <li
                      key={policy.id}
                      className="flex items-center gap-2 text-[13px] text-ink-2"
                    >
                      <span className="rounded-full bg-critical-soft px-2 py-0.5 text-[11px] font-semibold text-critical-ink">
                        Mandatory
                      </span>
                      <span>{policy.name}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            <CheckboxList
              choices={advisoryPolicies.map((policy) => ({
                value: policy.id,
                label: policy.name,
              }))}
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
                onValueChange={(v) => set('model_tier', v as FormState['model_tier'])}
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
      </div>
    </div>
  );
}
