/**
 * A titled card wrapping one attachment/config section on the agent page, the
 * member inspector, or the canvas config drawer. Extracted verbatim from
 * `AgentDetailPage` (Task 1.1). The `anchorId` mechanism (scroll-mt clears the
 * sticky header) is what the read-through tiles / config drawer scroll to.
 */

export function Section({
  title,
  hint,
  anchorId,
  children,
}: {
  title: string;
  hint?: string;
  /** The section the read-through tiles / config drawer scroll to (scroll-mt
   *  clears the sticky page header). */
  anchorId?: string;
  children: React.ReactNode;
}) {
  return (
    <div
      id={anchorId}
      className="scroll-mt-20 rounded border border-hairline bg-surface p-5 shadow-card"
    >
      <div className="mb-3 flex items-baseline justify-between">
        <h2 className="text-[14px] font-semibold text-ink">{title}</h2>
        {hint && <span className="text-[12px] text-ink-3">{hint}</span>}
      </div>
      {children}
    </div>
  );
}
