/**
 * Where the editor's side panel sits, and who is in it.
 *
 * Workflow-v3 phase 1 (T1.1) replaced the fixed 320/380px inspector column with
 * an **expanded panel**: when a step is selected the inspector covers the
 * editor and stops `INSPECTOR_PEEK_PX` short of its left edge, so a strip of the
 * workflow stays visible underneath. The strip plus the panel's shadow is the
 * whole "I am on a panel over my workflow" cue — without it the panel reads as a
 * page you navigated to, which is the complaint against Make's modal dialogs.
 *
 * The rest of the cell's occupants (composer chat, crew chat, member inspector,
 * agent config) keep the docked column they have always had. Phase 1's subject
 * is the node inspector; widening a chat panel to full width would be a
 * different decision with none of the research behind it.
 *
 * `sidePanelOccupant` is the one place that decides which of them holds the
 * cell, because two callers need the same answer for different reasons:
 * `EditorSidePanel` renders that occupant, and `FlowCanvas` drops the grid's
 * panel column when the occupant is the expanded inspector (otherwise closing
 * the panel would leave a 320px band of nothing beside the canvas).
 */

/** How much workflow stays visible to the left of the expanded panel. Enough to
 *  read as "there is a canvas under this" and to click a neighbouring step; not
 *  enough to pretend the canvas is usable while you configure. */
export const INSPECTOR_PEEK_PX = 88;

/** The peek, as the utilities that place the panel. Below `lg` (1024px — the
 *  portrait-tablet break) there is no room to give away, so the panel goes
 *  full-width and becomes an overlay sheet with a scrim instead.
 *  Kept beside the constant, and tested against it, because Tailwind needs the
 *  literal in the class string. */
export const INSPECTOR_PEEK_CLASS = 'left-[88px] max-lg:left-0';

export type SidePanelOccupant =
  /** An agent's config facet (crew), pre-empting everything. */
  | 'config'
  /** A selected crew member's inspector. */
  | 'member'
  /** The node inspector, with a step selected — the expanded panel. */
  | 'node'
  /** The node inspector's "select a step" placeholder, docked as before. */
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

/** True when the inspector is the expanded panel rather than a column: it
 *  overlays the canvas, so the grid must not also reserve a column for it. */
export function isExpandedInspector(occupant: SidePanelOccupant): boolean {
  return occupant === 'node';
}
