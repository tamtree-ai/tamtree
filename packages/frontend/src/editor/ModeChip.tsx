/**
 * ModeChip — the toolbar's status chip outside the draft (toolbar-modes TB6).
 *
 * In the draft the bar's chip is live status; on a run's data, a run as it
 * ran, or a published version, it says which of those the canvas is instead
 * (design rule 1, "Left: where you are"). It wears the mode band's colour, so
 * the chip and the band under the bar read as one statement.
 *
 * Test case mode has its own chip — `TestsMenu`, which switches cases — so it
 * is not one of these.
 */

import { Eye, History } from 'lucide-react';

import { cn } from '../lib/utils';
import type { CanvasMode } from './CanvasModeStrip';

export type ModeChipMode = Extract<CanvasMode, { kind: 'run-data' | 'run-view' | 'version-view' }>;

/** "published 12 Oct" — the date only; the band carries who. */
function publishedOn(at: string | null): string | null {
  return at ? `published ${new Date(at).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })}` : null;
}

/** The chip's words, exported so the copy is testable without rendering. */
export function modeChipText(mode: ModeChipMode): string {
  switch (mode.kind) {
    case 'run-data':
      return [`${mode.runLabel} data`, mode.version && `ran ${mode.version}`].filter(Boolean).join(' · ');
    case 'run-view':
      return [mode.runLabel, mode.version && `ran ${mode.version}`, 'read-only'].filter(Boolean).join(' · ');
    case 'version-view':
      return [`v${mode.version}`, publishedOn(mode.publishedAt), 'read-only'].filter(Boolean).join(' · ');
  }
}

export function ModeChip({ mode }: { mode: ModeChipMode }) {
  const Icon = mode.kind === 'run-view' ? Eye : History;
  return (
    <span
      data-testid="mode-chip"
      data-mode={mode.kind}
      className={cn(
        'inline-flex h-7 min-w-0 shrink items-center gap-1.5 rounded-full px-2.5 text-sm font-semibold',
        mode.kind === 'run-data' ? 'bg-mode-data text-mode-data-on' : 'bg-mode-run text-mode-run-on',
      )}
    >
      <Icon className="h-4 w-4 shrink-0" aria-hidden />
      <span className="truncate">{modeChipText(mode)}</span>
    </span>
  );
}
