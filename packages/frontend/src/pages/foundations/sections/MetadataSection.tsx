import { LogBlock, Timeline, TimelineItem, logSpan } from '../../../components/ui';
import { FSection, Stage } from '../chrome';

const META = [
  ['Created', '19 Jul 2026'],
  ['Owner', 'Sam Rivera'],
  ['Model', 'claude-sonnet-5'],
  ['Version', 'v7 · published'],
  ['Last run', '4 minutes ago'],
  ['Runs · 30d', '1,284'],
] as const;

export function MetadataSection() {
  return (
    <FSection
      id="meta"
      num="10"
      kicker="Metadata"
      eyebrow="Right rail"
      title="What a detail page's right rail is built from."
      lede="Read-only label/value rows, a trace, and the raw log underneath it. Everything here says when, because “recently” is not a time."
    >
      <div className="grid gap-[18px] lg:grid-cols-3">
        <Stage>
          <h4 className="mb-3 text-xs font-bold tracking-[0.1em] text-ink-3 uppercase">
            Definition list
          </h4>
          <dl className="flex flex-col">
            {META.map(([k, v]) => (
              <div
                key={k}
                className="flex items-baseline justify-between gap-3 border-b border-line py-2.5 last:border-b-0"
              >
                <dt className="text-xs font-semibold tracking-[0.06em] text-ink-3 uppercase">{k}</dt>
                <dd className="m-0 text-right text-sm tabular-nums text-ink">{v}</dd>
              </div>
            ))}
          </dl>
        </Stage>

        <Stage>
          <h4 className="mb-3 text-xs font-bold tracking-[0.1em] text-ink-3 uppercase">Timeline</h4>
          <Timeline>
            <TimelineItem tone="live" name="Answering" time="now">
              Streaming the response back to the widget.
            </TimelineItem>
            <TimelineItem tone="good" name="Searched knowledge" time="0.8s">
              4 passages from Billing FAQ.
            </TimelineItem>
            <TimelineItem tone="danger" name="Tool refused" time="2.1s">
              <code className="font-mono text-xs">issue_refund</code> needs approval.
            </TimelineItem>
            <TimelineItem tone="neutral" name="Run started" time="4m ago" />
          </Timeline>
        </Stage>

        <Stage>
          <h4 className="mb-3 text-xs font-bold tracking-[0.1em] text-ink-3 uppercase">Raw log</h4>
          <LogBlock>
            <span className={logSpan.time}>12:04:03 </span>
            <span className={logSpan.key}>run_01k2p9</span> started{'\n'}
            <span className={logSpan.time}>12:04:04 </span>
            <span className={logSpan.ok}>ok</span> knowledge.search 4 hits{'\n'}
            <span className={logSpan.time}>12:04:06 </span>
            <span className={logSpan.bad}>refused</span> issue_refund{'\n'}
            <span className={logSpan.time}>12:04:06 </span>awaiting approval
          </LogBlock>
        </Stage>
      </div>
    </FSection>
  );
}
