/**
 * test-case-configuration K9: the row on the step panel while a test case is
 * loaded, saying whose settings the panel edits — the test case's (the step
 * keeps its own) or the workflow's — with the way across.
 *
 * Workbench UX (WB-1): it was a three-line amber alert on every step, the
 * Default case included, with no way to put it away. It is now one slim row:
 * a chip naming the case, the state in a few words, a switch for the one
 * choice it offers, the explanation behind an ⓘ, and a × that hides it for
 * this case until the tab is closed. A switch, not a text button, because the
 * choice is on/off — "separate settings for this test" — and a switch says so
 * before it is read.
 */

import { FlaskConical, Info, Loader2, X } from 'lucide-react';
import { useState } from 'react';

import { Label, Switch, Tooltip } from '../components/ui';
import { cn } from '../lib/utils';

export interface CaseScopeBandProps {
  caseName: string;
  /** Keys the "hide" so it is remembered per case. */
  caseId?: string;
  /** Whether the case keeps its own settings for this step. */
  kept: boolean;
  onKeep: () => void;
  onRelease: () => void;
  saving: boolean;
  error: string | null;
}

const hiddenKey = (caseId: string) => `tamtree.case-band.hidden.${caseId}`;

function readHidden(caseId: string): boolean {
  try {
    return sessionStorage.getItem(hiddenKey(caseId)) === '1';
  } catch {
    return false;
  }
}

export function CaseScopeBand({ caseName, caseId, kept, onKeep, onRelease, saving, error }: CaseScopeBandProps) {
  const key = caseId ?? caseName;
  const [hidden, setHidden] = useState(() => readHidden(key));
  // A refusal is the one thing that must be seen, hidden or not.
  if (hidden && !error) return null;
  const hide = () => {
    try {
      sessionStorage.setItem(hiddenKey(key), '1');
    } catch {
      // storage unavailable: hidden until the panel remounts
    }
    setHidden(true);
  };
  const switchId = `case-keep-${key}`;
  return (
    <div
      className={cn(
        'flex min-h-8 flex-wrap items-center gap-x-2.5 gap-y-1 rounded-btn px-2 py-1 text-xs',
        kept ? 'bg-brand-soft' : 'bg-surface-2',
      )}
      role="status"
      data-testid="case-scope-band"
      data-kept={kept ? 'true' : 'false'}
      data-tone={kept ? 'info' : 'neutral'}
    >
      <span
        className={cn(
          'inline-flex min-w-0 items-center gap-1.5 font-[650]',
          kept ? 'text-brand-ink' : 'text-ink',
        )}
      >
        <FlaskConical className="size-3.5 shrink-0" aria-hidden />
        <span className="truncate">{caseName}</span>
      </span>
      <span className="text-ink-2">{kept ? 'Test-only settings' : 'Uses the workflow’s settings'}</span>
      <Tooltip
        variant="note"
        content={
          kept
            ? 'This test runs the step with its own copy of the settings. Edits here change only the test, never the workflow.'
            : 'This test runs the step with the workflow’s settings, so edits here change the workflow. Turn on “Separate settings” to try changes in the test only.'
        }
      >
        <button type="button" aria-label="What does this mean?" className="text-ink-3 hover:text-ink">
          <Info className="size-3.5" aria-hidden />
        </button>
      </Tooltip>
      <Label
        variant="row"
        htmlFor={switchId}
        className="ml-auto flex cursor-pointer items-center gap-1.5 text-xs font-normal text-ink-2"
      >
        {saving && <Loader2 className="size-3.5 animate-spin text-ink-3" aria-label="Saving" />}
        Separate settings
        <Switch
          id={switchId}
          checked={kept}
          disabled={saving}
          onCheckedChange={(on) => (on ? onKeep() : onRelease())}
        />
      </Label>
      <button
        type="button"
        onClick={hide}
        aria-label="Hide this"
        title="Hide for this test case"
        className="flex size-6 items-center justify-center rounded-btn text-ink-3 hover:bg-surface hover:text-ink"
      >
        <X className="size-3.5" aria-hidden />
      </button>
      {error && <p className="w-full text-danger-ink">{error}</p>}
    </div>
  );
}
