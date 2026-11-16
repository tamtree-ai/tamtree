/**
 * The "New workflow" choice (WS9 first-run, crew-canvas Task 3.1). Two cards —
 * a step-by-step pipeline or an AI crew — each now carrying a mini-canvas
 * thumbnail so a first-time user can predict what the choice opens, plus a line
 * noting the two compose later (CV1). Extracted from FlowsPage so the choice is
 * snapshot-testable in both selection states; the button accessible names
 * ("New workflow" / "Create & open canvas") are load-bearing for journey.spec.
 */

import { useEffect, useRef, useState } from 'react';

import { Button, Field, Input, Label } from '../components/ui';
import { TemplateThumbnail, WorkflowKindThumbnail } from '../editor/WorkflowKindThumbnail';
import type { WorkflowKind } from './FlowsPage';

const CARDS: { kind: WorkflowKind; title: string; blurb: string }[] = [
  {
    kind: 'pipeline',
    title: 'Step by step',
    blurb: 'Runs fixed steps in order — best for moving data, notifications, and syncs.',
  },
  {
    kind: 'crew',
    title: 'AI crew',
    blurb:
      'An agent figures out the steps as it goes — best for chat, research, and judgement calls.',
  },
];

/** R2-F-006/R3-F-003: every workflow used to start life as a hardcoded
 *  "Untitled workflow", which is what filled the listing with indistinguishable
 *  rows. A type-based default at least says what it is until the author
 *  renames it — and renaming is now possible (R2-F-007/R3-F-004). */
function defaultNameFor(kind: WorkflowKind): string {
  return kind === 'crew' ? 'New crew' : 'New pipeline';
}

export function NewWorkflowDialog({
  kind,
  onKindChange,
  onCreate,
  onClose,
  creating,
  error,
  onBrowseTemplates,
}: {
  kind: WorkflowKind;
  onKindChange: (kind: WorkflowKind) => void;
  /** `isDefault`: the name is the type's default, untouched — the caller may
   *  number it ("New pipeline 2") when that name is taken. */
  onCreate: (name: string, isDefault: boolean) => void;
  onClose: () => void;
  creating: boolean;
  error?: string | null;
  /** Leaves the dialog for the Templates page — a template implies its own
   *  kind and name, so nothing typed here carries over. Omitted: no row. */
  onBrowseTemplates?: () => void;
}) {
  const [name, setName] = useState(() => defaultNameFor(kind));
  // Tracks whether the author has typed a name of their own — once they have,
  // switching cards must not clobber it with the other kind's default.
  const nameTouched = useRef(false);
  useEffect(() => {
    if (!nameTouched.current) setName(defaultNameFor(kind));
  }, [kind]);
  const trimmedName = name.trim();
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 p-4"
      role="presentation"
      onClick={onClose}
    >
      <form
        role="dialog"
        aria-labelledby="new-workflow-title"
        className="w-full max-w-lg rounded border border-line bg-surface"
        onClick={(event) => event.stopPropagation()}
        onSubmit={(event) => {
          event.preventDefault();
          if (!trimmedName || creating) return;
          onCreate(trimmedName, !nameTouched.current);
        }}
      >
        <div className="flex items-start justify-between border-b border-line px-5 py-4">
          <div>
            <h2 id="new-workflow-title" className="text-lg font-semibold text-ink">
              New workflow
            </h2>
            <p className="mt-0.5 text-sm text-ink-3">You can change all of this later.</p>
          </div>
          <button
            type="button"
            className="text-ink-3 hover:text-ink"
            aria-label="Close"
            onClick={onClose}
          >
            ✕
          </button>
        </div>
        <div className="space-y-4 px-5 py-4">
          <Field htmlFor="new-workflow-name" label="Name" error={error}>
            {(field) => (
              <Input
                {...field}
                autoFocus
                value={name}
                onFocus={(event) => event.target.select()}
                onChange={(event) => {
                  nameTouched.current = true;
                  setName(event.target.value);
                }}
              />
            )}
          </Field>
          <div>
            {/* Not a `Field`: the control below is a group of buttons rather
                than one focusable input, so a label element would have nothing
                to point at. `Label as="span"` keeps the typography in one
                place without claiming a `htmlFor` it cannot honour. */}
            <Label as="span" className="mb-2 block">
              How should it work?
            </Label>
            <div className="grid gap-2">
              {CARDS.map((card) => (
                <button
                  key={card.kind}
                  type="button"
                  aria-pressed={kind === card.kind}
                  className={`flex items-center gap-3.5 rounded border px-3.5 py-3 text-left transition-colors ${
                    kind === card.kind
                      ? 'border-brand bg-brand-soft/40'
                      : 'border-line hover:bg-surface-2'
                  }`}
                  onClick={() => onKindChange(card.kind)}
                >
                  <span className="w-[92px] shrink-0" aria-hidden>
                    <WorkflowKindThumbnail kind={card.kind} />
                  </span>
                  <span className="min-w-0">
                    <span className="block text-sm font-semibold text-ink">{card.title}</span>
                    <span className="mt-1 block text-sm leading-snug text-ink-3">
                      {card.blurb}
                    </span>
                  </span>
                </button>
              ))}
            </div>
            <p className="mt-2 text-sm leading-snug text-ink-3">
              You can combine them later — run a crew as a pipeline step, or hand a pipeline to a
              crew as a tool.
            </p>
          </div>
          {onBrowseTemplates && (
            <section aria-label="Start from a template">
              <div className="mb-3 flex items-center gap-3 text-xs font-medium uppercase tracking-wide text-ink-3">
                <span className="h-px flex-1 bg-line" />
                or skip the setup
                <span className="h-px flex-1 bg-line" />
              </div>
              <button
                type="button"
                className="group flex w-full items-center gap-3.5 rounded border border-brand/40 bg-brand-soft/30 px-3.5 py-3 text-left transition-colors hover:border-brand hover:bg-brand-soft/60"
                onClick={onBrowseTemplates}
              >
                <span className="w-[92px] shrink-0" aria-hidden>
                  <TemplateThumbnail />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-semibold text-ink">
                    Start from a template
                  </span>
                  <span className="mt-1 block text-sm leading-snug text-ink-3">
                    A ready-made workflow with the steps already wired up. Pick one, connect your
                    own accounts, and run it.
                  </span>
                </span>
                <span
                  className="shrink-0 text-sm font-medium text-brand-ink transition-transform group-hover:translate-x-0.5"
                  aria-hidden
                >
                  Browse →
                </span>
              </button>
            </section>
          )}
        </div>
        <div className="flex items-center gap-2 border-t border-line px-5 py-3.5">
          {/* R2-F-011/R3-F-007: false for a pipeline, which test-runs as a
              draft — publish gates triggers and production chat, not test
              runs. Reworded to say what it actually gates. */}
          <p className="text-sm text-ink-3">
            Starts as a draft — you can test it right away. Publish to turn on triggers and
            production chat.
          </p>
          <span className="ml-auto" />
          <Button variant="ghost" size="sm" type="button" onClick={onClose}>
            Cancel
          </Button>
          <Button size="sm" type="submit" disabled={creating || !trimmedName}>
            {creating ? 'Creating…' : 'Create & open canvas'}
          </Button>
        </div>
      </form>
    </div>
  );
}
