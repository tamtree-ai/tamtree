/**
 * member-capabilities — the derivation + edit rules for a crew member's
 * capabilities: tools and skills (CW-MC 1.3), and the agent reference plus
 * persona/policy slots (CW-MC 2.2/2.3). Shared by the member inspector, the
 * member node chips and the editor lint so all three agree on one answer.
 *
 * Pure and React-free (IC5): member records in, ids / counts / patches out.
 *
 * ## Why patches rather than a second mutation surface
 *
 * The plan named these `toggleMemberTool(members, idx, toolId)`. They instead
 * take ONE member and return a `Partial<MemberRecord>` patch, which the caller
 * commits through `applyMemberEdit` (`members-projection.ts`). That keeps the
 * IC4 one-member-changed law where it already lives and is already
 * property-tested, instead of splicing the members array in a second place that
 * could drift from it. The law the plan asked for holds by construction.
 *
 * ## Precedence — mirrors the runtime, byte for byte
 *
 * `harness.py::_resolve_member_tool_ids` treats a **non-empty** `tool_ids` as
 * authoritative and ignores that member's legacy `tools` dicts; a member whose
 * `tool_ids` is absent or EMPTY falls back to its `tools` dicts. Everything here
 * follows that same rule — a count the canvas shows is the count the run binds.
 *
 * That fallback is also why `switchToPickerTools` clears `tools` in the same
 * patch: without it, a picker-managed member who unchecks their last tool would
 * land on `tool_ids: []` and silently resurrect the legacy dicts underneath.
 */

import type { MemberRecord } from './members-projection';

/** Ids stored on a member key, keeping only strings — member JSON is
 *  hand-editable, so a stray non-string must not become a picker row or crash a
 *  render (the runtime skips it too). */
function stringIds(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === 'string') : [];
}

function isNonEmptyArray(value: unknown): boolean {
  return Array.isArray(value) && value.length > 0;
}

/** The member's picker-managed tool ids (empty when it is legacy-managed). */
export function memberToolIds(member: MemberRecord): string[] {
  return stringIds(member.tool_ids);
}

/** The member's skill_version_ids. */
export function memberSkillIds(member: MemberRecord): string[] {
  return stringIds(member.skills);
}

/**
 * True when this member's tools are still the old inline `ToolSpec` dicts — it
 * has `tools` entries and no `tool_ids` to override them. The inspector disables
 * the tools picker for these and offers the one-click switch instead: silently
 * rewriting hand-authored JSON is exactly the surprise IC7 forbids.
 */
export function hasLegacyTools(member: MemberRecord): boolean {
  return !isNonEmptyArray(member.tool_ids) && isNonEmptyArray(member.tools);
}

/** True when `skills` holds anything other than skill_version_id strings — the
 *  same "don't touch what you don't understand" guard as `hasLegacyTools`, so a
 *  toggle can never drop an entry this editor failed to model. */
export function hasUnreadableSkills(member: MemberRecord): boolean {
  return (
    Array.isArray(member.skills) && member.skills.some((item) => typeof item !== 'string')
  );
}

/** Tools bound at run time: `tool_ids` when non-empty, else the legacy dicts —
 *  the runtime's precedence rule, so the chip never overstates the crew. */
export function memberToolCount(member: MemberRecord): number {
  const ids = member.tool_ids;
  if (isNonEmptyArray(ids)) return (ids as unknown[]).length;
  return Array.isArray(member.tools) ? member.tools.length : 0;
}

export function memberSkillCount(member: MemberRecord): number {
  return Array.isArray(member.skills) ? member.skills.length : 0;
}

function toggle(ids: string[], id: string): string[] {
  return ids.includes(id) ? ids.filter((item) => item !== id) : [...ids, id];
}

/** Patch that adds/removes one tool id. Attach order is authoring order (the
 *  resolver preserves the given order), so a newly checked tool appends. */
export function toggleToolPatch(member: MemberRecord, toolId: string): Partial<MemberRecord> {
  return { tool_ids: toggle(memberToolIds(member), toolId) };
}

