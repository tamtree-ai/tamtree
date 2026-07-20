/**
 * inspector-focus — where a member read-through tile lands when the facet is
 * the member's own (Task 3.3). An inherited facet opens the agent config
 * drawer; an inline one has no page behind it, so the tile instead scrolls the
 * member inspector to the control that edits it and flashes it, which is the
 * in-canvas equivalent of the drawer's scroll-to-anchor.
 *
 * Pure DOM, React-free (IM5): the mapping and the scroll/flash are unit-tested
 * here so `MemberInspector` only has to render the ids and fire the effect.
 */

import type { MemberFacet } from './member-readthrough';

/** The DOM id `MemberInspector` renders on each facet's control group. Sibling
 *  of `AGENT_SECTION_ANCHORS` — same "a tile can never point at a control that
 *  isn't there" guarantee, enforced by the record's key type. */
export const MEMBER_FACET_ANCHORS: Record<MemberFacet, string> = {
  model: 'member-model',
  tools: 'member-tools',
  skills: 'member-skills',
  persona: 'member-persona',
  guardrails: 'member-guardrails',
};

/** How long the flash lingers. Long enough to catch the eye after the scroll
 *  settles, short enough not to read as a selected state. */
export const FACET_FLASH_MS = 1200;

/** The class that draws the flash ring (`tamtree.css` utility set). */
export const FACET_FLASH_CLASS = 'ring-[3px]';
const FACET_FLASH_CLASSES = [FACET_FLASH_CLASS, 'ring-brand-soft-2', 'rounded-[10px]'];

/**
 * Scroll the member inspector to `facet` and flash it. Returns the element it
 * acted on, or `null` when the control is not mounted — a caller that hasn't
 * rendered the inspector yet is a no-op, never a throw.
 *
 * The returned cleanup-safe timer id is cleared by re-entering: a second
 * activation while the first flash is still running restarts it rather than
 * leaving a stale `setTimeout` to strip the class mid-flash.
 */
export function focusMemberFacet(
  facet: MemberFacet,
  root: ParentNode | null = typeof document === 'undefined' ? null : document,
): HTMLElement | null {
  const element = root?.querySelector<HTMLElement>(`#${MEMBER_FACET_ANCHORS[facet]}`) ?? null;
  if (!element) return null;
  element.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  element.classList.add(...FACET_FLASH_CLASSES);
  const previous = flashTimers.get(element);
  if (previous !== undefined) clearTimeout(previous);
  flashTimers.set(
    element,
    setTimeout(() => {
      element.classList.remove(...FACET_FLASH_CLASSES);
      flashTimers.delete(element);
    }, FACET_FLASH_MS),
  );
  return element;
}

/** Per-element flash timers, so re-activating a facet restarts its flash. */
const flashTimers = new WeakMap<HTMLElement, ReturnType<typeof setTimeout>>();
