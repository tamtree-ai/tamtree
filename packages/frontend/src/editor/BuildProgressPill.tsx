/**
 * Step Workbench 8.4 (G11): where building has got to — "3 of 5 steps tested"
 * — and the steps still to do, each one click from its bench.
 */
import { ListChecks } from 'lucide-react';

import { Menu, MenuContent, MenuItem, MenuSeparator, MenuTrigger } from '../components/ui';
import type { BuildProgress } from './build-progress';

export function BuildProgressPill({
  progress,
  onOpenStep,
}: {
  progress: BuildProgress;
  onOpenStep: (nodeId: string) => void;
}) {
  if (progress.total === 0) return null;
  const todo = progress.untested.length + progress.stale.length + progress.failed.length;
  const section = (title: string, ids: string[], glyph: string) =>
    ids.length > 0 && (
      <>
        <p className="px-4 pb-1 pt-2 text-xs font-[750] uppercase text-ink-3">{title}</p>
        {ids.map((id) => (
          <MenuItem key={id} onSelect={() => onOpenStep(id)}>
            <span aria-hidden="true">{glyph}</span>
            {id}
          </MenuItem>
        ))}
      </>
    );
  return (
    <Menu>
      <MenuTrigger asChild>
        <button
          type="button"
          data-testid="build-progress"
          className="pointer-events-auto flex items-center gap-1.5 rounded-full border border-line bg-surface/95 px-3 py-1 text-xs font-[650] text-ink-2 shadow-pop backdrop-blur hover:border-brand"
        >
          <ListChecks className="h-3.5 w-3.5" aria-hidden />
          {progress.tested} of {progress.total} steps tested
          {progress.stale.length > 0 && <span className="text-warning-ink">· {progress.stale.length} ⟳</span>}
          {progress.failed.length > 0 && <span className="text-danger-ink">· {progress.failed.length} ✗</span>}
        </button>
      </MenuTrigger>
      <MenuContent align="center">
        {todo === 0 ? (
          <p className="px-4 py-2 text-sm text-ink-3">Every step has been tested.</p>
        ) : (
          <>
            {section('Failed', progress.failed, '✗')}
            {section('Changed since tested', progress.stale, '⟳')}
            {section('Not tested yet', progress.untested, '○')}
          </>
        )}
        {progress.onlyDryRun.length > 0 && (
          <>
            <MenuSeparator />
            <p className="px-4 py-2 text-xs text-warning-ink">
              Only ever dry-run: {progress.onlyDryRun.join(', ')}
            </p>
          </>
        )}
      </MenuContent>
    </Menu>
  );
}
