/**
 * test-case-configuration K9: the band on the step panel while a test case is
 * loaded, saying whose settings the panel edits — the test case's (the step
 * keeps its own) or the workflow's — with the way across.
 */

import { FlaskConical, TriangleAlert } from 'lucide-react';

import { Button, noticeBox, noticeInk } from '../components/ui';
import { cn } from '../lib/utils';

export interface CaseScopeBandProps {
  caseName: string;
  /** Whether the case keeps its own settings for this step. */
  kept: boolean;
  onKeep: () => void;
  onRelease: () => void;
  saving: boolean;
  error: string | null;
}

export function CaseScopeBand({ caseName, kept, onKeep, onRelease, saving, error }: CaseScopeBandProps) {
  const tone = kept ? 'info' : 'warn';
  return (
    /* Toned by what an edit here does (the `Notice` scale): with the case's
       own settings an edit stays inside the test — info; with the workflow's,
       an edit reaches every run of the workflow — a warning, because that is
       the surprise this band exists to prevent. */
    <div
      className={cn('flex flex-col gap-1.5 rounded border px-3 py-2 text-sm', noticeBox(tone))}
      role={kept ? 'status' : 'alert'}
      data-testid="case-scope-band"
      data-kept={kept ? 'true' : 'false'}
      data-tone={tone}
    >
      <p className={cn('flex items-center gap-2 font-semibold', noticeInk(tone))}>
        {kept ? <FlaskConical size={14} aria-hidden /> : <TriangleAlert size={14} aria-hidden />}
        Test case “{caseName}”
      </p>
      <p className="text-xs text-ink-2">
        {kept
          ? 'This test runs the step with its own settings. Edits here change the test case, not the workflow.'
          : 'This test uses the workflow’s settings for this step. Edits here change the workflow.'}
      </p>
      <div className="flex flex-wrap items-center gap-2">
        {kept ? (
          <Button variant="ghost" size="sm" onClick={onRelease} disabled={saving}>
            Use the workflow’s settings
          </Button>
        ) : (
          <Button variant="ghost" size="sm" onClick={onKeep} disabled={saving}>
            Keep these settings in the test case
          </Button>
        )}
        {saving && <span className="text-xs text-ink-3">Saving to the test case…</span>}
        {error && <span className="text-xs text-danger-ink">{error}</span>}
      </div>
    </div>
  );
}
