import { Badge, StatTile, statusEdge } from '../../../components/ui';
import { FSection, Specimen, Stage, StageNote } from '../chrome';

const ROWS = [
  { name: 'Refund Assistant', model: 'claude-sonnet-5', runs: '1,284', fail: '0.4%', tone: 'good', state: 'Healthy' },
  { name: 'Escalation Triage', model: 'gpt-4.1-mini', runs: '862', fail: '2.1%', tone: 'warn', state: 'Degraded' },
  { name: 'Invoice Reader', model: 'claude-haiku-4.5', runs: '3,410', fail: '6.8%', tone: 'danger', state: 'Failing' },
  { name: 'Docs Answerer', model: 'claude-sonnet-5', runs: '—', fail: '—', tone: 'neutral', state: 'Draft' },
] as const;

export function DataSection() {
  return (
    <FSection
      id="data"
      num="08"
      kicker="Data displays"
      eyebrow="Records"
      title="The same record, three surfaces."
      lede="A tile measures, a table compares, a card introduces. Each states the window it measured — a figure without one is a claim we cannot support."
    >
      <Specimen title="Stat tile" code=".tile" note="Micro-label, one big tabular figure, the window.">
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatTile label="Runs completed" value="3,482" detail="vs. previous 7 days" delta={{ direction: 'up', label: '12.4%' }} />
          <StatTile label="Failure rate" value="1.8%" detail="vs. previous 7 days" delta={{ direction: 'down', label: '0.3pt' }} />
          <StatTile label="Spend" value="$412.80" detail="month to date" />
          <StatTile label="Answer quality" value="—" detail="No samples yet" />
        </div>
        <StageNote>
          <strong className="font-[640] text-ink">The em dash is doing real work.</strong> “Answer
          quality —” means we have not measured it. A zero would mean we measured zero, which is a
          different and much worse claim to make about a quality score.
        </StageNote>
      </Specimen>

      <Specimen title="Table" code=".table" note="Status is the row edge; the badge says what the colour cannot.">
        <Stage flush className="overflow-x-auto">
          <table className="w-full border-collapse text-sm">
            <thead>
              <tr>
                {['Agent', 'Model', 'Runs · 30d', 'Failure', 'State'].map((h, i) => (
                  <th
                    key={h}
                    className={`border-b border-line bg-nested px-4 py-2.5 text-xs font-semibold tracking-[0.06em] whitespace-nowrap text-ink-3 uppercase ${
                      i > 1 ? 'text-right' : 'text-left'
                    } ${i === 0 ? 'pl-[19px]' : ''}`}
                  >
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {ROWS.map((r) => (
                <tr key={r.name} className="transition-colors hover:bg-nested">
                  <td className={`${statusEdge(r.tone)} border-b border-line py-3 pl-[19px] font-[560] text-ink`}>
                    {r.name}
                  </td>
                  <td className="border-b border-line px-4 py-3 font-mono text-xs text-ink-2">{r.model}</td>
                  <td className="border-b border-line px-4 py-3 text-right tabular-nums">{r.runs}</td>
                  <td className="border-b border-line px-4 py-3 text-right tabular-nums">{r.fail}</td>
                  <td className="border-b border-line px-4 py-3 text-right">
                    <Badge tone={r.tone}>{r.state}</Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Stage>
      </Specimen>
    </FSection>
  );
}
