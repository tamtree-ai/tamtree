/**
 * TemplateDetailPage's rail (A7a, catalog spec §6/`08` §6): what installing
 * this package needs, what it puts in the workspace, and who published it —
 * the two things the plan named as the rail's job ("what it needs" + "who
 * signed it"), plus readiness and contents to round the four out. Read-only
 * by construction — a catalog entry owns nothing here until it is installed.
 */

import { Boxes, KeyRound, ShieldCheck, User } from 'lucide-react';

import { Identifier, RailEmpty, RailStat, RailWidget, StatusDot } from '../components/ui';
import { readinessLabel, readinessLine, readinessTone, setupMinutesLabel } from '../lib/template-card';
import type { CatalogRequires, TemplateDetail } from '../lib/templates';

const REQUIRES_LABEL: Record<keyof CatalogRequires, string> = {
  credentials: 'Credentials',
  models: 'Models',
  plugins: 'Plugins',
  mcp: 'MCP servers',
  knowledge: 'Knowledge bases',
};

export function TemplateRail({ entry }: { entry: TemplateDetail }) {
  const requiresRows = (Object.keys(REQUIRES_LABEL) as (keyof CatalogRequires)[])
    .map((key) => ({ key, label: REQUIRES_LABEL[key], count: entry.requires[key].length }))
    .filter((row) => row.count > 0);

  return (
    <div className="flex flex-col gap-4">
      <RailWidget icon={ShieldCheck} label="Readiness">
        <RailStat
          label="Status"
          value={<StatusDot tone={readinessTone(entry.readiness)} label={readinessLabel(entry.readiness)} />}
        />
        <RailStat label="Setup time" value={setupMinutesLabel(entry.setup_minutes)} />
        {entry.readiness !== 'ready' && <p className="mt-1 text-sm text-ink-2">{readinessLine(entry)}</p>}
      </RailWidget>

      <RailWidget icon={KeyRound} label="Requirements">
        {requiresRows.length === 0 ? (
          <RailEmpty>Nothing required — installs cleanly</RailEmpty>
        ) : (
          requiresRows.map((row) => <RailStat key={row.key} label={row.label} value={row.count} />)
        )}
      </RailWidget>

      <RailWidget
        icon={Boxes}
        label="Contents"
        right={`${entry.resources.length} resource${entry.resources.length === 1 ? '' : 's'}`}
      >
        {entry.resources.length === 0 ? (
          <RailEmpty>Nothing to install</RailEmpty>
        ) : (
          <div className="flex flex-col">
            {entry.resources.map((resource) => (
              <div
                key={`${resource.kind}/${resource.name}`}
                className="border-t border-line py-1.5 text-sm text-ink first:border-0"
              >
                <span className="text-ink-3">{resource.kind}:</span> {resource.display_name}
              </div>
            ))}
          </div>
        )}
      </RailWidget>

      <RailWidget icon={User} label="Publisher">
        <RailStat
          label="Author"
          value={
            entry.author.url ? (
              <a href={entry.author.url} target="_blank" rel="noreferrer" className="text-brand hover:underline">
                {entry.author.name}
              </a>
            ) : (
              entry.author.name
            )
          }
        />
        <RailStat label="License" value={entry.license ?? 'Unspecified'} />
        {entry.homepage && (
          <RailStat
            label="Homepage"
            value={
              <a href={entry.homepage} target="_blank" rel="noreferrer" className="text-brand hover:underline">
                {entry.homepage}
              </a>
            }
          />
        )}
        <RailStat label="Version" value={<Identifier>v{entry.version}</Identifier>} />
      </RailWidget>
    </div>
  );
}
