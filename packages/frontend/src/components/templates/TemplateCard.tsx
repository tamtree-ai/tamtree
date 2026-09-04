/**
 * The catalog's `EntityCard` (A6, templates-page changes) — a generated
 * cover (TP-D2, the subproject's headline differentiator) above the usual
 * identity/description/chips/footer stack.
 */

import { Download } from 'lucide-react';

import { Button, EntityCard, Identifier, TagList } from '../ui';
import { categoryLabel, readinessLine, readinessTone, setupMinutesLabel } from '../../lib/template-card';
import type { CatalogEntry } from '../../lib/templates';
import { TemplateCover } from '../TemplateCover';

export function TemplateCard({
  entry,
  onInstall,
}: {
  entry: CatalogEntry;
  onInstall: () => void;
}) {
  return (
    <EntityCard
      to={`/templates/${entry.id}`}
      tone={readinessTone(entry.readiness)}
      cover={
        <TemplateCover
          entry={{
            id: entry.id,
            name: entry.name,
            title: entry.title,
            category: entry.category,
            integrations: entry.integrations,
            shape: entry.shape,
          }}
        />
      }
      title={entry.title}
      badge={<Identifier>v{entry.version}</Identifier>}
      description={entry.description || <span className="italic">No description yet</span>}
      chips={
        <>
          <span className="rounded-full border border-line bg-nested px-2 py-0.5 text-xs text-ink-2">
            {categoryLabel(entry.category)}
          </span>
          <TagList tags={entry.integrations} max={3} />
        </>
      }
      footer={
        <>
          <span>{readinessLine(entry)}</span>
          <span className="shrink-0">{setupMinutesLabel(entry.setup_minutes)}</span>
        </>
      }
      /* Always visible, not hover-revealed (unlike `actions`): installing is
       * this page's one primary action, so it gets the `pin` slot's
       * always-on treatment rather than `EntityCard`'s hover/focus-only one.
       * `to` still points at the future detail route (A7a, owed) — the
       * button stops its own click from following it. */
      pin={
        <Button
          size="sm"
          variant="secondary"
          icon={<Download className="h-4 w-4" aria-hidden />}
          onClick={(event) => {
            event.preventDefault();
            event.stopPropagation();
            onInstall();
          }}
        >
          Install
        </Button>
      }
    />
  );
}
