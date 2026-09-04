/**
 * /templates — P9.4 template gallery + import wizard (WS7/WS9,
 * demo/v2.0/templates.html). The gallery lists the packaged examples shipped
 * with the instance; "Import from file/URL" takes any §17.9 package. Both
 * paths run the same wizard: inspect (validation + security summary) →
 * mapping (bind credential/model slots to your own) → install as drafts.
 */

import { useQuery } from '@tanstack/react-query';
import { ChevronDown } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link } from 'react-router';

import { Button, LIST_PAGE_FRAME, PageHeader, TableSkeleton } from '../components/ui';
import { ImportSourceDialog } from '../components/templates/ImportSourceDialog';
import { ImportWizard } from '../components/templates/ImportWizard';
import { relativeTime } from '../lib/format';
import {
  getInstall,
  listGallery,
  listInstalls,
  type TemplateInstallResource,
  type TemplateInstallSummary,
  type TemplateSource,
} from '../lib/templates';

/** A5: the package a resource kind links to — `null` for a kind with no
 *  detail page of its own yet (a persona has only its list page; the two
 *  declarative-extension kinds get their home on the Extensions page, WS B,
 *  not built yet). */
const KIND_LINK: Record<string, ((resourceId: string) => string) | null> = {
  Flow: (id) => `/flows/${id}/edit`,
  Agent: (id) => `/agents/${id}`,
  Skill: (id) => `/skills/${id}`,
  Persona: null,
  KnowledgeBase: (id) => `/knowledge/${id}`,
  Policy: (id) => `/trust/policies/${id}`,
  KnowledgeSource: null,
  Node: null,
};

function sourceBadgeLabel(kind: TemplateInstallSummary['source_kind']): string {
  if (kind === 'gallery') return 'Gallery';
  if (kind === 'url') return 'URL';
  return 'File';
}

function InstallResourceRow({ resource }: { resource: TemplateInstallResource }) {
  const label = resource.exists ? (resource.display_name ?? resource.slug) : resource.slug;
  const linkTo = resource.exists ? KIND_LINK[resource.kind]?.(resource.resource_id) : undefined;
  return (
    <li className="flex items-center gap-2 py-1 text-xs">
      <span className="w-28 shrink-0 text-ink-3">{resource.kind}</span>
      {linkTo ? (
        <Link
          to={linkTo}
          className="text-brand-ink underline-offset-2 hover:underline"
        >
          {label}
        </Link>
      ) : (
        <span className={resource.exists ? 'text-ink-2' : 'text-ink-3 line-through'}>{label}</span>
      )}
      {!resource.exists && (
        <span className="rounded-full bg-surface-2 px-1.5 py-0.5 text-xs text-ink-3">
          deleted
        </span>
      )}
    </li>
  );
}

function InstallRow({
  install,
  expanded,
  onToggle,
}: {
  install: TemplateInstallSummary;
  expanded: boolean;
  onToggle: () => void;
}) {
  const detail = useQuery({
    queryKey: ['template-install', install.id],
    queryFn: () => getInstall(install.id),
    enabled: expanded,
  });

  return (
    <li className="border-b border-line last:border-b-0">
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={expanded}
        className="flex w-full items-center gap-3 px-4.5 py-3 text-left hover:bg-surface-2"
      >
        <span className="min-w-0 flex-1 truncate text-sm font-medium text-ink">
          {install.package_name}{' '}
          <span className="font-normal text-ink-3">v{install.package_version}</span>
        </span>
        <span className="shrink-0 rounded-full bg-surface-2 px-2 py-0.5 text-xs text-ink-2">
          {sourceBadgeLabel(install.source_kind)}
        </span>
        <span className="w-20 shrink-0 text-right text-xs text-ink-3">
          {relativeTime(install.created_at)}
        </span>
        <span className="w-28 shrink-0 truncate text-right text-xs text-ink-3">
          {install.imported_by_name ?? 'Unknown'}
        </span>
        <span className="w-20 shrink-0 text-right text-xs tabular-nums text-ink-3">
          {install.resource_count} {install.resource_count === 1 ? 'resource' : 'resources'}
        </span>
        <ChevronDown
          aria-hidden
          className={`h-4 w-4 shrink-0 text-ink-3 transition-transform ${expanded ? 'rotate-180' : ''}`}
        />
      </button>
      {expanded && (
        <div className="border-t border-line bg-surface-2 px-4.5 py-3">
          {detail.isLoading && <TableSkeleton rows={2} columns={3} />}
          {detail.isError && (
            <p className="text-xs text-danger-ink">
              Couldn’t load this package’s resources.
            </p>
          )}
          {detail.data && (
            <ul>
              {detail.data.resources.map((resource) => (
                <InstallResourceRow key={`${resource.kind}/${resource.slug}`} resource={resource} />
              ))}
            </ul>
          )}
        </div>
      )}
    </li>
  );
}

