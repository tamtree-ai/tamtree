/**
 * The stack of run-level banners above the split — **the approval first, then
 * the failure** — on whichever surface is drawing the run.
 *
 * Two banners rather than one slot, and two rather than a list, for the reason
 * `RunBody` recorded when it took its second one: a run is parked *or* it has
 * failed, never both, but that exclusivity belongs to the run model and not to
 * this component. Naming them separately is what fixes the **order** in one
 * place — the question the run is asking outranks the verdict on why it
 * stopped, and before this the two surfaces each stated that order themselves.
 *
 * Renders nothing when it is given nothing, so a caller may drop it into a
 * `gap`-spaced column unconditionally without paying a gap for an empty box.
 */

export interface RunBannerStripProps {
  approval?: React.ReactNode;
  failure?: React.ReactNode;
  /**
   * The drawer's strip: capped, scrolling, and ruled off from the tree below.
   *
   * `max-h-[50%]` + `overflow-auto` from measuring rather than taste. The docked
   * drawer opens at 270px (`DRAWER_DEFAULT_PX`), which is 229px of body; a dense
   * failure banner at its fullest — verdict, lead, blast radius, ref and code —
   * measures ~98px, and 8px of strip padding above and below puts it at ~114px.
   * The cap sits just clear of that, so it **binds only once the reader unfolds
   * the traceback** and never clips a banner that is merely doing its job. A
   * first pass at 45% clipped exactly that banner and made it scroll to read,
   * which is worse than either.
   *
   * A failure banner carrying an unfolded traceback can outgrow the drawer, and
   * a banner that pushes the tree off the bottom answers "whose fault" by hiding
   * "where".
   *
   * The page needs none of it: it is a column that scrolls, so the banner is
   * simply the thing above the tiles.
   */
  capped?: boolean;
}

export function RunBannerStrip({ approval, failure, capped }: RunBannerStripProps) {
  if (!approval && !failure) return null;
  return capped ? (
    <div className="max-h-[50%] shrink-0 space-y-2 overflow-auto border-b border-line p-2">
      {approval}
      {failure}
    </div>
  ) : (
    /* `gap-5` is `RUN_PAGE_WRAPPER`'s own rhythm, so a strip holding one banner
       measures the same as the bare banner it replaced. */
    <div className="flex flex-col gap-5">
      {approval}
      {failure}
    </div>
  );
}