export function toggleSkillPatch(member: MemberRecord, skillId: string): Partial<MemberRecord> {
  return { skills: toggle(memberSkillIds(member), skillId) };
}

/** Patch that appends several tool ids at once — what the picker commits when a
 *  user stages a few and hits "Add". Toggling them one at a time would compute
 *  every patch from the same pre-commit member and keep only the last. Ids
 *  already attached are skipped rather than duplicated. */
export function attachToolsPatch(
  member: MemberRecord,
  toolIds: readonly string[],
): Partial<MemberRecord> {
  const current = memberToolIds(member);
  return { tool_ids: [...current, ...toolIds.filter((id) => !current.includes(id))] };
}

/** The catalog ids behind a legacy member's `tools` dicts — what the switch
 *  below can carry over. A dict with no `id`, or an id the workspace catalog no
 *  longer has, is dropped: the switch may only produce ids that resolve. */
export function legacyToolIdsInCatalog(member: MemberRecord, catalogToolIds: Iterable<string>): string[] {
  const known = new Map<string, string>();
  for (const id of catalogToolIds) known.set(id.toLowerCase(), id);
  const carried: string[] = [];
  for (const entry of Array.isArray(member.tools) ? member.tools : []) {
    const raw = (entry as { id?: unknown } | null)?.id;
    if (typeof raw !== 'string') continue;
    const canonical = known.get(raw.toLowerCase());
    if (canonical && !carried.includes(canonical)) carried.push(canonical);
  }
  return carried;
}

/**
 * Patch for "Switch to picker-managed tools": the legacy dicts become catalog
 * ids and the dicts are cleared, so the catalog is authoritative from here on
 * (a tool later flagged side-effecting starts parking on approval with no flow
 * edit — the DoD-2 promise). Dropping a dict whose tool is gone from the catalog
 * is the point: it could not have run anyway.
 */
export function switchToPickerTools(
  member: MemberRecord,
  catalogToolIds: Iterable<string>,
): Partial<MemberRecord> {
  return { tool_ids: legacyToolIdsInCatalog(member, catalogToolIds), tools: [] };
}

/** How many of a legacy member's tools the switch would NOT carry over — the
 *  number the confirm dialog has to be honest about. */
export function legacyToolsLostOnSwitch(
  member: MemberRecord,
  catalogToolIds: Iterable<string>,
): number {
  const total = Array.isArray(member.tools) ? member.tools.length : 0;
  return Math.max(0, total - legacyToolIdsInCatalog(member, catalogToolIds).length);
}

// -- CW-MC 2.2/2.3: agent reference + prompt-slot facets ----------------------

/** The published agent this member is based on, if any (CW-MC 2.2). */
export function memberAgentId(member: MemberRecord): string | null {
  return typeof member.agent_id === 'string' && member.agent_id.trim() ? member.agent_id : null;
}

/** The member's own policy attachments (slot ②). */
export function memberPolicyIds(member: MemberRecord): string[] {
  return stringIds(member.policy_ids);
}

/** The member's own persona (slot ①), or null. */
export function memberPersonaId(member: MemberRecord): string | null {
  return typeof member.persona_id === 'string' && member.persona_id.trim()
    ? member.persona_id
    : null;
}

export function togglePolicyPatch(member: MemberRecord, policyId: string): Partial<MemberRecord> {
  return { policy_ids: toggle(memberPolicyIds(member), policyId) };
}

/** Set or clear the member's persona. Clearing writes an empty string rather
 *  than removing the key — `applyMemberEdit` overlays, it cannot delete — and
 *  the runtime treats a blank id as "no persona". */
export function setPersonaPatch(personaId: string | null): Partial<MemberRecord> {
  return { persona_id: personaId ?? '' };
}

/** Set or clear the member's agent reference (same blanking rule). */
export function setAgentPatch(agentId: string | null): Partial<MemberRecord> {
  return { agent_id: agentId ?? '' };
}
