/**
 * Workbench redesign UX1 (S1, V1, V2): which scale the step panel is drawn at.
 *
 * The same `ParamPanel` renders in two places. Docked beside the canvas it is a
 * 360–560px inspector, and C4's dense scale — framed cards, 13px card titles,
 * 11px hints — is what fits. In the step workbench it is the middle pane of a
 * drawer as wide as the editor, read by someone configuring a step for the
 * first time, and that scale reads as fine print in boxes inside boxes.
 *
 * `workbench` draws the body as flat sections with 16px titles and dividers,
 * 13px help text and a wider gutter. Nothing is added or removed: only the
 * drawing changes, so a component asks the scale rather than taking a prop
 * threaded through every card.
 */
import { createContext, useContext } from 'react';

export type PanelScale = 'panel' | 'workbench';

export const PanelScaleContext = createContext<PanelScale>('panel');

export function usePanelScale(): PanelScale {
  return useContext(PanelScaleContext);
}
