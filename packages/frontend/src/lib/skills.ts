/**
 * Skills API mirrors (P4.8 + the v1.1 skills workstream): `/api/skills` CRUD,
 * version history and restore. Reusable prompt modules written as SKILL.md,
 * scanned before agents can attach them. Field names match the server's
 * Pydantic models — the JSON is the contract.
 *
 * Only the endpoints this UI actually consumes are mirrored here. The
 * generate/refine/import/upstream endpoints exist server-side and get their
 * mirrors when the dialogs that call them land.
 */

import { api } from './api';

/** `block` quarantines; `warn`/`info` are advisory and never affect
 *  `scan_status` (D-SK3). Older stored findings carry no severity and the
 *  server defaults them to `block`, which is what they were. */
export type FindingSeverity = 'block' | 'warn' | 'info';

export interface ScanFinding {
  rule: string;
  detail: string;
  severity: FindingSeverity;
}

export type ScanStatus = 'pending' | 'clean' | 'quarantined';

export type SkillSourceKind = 'inline' | 'git' | 'upload' | 'paste' | 'template' | 'generated';

export type UpstreamState = 'unknown' | 'current' | 'update_available';

/** Where a skill came from (D-SK4). `null` on skills created before provenance
 *  was recorded — read as `inline`, because that is all we honestly know. */
export interface SkillSource {
  kind: SkillSourceKind;
  repo_url: string | null;
  repo_ref: string | null;
  repo_path: string | null;
  upstream_state: UpstreamState;
  last_checked_at: string | null;
}

export interface Skill {
  id: string;
  name: string;
  description: string;
  content_md: string;
  version: number;
  skill_version_id: string;
  scan_status: ScanStatus;
  scan_findings: ScanFinding[];
  created_at: string;
  updated_at: string;
  /** Agents whose *published* version pins one of this skill's versions. */
  attached_agents: number;
  source: SkillSource | null;
}

export interface SkillVersionSummary {
  version: number;
  skill_version_id: string;
  description: string;
  scan_status: ScanStatus;
  created_at: string;
  is_active: boolean;
}

export interface SkillVersionDetail extends SkillVersionSummary {
  content_md: string;
  scan_findings: ScanFinding[];
}

export interface SkillCreate {
  content_md: string;
  /** Client-declarable origins only — `git`/`template` are server-set, so a
   *  client can never forge a "from Git" trust cue (the server 422s). */
  origin?: Exclude<SkillSourceKind, 'git' | 'template'>;
}

export interface SkillUpdate {
  content_md: string;
}

export const listSkills = () => api<{ items: Skill[] }>('/api/skills');

export const createSkill = (body: SkillCreate) =>
  api<Skill>('/api/skills', { method: 'POST', body });

export const updateSkill = (id: string, body: SkillUpdate) =>
  api<Skill>(`/api/skills/${id}`, { method: 'PATCH', body });

export const deleteSkill = (id: string) => api<void>(`/api/skills/${id}`, { method: 'DELETE' });

export const listSkillVersions = (id: string) =>
  api<{ items: SkillVersionSummary[] }>(`/api/skills/${id}/versions`);

export const getSkillVersion = (id: string, version: number) =>
  api<SkillVersionDetail>(`/api/skills/${id}/versions/${version}`);

export const restoreSkillVersion = (id: string, version: number) =>
  api<Skill>(`/api/skills/${id}/versions/${version}/restore`, { method: 'POST' });
