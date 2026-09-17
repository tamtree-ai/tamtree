/**
 * /templates — the template catalog + import wizard (WS7/WS9, catalog spec
 * `changes/2026-07-20-templates-page/02-catalog-metadata-spec.md`). `A5`: the
 * page shell converged onto `.claude/skills/listing-page`'s benchmark shape
 * — `StatStrip` → `ListToolbar` (search, category + readiness filters per
 * `08`'s R1) → `Tabs` (tier) → `CardGrid` → `Pagination`. Import-from-file/URL
 * takes any §17.9 package and runs the same wizard as a catalog install:
 * inspect (validation + security summary) → mapping (bind credential/model
 * slots to your own) → install as drafts.
 */

import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ChevronDown, SlidersHorizontal } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router';

import {
  Button,
  CardGrid,
  EmptyState,
  EntityCardSkeleton,
  FilterChip,
  LIST_PAGE_FRAME,
  ListToolbar,
  PageHeader,
  Pagination,
  Skeleton,
  StatStrip,
  StatTile,
  TabCount,
  Tabs,
  TabsList,
  TabsTrigger,
  TableSkeleton,
} from '../components/ui';
import { ImportSourceDialog } from '../components/templates/ImportSourceDialog';
import { ImportWizard } from '../components/templates/ImportWizard';
import { TemplateCard } from '../components/templates/TemplateCard';
import { UnpublishTemplateDialog } from '../components/templates/UnpublishTemplateDialog';
import { relativeTime } from '../lib/format';
import { useSession } from '../lib/session';
import { clampPage, pageCountOf, pageSlice } from '../lib/pagination';
import { categoryLabel } from '../lib/template-card';
import {
  getInstall,
  listCatalog,
  listInstalls,
  type CatalogEntry,
  type CatalogReadiness,
  type TemplateInstallResource,
  type TemplateInstallSummary,
  type TemplateSource,
} from '../lib/templates';

/* ---------- module constants ------------------------------------------- */

type Tier = 'official' | 'workspace' | 'community' | 'registry';

/** Wave A only populates `official` (catalog spec §4) — the other three are
 *  real axes of the eventual four-tier model, not placeholders, so they stay
 *  in the tab row with an honest `0` rather than being hidden. */
const TIERS: { key: Tier; label: string }[] = [
  { key: 'official', label: 'Official' },
  { key: 'workspace', label: 'Workspace' },
  { key: 'community', label: 'Community' },
  { key: 'registry', label: 'Registry' },
];

const ANY_CATEGORY = '';
const ANY_READINESS = '';

const READINESS_OPTIONS: { value: CatalogReadiness | ''; label: string }[] = [
  { value: ANY_READINESS, label: 'Any readiness' },
  { value: 'ready', label: 'Ready to install' },
  { value: 'needs-setup', label: 'Needs setup' },
  { value: 'blocked', label: 'Blocked' },
];

type SortKey = 'recommended' | 'name' | 'setup-time';

const DEFAULT_SORT: SortKey = 'recommended';

const SORT_OPTIONS: { value: SortKey; label: string }[] = [
  { value: 'recommended', label: 'Recommended' },
  { value: 'name', label: 'Name' },
  { value: 'setup-time', label: 'Quickest setup' },
];

const PAGE_SIZE = 12;
const LOADING_CARD_COUNT = 6;

const nf = new Intl.NumberFormat('en-US');

/* ---------- filter predicates: pure, so they stay testable -------------- */

function matchesSearch(entry: CatalogEntry, needle: string): boolean {
  if (!needle) return true;
  return `${entry.title} ${entry.description}`.toLowerCase().includes(needle);
}

/* ---------- zone 4: stat strip ------------------------------------------ */

