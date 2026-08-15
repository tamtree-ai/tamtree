/**
 * Where the editor's side panel sits, and who is in it.
 *
 * The node inspector is a **docked column**. With a step selected it takes its
 * own grid track on the right and everything else — toolbar, canvas, the rail
 * above it — is pushed left to make room for it. Nothing is laid over the
 * workflow: the canvas keeps every pixel the panel is not using, stays live,
 * and re-fits into the narrower column instead of hiding under a sheet.
 *
 * This replaces workflow-v3 T1.1's *expanded* panel, which covered the editor
 * and left an 88px peek of canvas down the left edge. The peek was meant to say
 * "there is a workflow under this"; in practice a panel wide enough to swallow
 * the canvas made configuring one step feel like leaving the workflow, which is
 * the complaint T1.1 itself raised against Make's modal dialogs. A column you
 * can see the whole graph beside says the same thing without the trade.
 *
 * `sidePanelOccupant` is the one place that decides which of the cell's
 * occupants (node inspector, composer/crew chat, member inspector, agent
 * config) holds it, because two callers need the same answer for different
 * reasons: `EditorSidePanel` renders that occupant, and `FlowCanvas` sizes the
 * grid's panel track from it — the inspector's track is its own width, the
 * chat dock's is the dock's.
 */

/** The inspector's width: about three tenths of the screen, floored and capped.
 *  A step's form is a column of labelled fields with code editors, key/value
 *  rows and schema builders among them — below ~360px those stop fitting, and
 *  past ~560px a text input runs so far from its label that the extra width
 *  costs more than it gives.
 *
 *  The floor is that 360px plus `INSPECTOR_INSET_PX` on both sides: the panel
 *  is a card floating inside this column, so the column is always wider than
 *  the form it carries. Floor the column at the form's own minimum instead and
 *  the inset eats into it, which is how a "minimum" quietly stops being one.
 *
 *  `vw`, not `%`: the panel sits in an `auto` grid track that is sized *by* the
 *  panel, so a percentage width would be resolving against the thing it is
 *  deciding. The viewport is the fixed reference — and a share of the screen is
 *  what this is meant to be. */
/** The gap between the card and the edges of its column, per side — the inset
 *  that lets the panel read as a thing laid on the editor rather than a wall
 *  built at its edge. Applied as `p-6` where the card is rendered; named here
 *  because the width floor is derived from it.
 *
 *  It is also the inset every *other* floating thing in the editor uses: the
 *  focus-mode toolbar pills, the identity pill, the banners. They and the panel
 *  are all objects laid on the same ground, and three of them starting 12px
 *  down while the fourth starts 24px down reads as one of them having slipped.
 *  `FLOAT_INSET_CLASS` is that number as the utilities, since Tailwind needs
 *  the literal. */
export const INSPECTOR_INSET_PX = 24;

/** The top edge every floating section shares. */
export const FLOAT_TOP_CLASS = 'top-6';

/** The narrowest and widest the *form* is designed to work at. The column's own
 *  bounds are these plus the card's inset on both sides — see above. */
export const INSPECTOR_FORM_MIN_PX = 360;
export const INSPECTOR_FORM_MAX_PX = 560;

export const INSPECTOR_MIN_PX = INSPECTOR_FORM_MIN_PX + 2 * INSPECTOR_INSET_PX;
export const INSPECTOR_MAX_PX = INSPECTOR_FORM_MAX_PX + 2 * INSPECTOR_INSET_PX;
export const INSPECTOR_VW = 30;

/** The width as the utility that applies it, via the `--inspector-w` custom
 *  property `editor/tokens.css` defines. The property rather than the literal
 *  because two things need the same number and neither can read the other: this
 *  class, and the drawer keyframe that opens from zero to it — a keyframe
 *  cannot interpolate to a value it does not name.
 *  `inspector-layout.test.ts` holds the CSS declaration to these constants. */
export const INSPECTOR_WIDTH_CLASS = 'w-[var(--inspector-w)]';

/** The drawer opening from nothing. A transition cannot animate an element that
 *  mounts already open, so arrival is a keyframe and every later open/close is
 *  the `transition-[width]` beside it — two mechanisms, one motion.
 *
 *  On `--motion-duration-short`, which is the token that names this exact job
 *  ("popup, tooltip, inspector swap"). It was `moderate` (350ms), and with the
 *  canvas waiting for the drawer before framing the step, opening the panel
 *  cost 550ms before anything settled. The canvas now moves *with* the drawer
 *  rather than after it, and at 200ms the whole thing lands in a single beat. */
export const INSPECTOR_DRAWER_CLASS =
  'animate-[inspectorDrawerIn_var(--motion-duration-short)_var(--motion-easing-standard)]';

/** The inspector's settled width for a given viewport width — the CSS `clamp`
 *  above, in JS.
 *
 *  The canvas needs this number at the instant a step is selected: it frames
 *  that step against the width it is *about* to have, so that the pan can run
 *  alongside the drawer instead of queueing behind it. Measuring the panel
 *  would measure a drawer mid-slide and answer for a layout that is gone a
 *  frame later; a pure function of the viewport is the one form of that number
 *  which is already true before the motion starts. */
export function inspectorWidthPx(viewportWidth: number): number {
  const share = (viewportWidth * INSPECTOR_VW) / 100;
  return Math.min(INSPECTOR_MAX_PX, Math.max(INSPECTOR_MIN_PX, share));
}

export type SidePanelOccupant =
  /** An agent's config facet (crew), pre-empting everything. */
  | 'config'
  /** A selected crew member's inspector. */
  | 'member'
  /** The node inspector, with a step selected — the docked step panel. */
  | 'node'
  /** The node inspector's "select a step" placeholder. */
  | 'node-empty'
  /** Composer / crew chat. */
  | 'chat';

export interface SidePanelState {
  configFacet: boolean;
  selectedMember: boolean;
  /** A pipeline/crew step is selected. */
  selectedNode: boolean;
  showCrewChat: boolean;
  showComposer: boolean;
}

/** Who holds the side-panel cell right now. Priority order, highest first:
 *  a config facet, a selected member, a selected step, then the chat panels.
 *  With no chat panel to fall back on the inspector holds the cell empty —
 *  that is the "select a step" placeholder, and it stays docked. */
export function sidePanelOccupant(state: SidePanelState): SidePanelOccupant {
  if (state.configFacet) return 'config';
  if (state.selectedMember) return 'member';
  if (state.selectedNode) return 'node';
  if (state.showCrewChat || state.showComposer) return 'chat';
  return 'node-empty';
}

/** True when the inspector holds the cell with a step selected — the step
 *  panel, which owns its own grid track at `INSPECTOR_WIDTH_CLASS` and can be
 *  closed. The placeholder (`node-empty`) is neither: it sits in the dock's
 *  track, and an empty state has nothing to close. */
export function isStepInspector(occupant: SidePanelOccupant): boolean {
  return occupant === 'node';
}
