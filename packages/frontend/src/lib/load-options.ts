/**
 * The `load_options_method` registry's first real entries (Phase 3).
 *
 * A manifest naming a method the frontend does not know already degrades to an
 * empty select rather than throwing, so this file is purely additive — nothing
 * that existed before it behaves differently.
 *
 * It lives apart from `paramFields.tsx` and mutates the registry at module load
 * because the alternative is a cycle: the loaders need the API clients, and a
 * page that imports a field control would then import itself back through them.
 * Imported once from the app root; importing it twice is harmless (assignment,
 * not append).
 */
import { LOAD_OPTIONS_METHODS } from '../components/fields/paramFields';
import { detectorCopy, listGuardrails } from './guardrails';
import { listKnowledgeBases } from './knowledge';

/** `Search Knowledge`'s knowledge-base picker. */
LOAD_OPTIONS_METHODS.knowledge_bases = async () => {
  const { items } = await listKnowledgeBases();
  return items.map((kb) => ({ value: kb.id, label: kb.name }));
};

/**
 * `Check`'s detector picker.
 *
 * `/api/guardrails` returns *every registered detector* with its effective
 * view, not only the ones a workspace has overridden — which is the whole
 * reason this param is dynamic rather than a static option list: an installed
 * plugin's check appears in the node with no frontend change. `detectorCopy`
 * gives the plain-language name and falls back to the slug for exactly that
 * case, so a new detector degrades to something readable instead of vanishing.
 */
LOAD_OPTIONS_METHODS.guardrail_detectors = async () => {
  const { items } = await listGuardrails();
  return items.map((rule) => ({ value: rule.detector, label: detectorCopy(rule.detector).name }));
};

export {};
