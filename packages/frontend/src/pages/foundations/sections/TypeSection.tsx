import { FSection, Stage, StageNote } from '../chrome';

const SPECIMENS: { spec: string; token: string; cls: string; sample: string }[] = [
  { spec: '28px · 640 · -0.02em', token: '--t-display', cls: 'text-2xl font-[640] tracking-[-0.02em] leading-[1.15]', sample: 'Refund Assistant' },
  { spec: '20px · 620 · -0.01em', token: '--t-title', cls: 'text-xl font-[620] tracking-[-0.01em]', sample: 'Tools this agent may use' },
  { spec: '16px · 580', token: '--t-lead', cls: 'text-lg font-[580]', sample: 'Escalation triage' },
  { spec: '14px · 400', token: '--t-body', cls: 'text-base', sample: 'Answers billing questions from the help centre, and hands anything about a refund to a person.' },
  { spec: '13px · 400', token: '--t-sm', cls: 'text-sm text-ink-2', sample: 'claude-sonnet-5 · 6 tools · last run 4 minutes ago' },
  { spec: '11px · 600 · 0.06em', token: '--t-micro', cls: 'text-xs font-semibold tracking-[0.06em] uppercase text-ink-3', sample: 'Model profile' },
  { spec: '13px · mono', token: '--font-mono', cls: 'font-mono text-sm', sample: 'run_01k2p9x4c7e8 · gpt-4.1-mini' },
  { spec: '16px · tabular', token: 'tabular-nums', cls: 'text-lg font-semibold tabular-nums', sample: '3,482 · 1.8% · $12.40' },
];

export function TypeSection() {
  return (
    <FSection
      id="type"
      num="03"
      kicker="Type"
      eyebrow="Typography"
      title="System stack, six sizes, one voice."
      lede="No webfont. The type's job here is to be legible at 11px and get out of the way, and shipping zero font bytes is the right trade for that."
    >
      <Stage flush>
        {SPECIMENS.map((s) => (
          <div
            key={s.token}
            className="grid grid-cols-[140px_minmax(0,1fr)] items-center gap-6 border-b border-line px-7 py-5 last:border-b-0 hover:bg-nested sm:grid-cols-[200px_minmax(0,1fr)]"
          >
            <div className="font-mono text-xs leading-[1.55] text-ink-3">
              <b className="font-semibold text-ink">{s.spec}</b>
              <em className="mt-0.5 block text-brand-ink not-italic">{s.token}</em>
            </div>
            <div className={`min-w-0 ${s.cls}`}>{s.sample}</div>
          </div>
        ))}
      </Stage>
      <StageNote>
        <strong className="font-[640] text-ink">The micro-label is the signature.</strong> Every
        field label, table header and section eyebrow is that one 11px uppercase treatment. Stat
        labels and the rail's group labels are the exception: sentence case, no tracking, so a
        listing carries one row of capitals (its table header) rather than three. It is what keeps a dense screen scannable — at 11px in <code>--ink-3</code> the
        labels read as scaffolding and stop competing with the values they name. All numbers set
        tabular, so a column of figures lines up on the decimal.
      </StageNote>
    </FSection>
  );
}
