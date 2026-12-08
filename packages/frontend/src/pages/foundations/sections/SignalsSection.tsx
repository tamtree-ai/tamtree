import { Badge, Meter, statusEdge } from '../../../components/ui';
import { FSection, Row, Specimen, Stage, StageNote } from '../chrome';

const TONES = ['neutral', 'good', 'warn', 'danger', 'running', 'live', 'brand'] as const;
const EDGES = [
  { tone: 'good', h: 'Healthy', s: '38 runs, no failures' },
  { tone: 'warn', h: 'Degraded', s: 'p95 up 40%' },
  { tone: 'danger', h: 'Failing', s: '6 errors in an hour' },
  { tone: 'live', h: 'Streaming', s: 'Running right now' },
] as const;

export function SignalsSection() {
  return (
    <FSection
      id="signals"
      num="07"
      kicker="Signals"
      eyebrow="State"
      title="State, said once, with restraint."
      lede="Colour never travels alone — the word inside the badge is the load-bearing signal, and the hue only reinforces it."
    >
      <Specimen title="Badge" code=".badge" note="6px radius, uppercase, 1px border in its own ink.">
        <Stage>
          <Row>
            {TONES.map((tone) => (
              <Badge key={tone} tone={tone}>
                {tone}
              </Badge>
            ))}
          </Row>
          <Row className="mt-5 border-t border-line pt-5">
            <Badge tone="good">Passed</Badge>
            <Badge tone="warn">Needs review</Badge>
            <Badge tone="danger">Quarantined</Badge>
            <Badge tone="running">In flight</Badge>
            <Badge tone="live">Streaming</Badge>
          </Row>
        </Stage>
        <StageNote>
          <strong className="font-[640] text-ink">Why a square, not a pill.</strong> A pill reads
          as a count or a toggle. A badge is a state label, so squaring it keeps it in the same
          family as the tags, inputs and buttons beside it, and the caps put it in the same voice
          as every other label in the system. The border is <code>currentColor</code>, so a new
          tone cannot be added with an outline that disagrees with its text.
        </StageNote>
      </Specimen>

      <Specimen title="Status edge" code=".edge" note="Rule 05 — forty records, no forty badges.">
        <Stage>
          <div className="grid gap-3.5 sm:grid-cols-2 xl:grid-cols-4">
            {EDGES.map((e) => (
              <div
                key={e.tone}
                className={`${statusEdge(e.tone)} rounded border border-line bg-surface py-4 pr-4 pl-[19px]`}
              >
                <div className="text-sm font-semibold text-ink">{e.h}</div>
                <div className="mt-0.5 text-xs text-ink-3">{e.s}</div>
              </div>
            ))}
          </div>
        </Stage>
      </Specimen>

      <Specimen title="Meter" code=".meter" note="The figure is always stated in text beside it.">
        <Stage>
          <div className="grid gap-[18px] sm:grid-cols-3">
            {[
              { label: 'Seats used', v: 0.48, tone: 'brand', text: '12 of 25' },
              { label: 'Budget spent', v: 0.81, tone: 'warn', text: '$405 of $500' },
              { label: 'Failure rate', v: 0.06, tone: 'danger', text: '1.8% · last 7 days' },
            ].map((m) => (
              <div key={m.label} className="rounded bg-nested px-[18px] py-4">
                <div className="mb-2.5 flex items-baseline justify-between text-xs font-semibold text-ink-3">
                  <span className="tracking-[0.06em] uppercase">{m.label}</span>
                  <span className="font-mono tabular-nums text-ink">{m.text}</span>
                </div>
                <Meter value={m.v} tone={m.tone as 'brand'} label={m.label} />
              </div>
            ))}
          </div>
        </Stage>
      </Specimen>
    </FSection>
  );
}
