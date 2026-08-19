import { ExternalLink, Pin, SquarePen, Trash2 } from 'lucide-react';

import {
  Badge,
  CardGrid,
  CountChip,
  EntityCard,
  Identifier,
  IdentityTile,
  Menu,
  MenuContent,
  MenuItem,
  MenuSeparator,
  MenuTrigger,
  RowActionButton,
  RowActions,
  StatTile,
  Table,
  TableFrame,
  Td,
  TdTitle,
  Th,
  Tooltip,
  Tr,
} from '../../../components/ui';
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
                <Th aria-label="Actions" />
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
                  <RowActions>
                    <RowActionButton
                      label={`Edit ${r.name}`}
                      icon={<SquarePen size={15} aria-hidden />}
                    />
                    <RowActionButton
                      danger
                      label={`Remove ${r.name}`}
                      icon={<Trash2 size={15} aria-hidden />}
                    />
                  </RowActions>
                </Tr>
              ))}
            </tbody>
          </Table>
        </TableFrame>
      </Specimen>

      <Specimen
        title="Record card"
        code=".card"
        note="Identity, a name, chips, a foot. Actions arrive on hover — and are never the only way."
      >
        <CardGrid>
          {ROWS.slice(0, 3).map((r) => (
            <EntityCard
              key={r.name}
              to="#"
              tone={r.tone}
              leading={<IdentityTile id={r.name} label={r.name} tone={r.tone === 'neutral' ? undefined : 'warn'} />}
              title={r.name}
              badge={<Identifier>v12</Identifier>}
              description="Answers refund questions from the billing knowledge base, and escalates anything it cannot cite."
              chips={
                <>
                  <Badge tone={r.tone}>{r.state}</Badge>
                  {r.fail !== '—' && <CountChip count={parseFloat(r.fail)} label="% failing" tone={r.tone === 'good' ? 'neutral' : 'warn'} />}
                </>
              }
              footer={
                <>
                  <span className="truncate font-mono text-xs">{r.model}</span>
                  <span className="shrink-0 tabular-nums">{r.runs} runs</span>
                </>
              }
              pin={
                <Tooltip content={`Pin ${r.name}`}>
                  <button
                    type="button"
                    aria-label={`Pin ${r.name}`}
                    className="rounded-btn bg-surface p-1.5 text-ink-3 opacity-0 transition-opacity hover:bg-hover hover:text-ink group-hover:opacity-100 group-focus-within:opacity-100"
                  >
                    <Pin size={15} aria-hidden />
                  </button>
                </Tooltip>
              }
              actions={
                <Menu>
                  <Tooltip content={`Actions for ${r.name}`}>
                    <MenuTrigger asChild>
                      <button
                        type="button"
                        aria-label={`Actions for ${r.name}`}
                        className="rounded-btn bg-surface p-1.5 text-ink-3 hover:bg-hover hover:text-ink"
                      >
                        <span aria-hidden className="text-base leading-none">⋯</span>
                      </button>
                    </MenuTrigger>
                  </Tooltip>
                  <MenuContent align="end">
                    <MenuItem icon={<ExternalLink className="h-4 w-4" aria-hidden />} onSelect={() => {}}>
                      Open
                    </MenuItem>
                    <MenuItem icon={<Pin className="h-4 w-4" aria-hidden />} onSelect={() => {}}>
                      Pin
                    </MenuItem>
                    <MenuSeparator />
                    <MenuItem danger icon={<Trash2 className="h-4 w-4" aria-hidden />} onSelect={() => {}}>
                      Remove
                    </MenuItem>
                  </MenuContent>
                </Menu>
              }
            />
          ))}
        </CardGrid>
        <StageNote>
          <strong className="font-[640] text-ink">Every action here is a glyph, and every glyph
          has a tooltip.</strong> A row of words at the end of each record makes the column as wide
          as its longest label and turns four actions into a sentence; the icon says it in a fixed
          square. What the icon cannot say, the tooltip and the{' '}
          <code className="font-mono text-xs">aria-label</code> both do.
          <br />
          <br />
          <strong className="font-[640] text-ink">The menu's items keep their words <em>and</em>{' '}
          take an icon.</strong> Inside an open menu there is room for both, and the pair is what
          makes a seven-item menu findable at a glance — the glyph locates the row, the word
          confirms it. The card's own actions reveal on hover <em>and</em> focus, and never carry
          anything you cannot also reach from the record's page.
        </StageNote>
      </Specimen>
    </FSection>
  );
}
