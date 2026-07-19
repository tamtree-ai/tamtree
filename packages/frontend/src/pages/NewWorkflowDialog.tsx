/**
 * The "New workflow" choice (WS9 first-run, crew-canvas Task 3.1). Two cards —
 * a step-by-step pipeline or an AI crew — each now carrying a mini-canvas
 * thumbnail so a first-time user can predict what the choice opens, plus a line
 * noting the two compose later (CV1). Extracted from FlowsPage so the choice is
 * snapshot-testable in both selection states; the button accessible names
 * ("New workflow" / "Create & open canvas") are load-bearing for journey.spec.
 */

import { Button } from '../components/ui/button';
import { WorkflowKindThumbnail } from '../editor/WorkflowKindThumbnail';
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

export function NewWorkflowDialog({
  kind,
  onKindChange,
  onCreate,
  onClose,
  creating,
}: {
  kind: WorkflowKind;
  onKindChange: (kind: WorkflowKind) => void;
  onCreate: () => void;
  onClose: () => void;
  creating: boolean;
}) {
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 p-4"
      role="presentation"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-labelledby="new-workflow-title"
        className="w-full max-w-lg rounded border border-hairline bg-surface shadow-card"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="flex items-start justify-between border-b border-hairline px-5 py-4">
          <div>
            <h2 id="new-workflow-title" className="text-[15px] font-semibold text-ink">
              New workflow
            </h2>
            <p className="mt-0.5 text-[13px] text-ink-3">You can change all of this later.</p>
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
          <div>
            <p className="mb-2 text-[12.5px] font-semibold text-ink-2">How should it work?</p>
            <div className="grid gap-2">
              {CARDS.map((card) => (
                <button
                  key={card.kind}
                  type="button"
                  aria-pressed={kind === card.kind}
                  className={`flex items-center gap-3.5 rounded border px-3.5 py-3 text-left transition-colors ${
                    kind === card.kind
                      ? 'border-brand bg-brand-soft/40'
                      : 'border-hairline hover:bg-surface-2'
                  }`}
                  onClick={() => onKindChange(card.kind)}
                >
                  <span className="w-[92px] shrink-0" aria-hidden>
                    <WorkflowKindThumbnail kind={card.kind} />
                  </span>
                  <span className="min-w-0">
                    <span className="block text-[13.5px] font-semibold text-ink">{card.title}</span>
                    <span className="mt-1 block text-[12.5px] leading-snug text-ink-3">
                      {card.blurb}
                    </span>
                  </span>
                </button>
              ))}
            </div>
            <p className="mt-2 text-[12px] leading-snug text-ink-3">
              You can combine them later — run a crew as a pipeline step, or hand a pipeline to a
              crew as a tool.
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2 border-t border-hairline px-5 py-3.5">
          <p className="text-[12px] text-ink-3">
            Starts as a draft — nothing runs until you publish.
          </p>
          <span className="ml-auto" />
          <Button variant="ghost" size="sm" onClick={onClose}>
            Cancel
          </Button>
          <Button size="sm" disabled={creating} onClick={onCreate}>
            {creating ? 'Creating…' : 'Create & open canvas'}
          </Button>
        </div>
      </div>
    </div>
  );
}
