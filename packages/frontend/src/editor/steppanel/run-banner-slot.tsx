/**
 * Step Workbench 5.4 (D10): the run banner's home in the drawer.
 *
 * `StepRunBanner` is built inside `ParamPanel`, because its links (the failing
 * field, the failing code line) act on that panel's own refs. In the drawer,
 * ParamPanel is the Settings pane, but a run's outcome belongs with its output.
 * So the drawer offers a slot at the top of the Output pane and ParamPanel
 * portals the banner into it, keeping its callbacks where they are. With the
 * Output pane collapsed there is no slot, and the banner stays inline.
 */

import { type ReactNode, createContext, useContext } from 'react';
import { createPortal } from 'react-dom';

export const RunBannerSlotContext = createContext<HTMLElement | null>(null);

export function InRunBannerSlot({ children }: { children: ReactNode }) {
  const slot = useContext(RunBannerSlotContext);
  return slot ? createPortal(children, slot) : <>{children}</>;
}
