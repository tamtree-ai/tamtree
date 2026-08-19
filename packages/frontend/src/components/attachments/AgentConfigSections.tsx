/**
 * The agent's configuration sections — instructions, the three capability
 * sections, voice & rules, and advanced settings. Rendered by both
 * `AgentDetailPage` and the canvas config drawer, so the two surfaces cannot
 * drift; `variant` changes only the density (the page's roomier `Section`
 * heading-outside-card look vs the drawer's compact in-card one), never which
 * sections exist or their order — every `anchorId` must resolve in both,
 * because the drawer scrolls to them.
 *
 * Task 5.6 re-laid this onto the shared primitives (`Section` density="page",
 * `RowList`, `Disclosure`): the page's own two-column grid (config | rail) now
 * lives in `AgentDetailPage`, not here — this component always renders one
 * stacked column, in both variants. Model profile, model tier, memory mode and
 * "allow sub-agents" moved into an "Advanced settings" `Disclosure`, collapsed
 * by default (progressive disclosure); persona joined the rules section as
 * "Voice & rules". The `model`/`memory` anchors now sit inside a collapsible
 * `<details>`, so anything that scrolls to them must open it first — see
 * `revealAgentAnchor` in `agent-anchors.ts`.
 */

import { BookOpen, Database, FileText, Mic2, ScrollText, Settings2, Wrench } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router';

import { ConnectMcpServerDrawer } from '../create/ConnectMcpServerDrawer';
import { NewKnowledgeBaseDrawer } from '../create/NewKnowledgeBaseDrawer';
import { NewModelProfileDrawer } from '../create/NewModelProfileDrawer';
import { NewPersonaDrawer } from '../create/NewPersonaDrawer';
import { AttachmentSection } from './AttachmentSection';
import { AttachmentRow } from './AttachmentRow';
import { PickerDialog, type PickerOption } from './PickerDialog';
import { AGENT_SECTION_ANCHORS } from './agent-anchors';
import {
  buildAttachmentItems,
  itemLookup,
  knowledgeItem,
  policyItem,
  skillBadge,
  skillItem,
  toolItem,
  withAutonomy,
  type AttachmentItem,
} from './attachment-items';
import { catalogPickerAdapter } from './catalog-picker';
import { toolPickerAdapter } from './tool-picker';
import { NONE, type AgentFormState } from './agent-form';
import type { useAttachmentCatalogs } from './useAttachmentCatalogs';
import type { AgentEditor } from './useAgentEditor';
import type { Agent } from '../../lib/agents';
import { InstructionsEditor } from '../editor/InstructionsEditor';
import { Disclosure, IconChip, Input, Label, Notice, RowAddButton, RowList, Section, Select, SelectContent, SelectItem, SelectTrigger, SelectValue, Switch } from '../ui';
import {
  MEMORY_MODES,
  MEMORY_MODE_HINT,
  MEMORY_MODE_LABEL,
  type MemoryMode,
} from '../../lib/memories';
import { EMPTY_COLLECTION_REASON } from '../../lib/model-collections';
import { hasUpdateAvailable } from '../../lib/skill-card';

/** Which picker is open, if any — one at a time, by the field it fills. */
type OpenPicker = 'tool_ids' | 'skill_version_ids' | 'knowledge_base_ids' | 'policy_ids' | null;

/** Task 2.3/2.4: sentinels for the two Selects' trailing "＋ New …" item — a
 *  value Radix Select can dispatch through `onValueChange` without it ever
 *  becoming the form's actual selection (the handler intercepts it). */
