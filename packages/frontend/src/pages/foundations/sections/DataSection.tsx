import { Badge, StatTile, Table, TableFrame, Td, TdTitle, Th, Tr } from '../../../components/ui';
import { FSection, Specimen, StageNote } from '../chrome';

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
        <TableFrame>
          <Table>
            <thead>
              <Tr>
                <Th>Agent</Th>
                <Th>Model</Th>
                <Th numeric>Runs · 30d</Th>
                <Th numeric>Failure</Th>
                <Th numeric>State</Th>
              </Tr>
            </thead>
            <tbody>
              {ROWS.map((r) => (
                <Tr key={r.name} interactive>
                  <TdTitle tone={r.tone}>{r.name}</TdTitle>
                  <Td className="font-mono text-xs text-ink-2">{r.model}</Td>
                  <Td numeric>{r.runs}</Td>
                  <Td numeric>{r.fail}</Td>
                  <Td numeric>
                    <Badge tone={r.tone}>{r.state}</Badge>
                  </Td>
                </Tr>
              ))}
            </tbody>
          </Table>
        </TableFrame>
      </Specimen>
    </FSection>
  );
}
