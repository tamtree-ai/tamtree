/**
 * projection-ids — the id prefixes that mark a node as editor-side only.
 *
 * A leaf module with no imports, and that is the whole point. `graphToFlow`
 * has to strip every projection before serializing (IC1), and each projection
 * needs the graph types `convert.ts` owns — so the predicate cannot live in
 * either without a cycle. It lives here, and both projections re-export their
 * own half so callers still read `members-projection`/`subflow-projection`.
 *
 * Real node ids are minted as `{base}_{n}` (`convert.ts::newNodeInstance`) and
 * can never carry a prefix, which is what lets the strip work on ids alone
 * rather than on how the canvas happened to merge the display graph.
 */

/** Synthetic crew-member node / delegate edge (`members-projection.ts`). */
export function isSyntheticMemberId(id: string): boolean {
  return id.startsWith('member:') || id.startsWith('delegate:');
}

/** A real crew member tile — not the dashed ghost, not a delegate edge.
 *
 *  Ghost ids are `member:{agent}:ghost` so `isSyntheticMemberId` matches them
 *  (they must never serialize). Double-click / "open the panel" must not: a
 *  ghost has no member behind it, and routing it through `openNodePanel` would
 *  select an id the inspector cannot resolve. */
export function isCrewMemberNodeId(id: string): boolean {
  if (!id.startsWith('member:')) return false;
  const idx = id.lastIndexOf(':');
  if (idx < 'member:'.length) return false;
  return /^\d+$/.test(id.slice(idx + 1));
}

/** Projected sub-workflow child node / edge (`subflow-projection.ts`). */
export function isSubflowProjectionId(id: string): boolean {
  return id.startsWith('sub:') || id.startsWith('subedge:');
}

/**
 * Anything that must never reach `definition.nodes`.
 *
 * Every projection belongs here. A second one that adds its prefix to only its
 * own predicate and not to this is how a synthetic node ends up saved into
 * somebody's flow.
 */
export function isProjectedId(id: string): boolean {
  return isSyntheticMemberId(id) || isSubflowProjectionId(id);
}
