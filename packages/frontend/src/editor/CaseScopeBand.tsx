/**
 * test-case-configuration K9: the band on the step panel while a test case is
 * loaded, saying whose settings the panel edits — the test case's (the step
 * keeps its own) or the workflow's — with the way across.
 */

import { FlaskConical } from 'lucide-react';

import { Button } from '../components/ui';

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
  return (
    <div
      className={`flex flex-col gap-1.5 rounded border px-3 py-2 text-sm ${
        kept ? 'border-brand bg-brand-soft' : 'border-line-2 bg-surface-2'
      }`}
      data-testid="case-scope-band"
      data-kept={kept ? 'true' : 'false'}
    >
      <p className="flex items-center gap-2 font-semibold text-ink">
        <FlaskConical size={14} aria-hidden />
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
