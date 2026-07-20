/**
 * The six workspace catalogs an agent (or crew member) attaches from: models,
 * personas, policies, skills, tools, knowledge bases. Extracted from the inline
 * `useQuery` calls in `AgentDetailPage` (Task 1.1) so the member inspector and
 * canvas config drawer read the same catalogs.
 *
 * The query keys are kept EXACTLY as they were (`['models']`, `['tools']`, …):
 * `AgentReadthrough` refreshes on key identity, and a drawer save invalidates
 * `['agent', id]` — the read-through refresh trick depends on that.
 */

import { useQuery } from '@tanstack/react-query';

import { listKnowledgeBases } from '../../lib/knowledge';
import { listModelProfiles } from '../../lib/models';
import { listPersonas } from '../../lib/personas';
import { listPolicies } from '../../lib/policies';
import { listSkills } from '../../lib/skills';
import { listTools } from '../../lib/tools';

export function useAttachmentCatalogs() {
  const models = useQuery({ queryKey: ['models'], queryFn: listModelProfiles });
  const personas = useQuery({ queryKey: ['personas'], queryFn: listPersonas });
  const policies = useQuery({ queryKey: ['policies'], queryFn: listPolicies });
  const skills = useQuery({ queryKey: ['skills'], queryFn: listSkills });
  const tools = useQuery({ queryKey: ['tools'], queryFn: () => listTools() });
  const knowledgeBases = useQuery({ queryKey: ['knowledge-bases'], queryFn: listKnowledgeBases });
  return { models, personas, policies, skills, tools, knowledgeBases };
}