/** A5: what each import created — above the gallery, since what you already
 *  have reads before what you could add. Renders nothing on a workspace with
 *  no installs, so a fresh workspace sees today's page unchanged. */
function InstalledPackages({
  highlightInstallId,
}: {
  /** Set right after an install, to land it pre-expanded — see the wizard's
   *  "View package" action, which is the only way to reach this without
   *  reading the whole list. */
  highlightInstallId: string | null;
}) {
  const installs = useQuery({ queryKey: ['template-installs'], queryFn: listInstalls });
  const [expandedId, setExpandedId] = useState<string | null>(highlightInstallId);
  useEffect(() => {
    if (highlightInstallId) setExpandedId(highlightInstallId);
  }, [highlightInstallId]);

  // A failed fetch must not read as "no installs" — that's a fact worth
  // showing, distinct from staying silent for a genuinely empty workspace.
  if (installs.isError) {
    return (
      <div className="mb-8">
        <h2 className="text-base font-semibold text-ink">Installed packages</h2>
        <p className="mt-3 text-sm text-danger-ink">Couldn’t load your installed packages.</p>
      </div>
    );
  }

  const items = installs.data?.items ?? [];
  if (items.length === 0) return null;

  return (
    <div className="mb-8">
      <h2 className="text-base font-semibold text-ink">Installed packages</h2>
      <div className="mt-3 overflow-hidden rounded border border-line bg-surface">
        <ul>
          {items.map((install) => (
            <InstallRow
              key={install.id}
              install={install}
              expanded={expandedId === install.id}
              onToggle={() => setExpandedId((current) => (current === install.id ? null : install.id))}
            />
          ))}
        </ul>
      </div>
    </div>
  );
}

export function TemplatesPage() {
  const gallery = useQuery({ queryKey: ['template-gallery'], queryFn: listGallery });
  const [picking, setPicking] = useState(false);
  const [source, setSource] = useState<TemplateSource | null>(null);
  const [highlightInstallId, setHighlightInstallId] = useState<string | null>(null);

  return (
    <div className={LIST_PAGE_FRAME}>
      <PageHeader
        sticky
        title="Templates"
        lede="Ready-made setups you install as drafts, then make your own."
        docs="package/templates"
        actions={<Button onClick={() => setPicking(true)}>Import from file or URL</Button>}
      />

      <InstalledPackages highlightInstallId={highlightInstallId} />

      {gallery.isLoading && <TableSkeleton className="mt-6" rows={4} columns={3} />}
      {gallery.isError && (
        <p className="mt-6 text-sm text-danger-ink">Couldn’t load the gallery.</p>
      )}
      {gallery.data && gallery.data.items.length === 0 && (
        <p className="mt-6 text-sm text-ink-3">
          No packaged templates on this instance yet — import one from a file or URL.
        </p>
      )}
      {gallery.data && gallery.data.items.length > 0 && (
        <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {gallery.data.items.map((entry) => (
            <div
              key={entry.name}
              className="flex flex-col rounded border border-line bg-surface p-5"
            >
              <div className="flex items-baseline justify-between gap-2">
                <h2 className="text-lg font-semibold text-ink">{entry.name}</h2>
                <span className="text-sm text-ink-3">v{entry.version}</span>
              </div>
              <p className="mt-1.5 flex-1 text-sm text-ink-2">{entry.description}</p>
              <div className="mt-4">
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => setSource({ gallery: entry.name })}
                >
                  Install
                </Button>
              </div>
            </div>
          ))}
        </div>
      )}

      {picking && (
        <ImportSourceDialog
          onClose={() => setPicking(false)}
          onPick={(picked) => {
            setPicking(false);
            setSource(picked);
          }}
        />
      )}
      {source && (
        <ImportWizard
          source={source}
          onClose={() => setSource(null)}
          onViewPackage={(installId) => {
            setHighlightInstallId(installId);
            setSource(null);
          }}
        />
      )}
    </div>
  );
}