function TemplatesStatStrip({
  items,
  installedCount,
}: {
  items: CatalogEntry[] | undefined;
  installedCount: number | undefined;
}) {
  if (!items) {
    return (
      <>
        {Array.from({ length: 4 }, (_, i) => (
          <div key={i} className="flex flex-col rounded border border-line bg-surface px-4 py-3.5">
            <Skeleton className="h-3 w-24" />
            <Skeleton className="mt-2 h-6 w-12" />
          </div>
        ))}
      </>
    );
  }
  const ready = items.filter((e) => e.readiness === 'ready').length;
  const needsSetup = items.filter((e) => e.readiness === 'needs-setup').length;
  return (
    <>
      <StatTile label="Templates available" value={nf.format(items.length)} detail="In this instance's catalog" />
      <StatTile
        label="Ready to install"
        value={nf.format(ready)}
        detail="Every credential and model slot already satisfied"
      />
      <StatTile
        label="Needs setup"
        value={nf.format(needsSetup)}
        detail="A credential or model you can bind during install"
        tone={needsSetup > 0 ? 'alert' : undefined}
      />
      <StatTile
        label="Installed here"
        value={installedCount === undefined ? '—' : nf.format(installedCount)}
        detail={installedCount === undefined ? 'Not measured' : 'Packages imported into this workspace'}
      />
    </>
  );
}

