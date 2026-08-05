/**
 * Agentic AI — a **curated collection**, not a category.
 *
 * The agent story spans four of the nine categories (AI, Knowledge, Human,
 * Flow), so no single category can tell it: someone looking for "how do I build
 * an agent here" would have to already know that Search Knowledge and Approval
 * are part of the answer. The collection tells it in narrative order instead —
 * the agents themselves, then how they reason, then what grounds them, then
 * what keeps them safe.
 *
 * Three things this deliberately is not:
 *
 * - **Not a category.** Every member keeps its real category everywhere else,
 *   and the UI labels this "curated" so nobody reads it as taxonomy the product
 *   doesn't have. Members carry a ✦ mark in the other views, so you can see the
 *   agentic surface spread across the library rather than fenced off in it.
 * - **Not a source of truth about what exists.** Membership is a list of type
 *   names; the *manifests* decide what is real. An entry that doesn't resolve
 *   is skipped silently — a workspace without the AI plugin installed shows a
 *   shorter collection, not a broken one.
 * - **Not ordered by anything derivable.** This is the one piece of static
 *   frontend data the plan allows, precisely because the order is editorial.
 */

/** The chapters, in the order they are meant to be read. */
export const AGENTIC_CHAPTERS = ['Agents', 'Reasoning', 'Grounding', 'Safety & people'] as const;

export type AgenticChapter = (typeof AGENTIC_CHAPTERS)[number];

/** Type name → chapter. Order within a chapter follows this object's order. */
export const AGENTIC_MEMBERS: Record<string, AgenticChapter> = {
  // The agents themselves — one agent, a whole crew, or a crew as one step.
  'tamtree.agent': 'Agents',
  'tamtree.agent_step': 'Agents',
  'tamtree.crew': 'Agents',
  // How they think.
  'tamtree.llm_chat': 'Reasoning',
  'tamtree.classify': 'Reasoning',
  'tamtree.extract': 'Reasoning',
  // What they think *about* — the difference between an agent and a chatbot.
  'tamtree.retrieve': 'Grounding',
  'tamtree.embed': 'Grounding',
  // What stops them doing something you'd rather they didn't.
  'tamtree.check': 'Safety & people',
  'tamtree.approval': 'Safety & people',
};

export function isAgentic(typeName: string): boolean {
  return typeName in AGENTIC_MEMBERS;
}

export function agenticChapter(typeName: string): AgenticChapter | undefined {
  return AGENTIC_MEMBERS[typeName];
}

/**
 * The collection, resolved against what is actually registered and grouped into
 * its chapters. Entries with no manifest are dropped; a chapter left with no
 * members is dropped too, so the UI never renders an empty heading.
 */
export function agenticSections<T extends { name: string }>(
  manifests: Iterable<T>,
): [AgenticChapter, T[]][] {
  const byName = new Map<string, T>();
  for (const manifest of manifests) byName.set(manifest.name, manifest);

  const buckets = new Map<AgenticChapter, T[]>();
  for (const [typeName, chapter] of Object.entries(AGENTIC_MEMBERS)) {
    const manifest = byName.get(typeName);
    if (!manifest) continue; // plugin not installed — a shorter list, not a hole
    const bucket = buckets.get(chapter) ?? [];
    bucket.push(manifest);
    buckets.set(chapter, bucket);
  }
  return AGENTIC_CHAPTERS.filter((chapter) => buckets.has(chapter)).map((chapter) => [
    chapter,
    buckets.get(chapter)!,
  ]);
}