const NEW_PERSONA = '__new_persona__';
const NEW_MODEL_PROFILE = '__new_model_profile__';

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
  /** `page` = roomy `Section` density; `drawer` = compact, over the canvas. */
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
  const { models, modelCollections, personas, policies, skills, knowledgeBases: kbs } =
    catalogs;
  // Task 3.4: a failed catalog fetch degrades to an empty picker/Select
  // today (every read below already falls back to `?? []`) — silently, with
  // no sign anything went wrong. This surfaces it without blocking the rest
  // of the page (a down knowledge-bases service must not also hide tools).
  const failedCatalogs = (
    [
      { label: 'models', query: models },
      { label: 'model collections', query: modelCollections },
      { label: 'personas', query: personas },
      { label: 'policies', query: policies },
      { label: 'skills', query: skills },
      { label: 'knowledge bases', query: kbs },
    ] as const
  ).filter((entry) => entry.query.isError);
  const [open, setOpen] = useState<OpenPicker>(null);
  // Task 2.3/2.4: the four create-in-place drawers, each independent of
  // `open` — a drawer stacks *over* whichever picker/select triggered it
  // (dialog-stack.ts gives it the right z-order and Escape behaviour).
  const [personaDrawerOpen, setPersonaDrawerOpen] = useState(false);
  const [modelDrawerOpen, setModelDrawerOpen] = useState(false);
  const [knowledgeDrawerOpen, setKnowledgeDrawerOpen] = useState(false);
  const [mcpDrawerOpen, setMcpDrawerOpen] = useState(false);
  // Seeds for the still-open picker once its drawer creates something — see
  // `PickerDialog`'s `autoStageOption`/`autoExpandGroupId` (task 2.4).
  const [autoStageKnowledge, setAutoStageKnowledge] = useState<PickerOption | null>(null);
  const [autoExpandServerId, setAutoExpandServerId] = useState<string | null>(null);
  const density = variant === 'drawer' ? 'compact' : 'page';
  // `Section` density="page" renders a borderless box (rows supply their own
  // padding); density="compact" already carries `p-5` on the box itself. Plain
  // form content (not a RowList) has to add that padding back for `page`.
  const formPad = density === 'page' ? 'p-5' : '';
  /* `chat` only: an agent routes a chat call, so an embedding collection here
     would be a choice that cannot work. */
  const routableCollections = (modelCollections.data?.items ?? []).filter(
    (collection) => collection.modality === 'chat',
  );
  const selectedCollection = routableCollections.find(
    (collection) => collection.slug === form.model_tier,
  );
  /* Only once the list has loaded — before that, "not in the list" is "we
     don't know yet", and flagging it would flash a red row on every open. */
  const unknownCollection =
    form.model_tier !== NONE &&
    modelCollections.data !== undefined &&
    selectedCollection === undefined;
  const allPolicies = policies.data?.items ?? [];
  const mandatoryPolicies = allPolicies.filter((p) => p.enforcement === 'mandatory');
  const advisoryPolicies = allPolicies.filter((p) => p.enforcement !== 'mandatory');

  /* Rows come from the ids in form state, resolved through the agent's saved
     summaries plus anything this session's pickers introduced — so a just-added
     attachment has a name and a just-removed one is gone before Save. */
  /* Saved summaries win over this session's picks for the same id: the picker's
     row is the thinner of the two (no `facts`, no `source`), and `picked` is
     never cleared, so leaving it on top kept a just-saved attachment on the
     picker's version of itself until a full reload. */
  const lookup = (saved: AttachmentItem[]) => new Map([...picked, ...itemLookup(saved)]);
  // `withAutonomy` layers live form state onto each row: a just-toggled switch
  // must show "Runs without asking" immediately, before Save (hil-gate-triage
  // phase 3) — the loaded `agent.tools` summary alone would stay stale.
  const toolRows = buildAttachmentItems(
    form.tool_ids,
    lookup((agent?.tools ?? []).map(toolItem)),
  ).map((item) => withAutonomy(item, Boolean(form.tool_allow_autonomous[item.id])));
  const skillRows = buildAttachmentItems(
    form.skill_version_ids,
    lookup((agent?.skills ?? []).map(skillItem)),
  );
  const knowledgeRows = buildAttachmentItems(
    form.knowledge_base_ids,
    lookup((agent?.knowledge ?? []).map(knowledgeItem)),
  );
  // Advisory policies aren't on the loaded agent's D-AI4 summaries the way
  // tools/skills/knowledge are (policies were never part of that payload) —
  // the catalog itself is the only source of names, so the lookup skips the
  // `agent?...` half the other three rows build from.
  const policyRows = buildAttachmentItems(
    form.policy_ids.filter((id) => advisoryPolicies.some((policy) => policy.id === id)),
    lookup(advisoryPolicies.map(policyItem)),
  );

  const commit = (key: Exclude<OpenPicker, null>) => (options: PickerOption[]) =>
    attach(key, options);

  /* Skills v1.1 T12, the one additive touch this page takes: a skill whose
     repository has moved says so *here*, where someone is choosing which
     version to pin. It changes nothing else — attaching an out-of-date copy is
     still perfectly valid, and the update is imported on the skills page. */
  const skillOptions: PickerOption[] = (skills.data?.items ?? []).map((skill) => ({
    id: skill.skill_version_id,
    name: skill.name,
    detail: [
      `v${skill.version}`,
      skill.description || null,
      hasUpdateAvailable(skill) ? 'update available' : null,
    ]
      .filter(Boolean)
      .join(' · '),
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

  const policyOptions: PickerOption[] = advisoryPolicies.map((policy) => ({
    id: policy.id,
    name: policy.name,
    detail: `v${policy.version}`,
  }));

  // D-AI13: tone comes from the item's own status, never a decorative colour —
  // the mock's eight arbitrary row-icon hues are exactly what this replaces.
  const toolIcon = (item: AttachmentItem) => (
    <IconChip icon={Wrench} tone={item.badge?.tone ?? 'neutral'} size={30} />
  );
  const policyIcon = () => <IconChip icon={ScrollText} tone="neutral" size={30} />;
  const skillIcon = (item: AttachmentItem) => (
    <IconChip icon={BookOpen} tone={item.badge?.tone ?? 'neutral'} size={30} />
  );
  const knowledgeIcon = () => <IconChip icon={Database} tone="neutral" size={30} />;

  const sections = (
    <div className="flex flex-col gap-5">
      {failedCatalogs.length > 0 && (
        <Notice
          tone="warn"
          title={`Couldn't load ${failedCatalogs.map((entry) => entry.label).join(', ')} — some options may be missing.`}
          actions={
            <button
              type="button"
              className="text-sm font-semibold text-brand hover:underline"
              onClick={() => failedCatalogs.forEach((entry) => void entry.query.refetch())}
            >
              Retry
            </button>
          }
        />
      )}
      <Section
        title="Instructions (System Prompt)"
        icon={FileText}
        description="The system prompt your agent reads before every reply. Write it like you'd brief a new hire."
        density={density}
      >
        <div className={`flex flex-col gap-4 ${formPad}`}>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="name">Name</Label>
            <Input id="name" value={form.name} onChange={(e) => set('name', e.target.value)} />
          </div>
          <InstructionsEditor
            value={form.instructions}
            onChange={(markdown) => set('instructions', markdown)}
            minRows={variant === 'drawer' ? 8 : 16}
          />
        </div>
      </Section>

      <AttachmentSection
        title="Tools"
        hint="What this agent is allowed to do. Add or remove any time."
        anchorId={AGENT_SECTION_ANCHORS.tools}
        density={density}
        items={toolRows}
        empty="No tools yet — this agent can only read and write text."
        addLabel="Add tool"
        onAdd={() => setOpen('tool_ids')}
        onAddToGroup={(groupId) => {
          setAutoExpandServerId(groupId);
          setOpen('tool_ids');
        }}
        onRemove={toggle('tool_ids')}
        icon={toolIcon}
        headingIcon={Wrench}
        rowControl={(item) =>
          item.gated ? (
            <Switch
              checked={Boolean(form.tool_allow_autonomous[item.id])}
              onCheckedChange={(checked) => {
                const next = { ...form.tool_allow_autonomous };
                if (checked) next[item.id] = true;
                else delete next[item.id];
                set('tool_allow_autonomous', next);
              }}
              aria-label={`Let this agent use ${item.name} without asking`}
              title="Applies when you save"
            />
          ) : undefined
        }
        footnote={
          <span>
            A switch lets this agent use that tool without stopping to ask — on chat and webhook
            runs only. Read-only tools are never gated, so they have no switch. Changes apply when
            you save.
          </span>
        }
      />

      <AttachmentSection
        title="Skills"
        hint="written know-how it follows"
        anchorId={AGENT_SECTION_ANCHORS.skills}
        density={density}
        items={skillRows}
        empty="No skills yet — it works from its instructions alone."
        addLabel="Add skill"
        onAdd={() => setOpen('skill_version_ids')}
        onRemove={toggle('skill_version_ids')}
        icon={skillIcon}
        headingIcon={BookOpen}
        available={skills.data?.items.length}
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
        hint="Sources this agent can search before answering."
        anchorId={AGENT_SECTION_ANCHORS.knowledge}
        density={density}
        items={knowledgeRows}
        empty="No knowledge bases yet — it answers from instructions and skills only."
        addLabel="Add knowledge"
        onAdd={() => setOpen('knowledge_base_ids')}
        onRemove={toggle('knowledge_base_ids')}
        icon={knowledgeIcon}
        headingIcon={Database}
        available={kbs.data?.items.length}
      />

      <Section
        title="Voice & rules"
        icon={Mic2}
        description="How it sounds, and the rules it must always follow."
        anchorId={AGENT_SECTION_ANCHORS.guardrails}
        density={density}
      >
        <div className={`flex flex-col gap-4 ${formPad}`}>
          <div id={AGENT_SECTION_ANCHORS.persona} className="flex scroll-mt-20 flex-col gap-1.5">
            <Label htmlFor="persona">How it sounds</Label>
            <Select
              value={form.persona_id}
              onValueChange={(v) => {
                if (v === NEW_PERSONA) {
                  setPersonaDrawerOpen(true);
                  return;
                }
                set('persona_id', v);
              }}
            >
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
                <SelectItem value={NEW_PERSONA}>＋ New persona…</SelectItem>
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
                    <span className="rounded-full bg-danger-soft px-2 py-0.5 text-xs font-semibold text-danger-ink">
                      Mandatory
                    </span>
                    <span>{policy.name}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="flex flex-col gap-1.5">
            <Label>Optional policies</Label>
            {policyRows.length === 0 ? (
              <p className="text-sm text-ink-3">No optional policies attached.</p>
            ) : (
              <RowList>
                {policyRows.map((item) => (
                  <AttachmentRow
                    key={item.id}
                    item={item}
                    icon={policyIcon()}
                    onRemove={toggle('policy_ids')}
                    density="page"
                  />
                ))}
              </RowList>
            )}
            <RowAddButton
              label="Add policy"
              onClick={() => setOpen('policy_ids')}
              available={advisoryPolicies.length}
            />
            {/* R2-F-008 residue: "0 available" on its own is a dead end — it
                doesn't say optional policies are a real, ownable thing that
                just hasn't been written yet, or where to go write one. */}
            {advisoryPolicies.length === 0 && (
              <p className="text-sm text-ink-3">
                Optional (advisory) policies are written in{' '}
                <Link to="/trust" className="text-brand hover:underline">
                  Trust
                </Link>
                . Write one there, and it appears here to attach.
              </p>
            )}
          </div>
        </div>
      </Section>

      <Disclosure
        icon={Settings2}
        title="Advanced settings"
        description="You usually don't need to touch these."
      >
        <div className="flex flex-col gap-4">
          <div id={AGENT_SECTION_ANCHORS.model} className="flex scroll-mt-20 flex-col gap-1.5">
            <Label htmlFor="model-profile">Which model it thinks with</Label>
            <Select
              value={form.model_profile_id}
              onValueChange={(v) => {
                if (v === NEW_MODEL_PROFILE) {
                  setModelDrawerOpen(true);
                  return;
                }
                set('model_profile_id', v);
              }}
            >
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
                <SelectItem value={NEW_MODEL_PROFILE}>＋ New model profile…</SelectItem>
              </SelectContent>
            </Select>
          </div>

          {/* The workspace's own collections, read live — this used to be the
              three fixed tiers from an enum, which could not name a collection
              the user made and could not tell an empty one from a usable one.

              An empty collection is offered and disabled with its reason (D8):
              the server refuses the save, and hiding it would leave the user
              looking for a collection they can see on the collections page. */}
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="model-tier">Which model collection this agent routes through</Label>
            <Select
              value={form.model_tier}
              onValueChange={(v) => set('model_tier', v as AgentFormState['model_tier'])}
            >
              <SelectTrigger id="model-tier" aria-label="Model collection">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value={NONE}>Use the model above</SelectItem>
                {routableCollections.map((collection) => (
                  <SelectItem
                    key={collection.id}
                    value={collection.slug}
                    disabled={collection.members.length === 0}
                    hint={
                      collection.members.length === 0
                        ? EMPTY_COLLECTION_REASON
                        : collection.description || undefined
                    }
                  >
                    {collection.name}
                  </SelectItem>
                ))}
                {/* A slug the workspace no longer holds still routes — to the
                    workspace default — so it stays selected and says so rather
                    than leaving the trigger blank. */}
                {unknownCollection && (
                  <SelectItem
                    value={form.model_tier}
                    className="text-danger-ink"
                    hint="no longer exists — uses the workspace default"
                  >
                    {form.model_tier}
                  </SelectItem>
                )}
              </SelectContent>
            </Select>
            <p className="text-xs text-ink-3">
              {form.model_tier === NONE
                ? 'Routing off — uses the pinned model, or the workspace default.'
                : selectedCollection?.description ||
                  'Tries the collection’s models in order, starting with its default.'}
            </p>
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

          <label className="flex items-center justify-between gap-3 border-t border-line pt-3 text-sm text-ink">
            <span>
              Let it create helpers on the fly
              <span className="mt-0.5 block text-sm text-ink-3">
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
      </Disclosure>
    </div>
  );

  const pickers = (
    <>
      <PickerDialog
        isOpen={open === 'tool_ids'}
        onClose={() => setOpen(null)}
        adapter={toolPickerAdapter((agent?.tools ?? []).map((tool) => tool.mcp_server_id))}
        attached={form.tool_ids}
        onCommit={commit('tool_ids')}
        description="Only approved tools can be attached. Search, or browse by where they come from."
        autoExpandGroupId={autoExpandServerId}
        footerLeft={
          <span>
            Can’t find it?{' '}
            <button
              type="button"
              className="text-brand hover:underline"
              onClick={() => setMcpDrawerOpen(true)}
            >
              Connect an MCP server
            </button>{' '}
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
        autoStageOption={autoStageKnowledge}
        footerLeft={
          <span>
            Don’t see it?{' '}
            <button
              type="button"
              className="text-brand hover:underline"
              onClick={() => setKnowledgeDrawerOpen(true)}
            >
              Create a new knowledge base
            </button>
          </span>
        }
      />
      <PickerDialog
        isOpen={open === 'policy_ids'}
        onClose={() => setOpen(null)}
        adapter={catalogPickerAdapter({
          noun: 'policy',
          plural: 'policies',
          keyPrefix: 'policies',
          options: policyOptions,
        })}
        attached={form.policy_ids}
        onCommit={commit('policy_ids')}
        title="Add policies"
        description="Optional guidance this agent follows — mandatory policies always apply and aren’t listed here."
      />
    </>
  );

  const drawers = (
    <>
      <NewPersonaDrawer
        isOpen={personaDrawerOpen}
        onClose={() => setPersonaDrawerOpen(false)}
        onCreated={(persona) => {
          set('persona_id', persona.id);
          setPersonaDrawerOpen(false);
        }}
      />
      <NewModelProfileDrawer
        isOpen={modelDrawerOpen}
        onClose={() => setModelDrawerOpen(false)}
        onCreated={(profile) => {
          set('model_profile_id', profile.id);
          setModelDrawerOpen(false);
        }}
      />
      <NewKnowledgeBaseDrawer
        isOpen={knowledgeDrawerOpen}
        onClose={() => setKnowledgeDrawerOpen(false)}
        onCreated={(kb) => {
          setAutoStageKnowledge({ id: kb.id, name: kb.name, detail: kb.description || undefined });
          setKnowledgeDrawerOpen(false);
        }}
      />
      <ConnectMcpServerDrawer
        isOpen={mcpDrawerOpen}
        onClose={() => setMcpDrawerOpen(false)}
        onConnected={(serverId) => {
          setAutoExpandServerId(serverId);
          setMcpDrawerOpen(false);
        }}
      />
    </>
  );

  return (
    <>
      {sections}
      {pickers}
      {drawers}
    </>
  );
}