/* ---------- installed packages (unchanged from A3) ---------------------- */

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
        <Link to={linkTo} className="text-brand-ink underline-offset-2 hover:underline">
          {label}
        </Link>
      ) : (
        <span className={resource.exists ? 'text-ink-2' : 'text-ink-3 line-through'}>{label}</span>
      )}
      {!resource.exists && (
        <span className="rounded-full bg-surface-2 px-1.5 py-0.5 text-xs text-ink-3">deleted</span>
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
          {install.package_name} <span className="font-normal text-ink-3">v{install.package_version}</span>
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
          {detail.isError && <p className="text-xs text-danger-ink">Couldn’t load this package’s resources.</p>}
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

/** What each import created — above the catalog, since what you already have
 *  reads before what you could add. Renders nothing on a workspace with no
 *  installs, so a fresh workspace sees the catalog unchanged. */
function InstalledPackages({ highlightInstallId }: { highlightInstallId: string | null }) {
  const installs = useQuery({ queryKey: ['template-installs'], queryFn: listInstalls });
  const [expandedId, setExpandedId] = useState<string | null>(highlightInstallId);
  useEffect(() => {
    if (highlightInstallId) setExpandedId(highlightInstallId);
  }, [highlightInstallId]);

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

/* ---------- the page ------------------------------------------------------ */

export function TemplatesPage() {
  const queryClient = useQueryClient();
  const catalog = useQuery({ queryKey: ['template-catalog'], queryFn: listCatalog });
  const installs = useQuery({ queryKey: ['template-installs'], queryFn: listInstalls });

  const session = useSession();
  /* B3: `Manage` belongs to the entry's publisher and to admins — the same
     rule `delete_workspace_template` enforces, mirrored here so the button
     is absent rather than present-and-refused. An admin is who you escalate
     to when the publisher has left. */
  const isAdmin = session.data?.role === 'admin' || session.data?.role === 'owner';
  const canManage = (entry: CatalogEntry) =>
    entry.trust === 'workspace' &&
    entry.template_id != null &&
    (isAdmin || (session.data != null && entry.published_by === session.data.id));

  const [picking, setPicking] = useState(false);
  const [source, setSource] = useState<TemplateSource | null>(null);
  const [highlightInstallId, setHighlightInstallId] = useState<string | null>(null);
  const [managing, setManaging] = useState<CatalogEntry | null>(null);

  const [search, setSearch] = useState('');
  const [category, setCategory] = useState(ANY_CATEGORY);
  const [readiness, setReadiness] = useState<CatalogReadiness | ''>(ANY_READINESS);
  const [tier, setTier] = useState<Tier>('official');
  const [sort, setSort] = useState<SortKey>(DEFAULT_SORT);
  const [page, setPage] = useState(1);
  const [filtersOpen, setFiltersOpen] = useState(false);

  const allEntries = useMemo(() => catalog.data?.items ?? [], [catalog.data]);

  // At Wave A every catalog entry ships `trust: "official"` — every other
  // tab's count is real and honestly `0` rather than hidden.
  const tierCounts = useMemo(
    () =>
      Object.fromEntries(TIERS.map((t) => [t.key, allEntries.filter((e) => e.trust === t.key).length])) as Record<
        Tier,
        number
      >,
    [allEntries],
  );

  // Options come from the data, not a hardcoded list — a filter offering a
  // value no template has is a dead end you can select.
  const categoryOptions = useMemo(
    () =>
      [...new Set(allEntries.map((e) => e.category))]
        .sort()
        .map((value) => ({ value, label: categoryLabel(value) })),
    [allEntries],
  );

  const activeFilters = (category === ANY_CATEGORY ? 0 : 1) + (readiness === ANY_READINESS ? 0 : 1);
  const needle = search.trim().toLowerCase();

  const visible = useMemo(() => {
    const filtered = allEntries.filter(
      (entry) =>
        entry.trust === tier &&
        matchesSearch(entry, needle) &&
        (category === ANY_CATEGORY || entry.category === category) &&
        (readiness === ANY_READINESS || entry.readiness === readiness),
    );
    const compare = (a: CatalogEntry, b: CatalogEntry) => {
      switch (sort) {
        case 'name':
          return a.title.localeCompare(b.title);
        case 'setup-time':
          return a.setup_minutes - b.setup_minutes;
        case 'recommended':
          return 0; // the catalog's own order
      }
    };
    return [...filtered].sort(compare);
  }, [allEntries, tier, needle, category, readiness, sort]);

  const pageCount = pageCountOf(visible.length, PAGE_SIZE);
  const current = clampPage(page, pageCount);
  const pageRows = pageSlice(visible, current, PAGE_SIZE);

  /** Leaves `sort` and `tier` alone — an ordering or tier choice never causes
   *  an empty result by itself the way search/category/readiness do. */
  function clearFilters() {
    setSearch('');
    setCategory(ANY_CATEGORY);
    setReadiness(ANY_READINESS);
    setPage(1);
  }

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

      {catalog.isLoading && (
        <>
          <StatStrip className="mt-6">
            <TemplatesStatStrip items={undefined} installedCount={undefined} />
          </StatStrip>
          <CardGrid className="mt-6">
            {Array.from({ length: LOADING_CARD_COUNT }, (_, i) => (
              <EntityCardSkeleton key={i} />
            ))}
          </CardGrid>
        </>
      )}

      {catalog.isError && (
        <p className="mt-6 text-sm text-danger-ink">Couldn’t load the template catalog — refresh to try again.</p>
      )}

      {catalog.data && allEntries.length === 0 && (
        <EmptyState
          className="mt-6"
          title="No templates on this instance yet."
          detail="A template is a ready-made pipeline, crew, or knowledge base you install as drafts and make your own. Import one from a file or URL to get started."
          action={
            <Button variant="secondary" onClick={() => setPicking(true)}>
              Import from file or URL
            </Button>
          }
        />
      )}

      {catalog.data && allEntries.length > 0 && (
        <>
          <StatStrip className="mt-6">
            <TemplatesStatStrip items={allEntries} installedCount={installs.data?.items.length} />
          </StatStrip>

          <ListToolbar
            className="mt-6"
            search={{
              value: search,
              onChange: (value) => {
                setSearch(value);
                setPage(1);
              },
              placeholder: 'Search templates…',
              label: 'Search templates',
            }}
            trailing={
              <>
                <Button
                  variant="secondary"
                  size="sm"
                  icon={<SlidersHorizontal className="h-4 w-4" aria-hidden />}
                  aria-expanded={filtersOpen}
                  aria-controls="template-filters"
                  onClick={() => setFiltersOpen((open) => !open)}
                >
                  Filters
                  {activeFilters > 0 && (
                    <span className="ml-0.5 grid h-[18px] min-w-[18px] place-items-center rounded-full bg-brand-soft px-1 text-xs font-semibold text-brand-ink tabular-nums">
                      {activeFilters}
                    </span>
                  )}
                </Button>
                <FilterChip
                  label={`Sort: ${SORT_OPTIONS.find((o) => o.value === sort)?.label}`}
                  options={SORT_OPTIONS}
                  selected={sort}
                  defaultValue={DEFAULT_SORT}
                  onSelect={(value) => setSort(value as SortKey)}
                />
              </>
            }
          />

          {filtersOpen && (
            <div
              id="template-filters"
              className="mt-3 flex flex-wrap items-center gap-2 rounded border border-line bg-nested px-3 py-2.5"
            >
              <span className="text-xs font-semibold tracking-[0.06em] text-ink-3 uppercase">Filter by</span>
              <FilterChip
                label="Category"
                options={[{ value: ANY_CATEGORY, label: 'Any category' }, ...categoryOptions]}
                selected={category || undefined}
                onSelect={(value) => {
                  setCategory(value);
                  setPage(1);
                }}
              />
              <FilterChip
                label="Readiness"
                options={READINESS_OPTIONS}
                selected={readiness || undefined}
                onSelect={(value) => {
                  setReadiness(value as CatalogReadiness | '');
                  setPage(1);
                }}
              />
              {activeFilters > 0 && (
                <Button size="sm" variant="ghost" className="ml-auto" onClick={clearFilters}>
                  Clear filters
                </Button>
              )}
            </div>
          )}

          <Tabs
            className="mt-3"
            value={tier}
            onValueChange={(value) => {
              setTier(value as Tier);
              setPage(1);
            }}
          >
            <TabsList aria-label="Template source" variant="underline">
              {TIERS.map((t) => (
                <TabsTrigger key={t.key} value={t.key}>
                  {t.label} <TabCount count={tierCounts[t.key]} active={tier === t.key} />
                </TabsTrigger>
              ))}
            </TabsList>
          </Tabs>

          {visible.length === 0 && tier === 'workspace' && tierCounts.workspace === 0 ? (
            /* B3: an empty workspace tab is not a failed filter. Nothing has
               been published here yet, and the way to change that is in a
               workflow's own editor rather than on this page — so this state
               says where to go instead of offering a Clear filters button
               that would change nothing. */
            <EmptyState
              className="mt-6"
              title="Nothing published from this workspace yet."
              detail="Open a workflow, then ⋯ → Publish as template. It joins this tab, and anyone here can install a copy of it."
            />
          ) : visible.length === 0 ? (
            <EmptyState
              className="mt-6"
              variant="results"
              title="No templates match these filters."
              detail="Try a different search, tab, or filter."
              action={
                <Button className="mt-4" variant="secondary" onClick={clearFilters}>
                  Clear filters
                </Button>
              }
            />
          ) : (
            <>
              <CardGrid className="mt-4">
                {pageRows.map((entry) => (
                  <TemplateCard
                    key={entry.id}
                    entry={entry}
                    /* B3: a workspace entry's package lives in the object
                       store, not in `examples/templates/` — `gallery:` would
                       404 on it. `package_url` is the catalog spec's internal
                       reference, which for this tier is the published slug. */
                    onInstall={() =>
                      setSource(
                        entry.trust === 'workspace'
                          ? { workspace: entry.package_url }
                          : { gallery: entry.name },
                      )
                    }
                    onManage={canManage(entry) ? () => setManaging(entry) : undefined}
                  />
                ))}
              </CardGrid>
              <div className="mt-4 overflow-hidden rounded border border-line bg-surface">
                <Pagination
                  page={current}
                  pageCount={pageCount}
                  onPageChange={setPage}
                  total={visible.length}
                  pageSize={PAGE_SIZE}
                />
              </div>
            </>
          )}
        </>
      )}

      {managing && managing.template_id && (
        <UnpublishTemplateDialog
          entry={managing}
          templateId={managing.template_id}
          onClose={() => setManaging(null)}
          onUnpublished={() => setManaging(null)}
        />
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
            void queryClient.invalidateQueries({ queryKey: ['template-catalog'] });
          }}
        />
      )}
    </div>
  );
}
