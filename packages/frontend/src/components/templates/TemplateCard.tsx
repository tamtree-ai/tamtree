/**
 * The catalog's `EntityCard` (A6, templates-page changes) — a generated
 * cover (TP-D2, the subproject's headline differentiator) above the usual
 * identity/description/chips/footer stack.
 */

import { Download, Settings2 } from 'lucide-react';

import { Button, EntityCard, Identifier, TagList } from '../ui';
import { categoryLabel, readinessLine, readinessTone, setupMinutesLabel } from '../../lib/template-card';
import type { CatalogEntry } from '../../lib/templates';
import { TemplateCover } from '../TemplateCover';

export function TemplateCard({
  entry,
  onInstall,
  onManage,
}: {
  entry: CatalogEntry;
  onInstall: () => void;
  /** B3: passed only for a workspace-tier entry this person may unpublish —
   *  its publisher, or an admin. Absent everywhere else, which is what keeps
   *  `Manage` off the bundled tier entirely. */
  onManage?: () => void;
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
      /* B3: `Manage` is unpublish-only in v1 (`01` §5, `03` §5) — there is no
       * version-bump control and no "Coming soon" hover for one, because a
       * versioning endpoint does not exist and a v1 advertising a feature it
       * does not have is worse than a v1 without it. Hover/focus-revealed
       * rather than pinned: installing is the wall's action, managing is the
       * publisher's, and `Install` above stays the card's always-on one. */
      actions={
        onManage ? (
          <Button
            size="sm"
            variant="ghost"
            icon={<Settings2 className="h-4 w-4" aria-hidden />}
            onClick={(event) => {
              event.preventDefault();
              event.stopPropagation();
              onManage();
            }}
          >
            Manage
          </Button>
        ) : undefined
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
