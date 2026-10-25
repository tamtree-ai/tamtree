/**
 * TriggerPurposeCard — what the Manual Trigger is for, said first
 * (manual-trigger-panel).
 *
 * The panel used to open on a "Test data · Not set" card and a paragraph about
 * `$json`, so the one thing a reader needed — *this flow only runs when you
 * start it* — was never said. This card says it as a headline and three short
 * steps, and points at the way out when the flow should run on its own.
 */

import { Zap } from 'lucide-react';

import { Button } from '../../components/ui';

const STEPS: Array<{ title: string; detail: React.ReactNode }> = [
  {
    title: 'Click Run',
    detail: (
      <>
        In the editor, or <code className="font-mono">tamtree run</code>
      </>
    ),
  },
  { title: 'It sends the data below', detail: 'From your test case, or your own values' },
  {
    title: 'Next steps use it',
    detail: (
      <>
        Its fields, like <code className="font-mono">{"{{ $json['topic'] }}"}</code>
      </>
    ),
  },
];

export function TriggerPurposeCard({ onAddTrigger }: { onAddTrigger?: () => void }) {
  return (
    <section
      aria-labelledby="trigger-purpose-title"
      className="@container flex flex-col gap-3 rounded-md border border-line-2 bg-surface p-3"
    >
      <div className="flex flex-col gap-0.5">
        <span className="text-xs font-semibold uppercase tracking-wide text-ink-3">
          How this flow starts
        </span>
        <h3 id="trigger-purpose-title" className="text-base font-semibold text-ink">
          You start it, by hand
        </h3>
      </div>

      <ol className="grid grid-cols-1 gap-2 @[420px]:grid-cols-3">
        {STEPS.map((step, index) => (
          <li key={step.title} className="flex flex-col gap-1 rounded-btn bg-surface-2 p-2.5">
            <span
              className="flex size-5 items-center justify-center rounded-full bg-ink text-xs font-semibold text-ink-inv"
              aria-hidden
            >
              {index + 1}
            </span>
            <span className="text-sm font-semibold text-ink">{step.title}</span>
            <span className="text-xs leading-snug text-ink-3">{step.detail}</span>
          </li>
        ))}
      </ol>

      {onAddTrigger && (
        <div className="flex flex-wrap items-center gap-2 border-t border-line pt-2.5 text-xs text-ink-2">
          <Zap className="size-3.5 shrink-0 text-ink-3" aria-hidden />
          <span className="min-w-0 flex-1">
            Ready to go live? Start it from a webhook or a schedule instead.
          </span>
          <Button variant="ghost" size="sm" onClick={onAddTrigger}>
            Add a trigger
          </Button>
        </div>
      )}
    </section>
  );
}
