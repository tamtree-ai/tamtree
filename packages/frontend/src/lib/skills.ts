/**
 * Skills API mirrors (P4.8): `/api/skills` CRUD. Reusable prompt modules written
 * as SKILL.md, scanned before agents can attach them. Field names match the
 * server's Pydantic models — the JSON is the contract.
 */

import { api } from './api';

export interface ScanFinding {
  rule: string;
  detail: string;
}

export interface Skill {
  id: string;
  name: string;
  description: string;
  content_md: string;
  version: number;
  skill_version_id: string;
  scan_status: 'pending' | 'clean' | 'quarantined';
  scan_findings: ScanFinding[];
  created_at: string;
  updated_at: string;
}

export interface SkillCreate {
  content_md: string;
}

export interface SkillUpdate {
  content_md: string;
}

export const listSkills = () => api<{ items: Skill[] }>('/api/skills');

export const createSkill = (body: SkillCreate) =>
  api<Skill>('/api/skills', { method: 'POST', body });

export const updateSkill = (id: string, body: SkillUpdate) =>
  api<Skill>(`/api/skills/${id}`, { method: 'PATCH', body });

export const deleteSkill = (id: string) =>
  api<void>(`/api/skills/${id}`, { method: 'DELETE' });
