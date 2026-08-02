/**
 * knowledge-nodes — which steps bind to a knowledge base, and what each one
 * says about the base it is bound to (P9.3, D-K11/D-K17).
 *
 * Pure and UI-free (IC5): node type and a resolved name in, a phrase out. Both
 * the canvas card and the inspector chip read from here, so "searches Support
 * docs" cannot come to mean one thing in one place and another in the other.
 *
 * **The membership list is the canvas's whole vector surface** (D-K17). A
 * workflow reaches vectors only through a knowledge base, so every step that
 * touches one is here and nothing else can be — if a future node needs adding,
 * that is the moment to check it takes a `kb_id` and not a model or a store.
 * `tamtree.knowledge_chunk` is deliberately absent: it splits text and never
 * names a base, which is exactly what lets it sit between two that do.
 */

/** How each KB-bound step reads on the canvas, given the base's name. Verbs
 *  rather than labels: the card already says what kind of step it is, and the
 *  question its second line answers is "on which base, doing what to it". */
const KB_BOUND: Record<string, (kbName: string) => string> = {
  'tamtree.knowledge_search': (kb) => `searches ${kb}`,
  'tamtree.knowledge_upsert': (kb) => `indexes into ${kb}`,
  // The P6.2 retrieve node reads through the same seam and binds the same way,
  // so it belongs to the group rather than being the odd one out in it.
  'tamtree.retrieve': (kb) => `searches ${kb}`,
};

export function isKnowledgeBound(nodeType: string): boolean {
  return nodeType in KB_BOUND;
}

/**
 * The card's second line for a KB-bound step, or `null` to leave whatever was
 * there (the category).
 *
 * `null` rather than a placeholder in both unresolved cases — no base chosen
 * yet, and a base whose name has not loaded (or no longer exists). A canvas is
 * read at a glance and mostly while something else is being done, so a line
 * that flickers through "no knowledge base" on every open, or reads
 * "indexes into …" over a stale name, costs more than the category it replaced.
 * The inspector says all three states out loud, which is where someone who is
 * actually configuring the step is looking.
 */
export function knowledgeSubtitle(
  nodeType: string,
  kbId: unknown,
  kbNames: ReadonlyMap<string, string>,
): string | null {
  const phrase = KB_BOUND[nodeType];
  if (!phrase) return null;
  const id = typeof kbId === 'string' ? kbId.trim() : '';
  if (!id) return null;
  const name = kbNames.get(id);
  return name ? phrase(name) : null;
}
