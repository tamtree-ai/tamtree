/**
 * /flows — the workflows list (P2.6): every draft in the workspace, newest
 * change first, plus the WS9 entry point ("New workflow" → choose pipeline
 * or crew → starter draft → straight into the canvas). P9.3 adds organization:
 * a folder/tag filter bar, folder + tag chips per row, and an Organize dialog
 * that files a flow and edits its tags (with inline tag/folder create).
 *
 * Listing conformance (PR2 of the `/flows` conformance plan): the page frame
 * — shell header, lede, stat strip, toolbar, tabs — converges onto the shared
 * listing-page shape (`AgentsPage.tsx` is the benchmark). The Results zone
 * (cards/table/`FlowActionsMenu`) is deliberately **not** touched here: it
 * stays the pre-existing hand-rolled table, now fed by the shared
 * `visibleFlows` array so the new toolbar/tabs actually filter it. A
 * `ViewToggle`/cards option is deferred to PR3 alongside `CardGrid` +
 * `EntityCard` — shipping a toggle to a view with no renderer would be a
 * half-finished control. D1: create stays the `NewWorkflowDialog` modal (the
 * pipeline/crew fork needs explanatory copy no inline field captures, and
 * ~20 e2e specs depend on it) — the header action always reads "New workflow"
 * with a `Plus` icon, no `Plus`/`X` toggle, since nothing inline opens.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { GitBranch, Plus } from 'lucide-react';
import { useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router';

import { Button } from '../components/ui/button';
import { EmptyState } from '../components/ui/empty-state';
import { FilterChip } from '../components/ui/filter-chip';
import { fieldClass, Input } from '../components/ui/input';
import { ListToolbar } from '../components/ui/list-toolbar';
import { Modal } from '../components/ui/modal';
import { Skeleton } from '../components/ui/skeleton';
import { StatStrip } from '../components/ui/stat-strip';
import { StatTile } from '../components/ui/stat-tile';
import { TabCount, Tabs, TabsList, TabsTrigger } from '../components/ui/tabs';
import { newNodeInstance } from '../editor/convert';
import type { FlowDefinition, NodeManifest } from '../editor/types';
import { usePageHeader } from '../layouts/AppShell';
import { api, ApiError } from '../lib/api';
import {
  createFlow,
  duplicateFlow,
  getFlowsRollup,
  listFlows,
  type FlowRollupTotals,
  type StudioFlow,
} from '../lib/flows';
import { relativeTime } from '../lib/format';
import {
  createFolder,
  createTag,
  listFolders,
  listTags,
  setFlowOrganization,
  type Folder,
  type Tag,
} from '../lib/organization';
import { downloadFlowExport } from '../lib/templates';
import { NewWorkflowDialog } from './NewWorkflowDialog';

const nf = new Intl.NumberFormat('en-US');
const money = (value: string | number) => `$${Number(value).toFixed(2)}`;
const formatRunTime = (ms: number | null): string => (ms == null ? '—' : `${(ms / 1000).toFixed(1)}s`);

type Delta = { label: string; direction: 'up' | 'down' | 'flat' };

function countDelta(current: number, prev: number): Delta {
  const diff = current - prev;
  if (diff === 0) return { label: '0', direction: 'flat' };
  return { label: `${diff > 0 ? '+' : ''}${nf.format(diff)}`, direction: diff > 0 ? 'up' : 'down' };
}

function spendDelta(current: number, prev: number): Delta {
  const diff = current - prev;
  if (Math.abs(diff) < 0.005) return { label: '$0.00', direction: 'flat' };
  return {
    label: `${diff > 0 ? '+' : '-'}$${Math.abs(diff).toFixed(2)}`,
    direction: diff > 0 ? 'up' : 'down',
  };
}

/** Zone 4: the stat strip, factored so the loading branch (`totals`
 *  `undefined`) and the loaded branch render the exact same shape — a rollup
 *  failure degrades to `—` and must never blank the list underneath it. */
function FlowsStatStrip({
  totals,
  rollupFailed,
}: {
  totals: FlowRollupTotals | undefined;
  rollupFailed: boolean;
}) {
  const pending = <Skeleton className="h-[26px] w-10" />;
  const pendingDetail = <Skeleton className="h-3 w-24" />;
  const fallback = rollupFailed ? '—' : pending;
  const fallbackDetail = rollupFailed ? '—' : pendingDetail;

  return (
    <StatStrip className="mt-6">
      <StatTile
        label="Workflows"
        value={totals ? nf.format(totals.flows_total) : fallback}
        detail={totals ? `${nf.format(totals.added_this_month)} added this month` : fallbackDetail}
      />
      <StatTile
        label="Runs · last 7 days"
        value={totals ? nf.format(totals.runs) : fallback}
        delta={totals ? countDelta(totals.runs, totals.runs_prev) : undefined}
        detail={totals ? `${nf.format(totals.runs_prev)} in the previous 7 days` : fallbackDetail}
      />
      <StatTile
        label="Avg run time"
        value={totals ? formatRunTime(totals.avg_run_ms) : fallback}
        detail={
          !totals
            ? fallbackDetail
            : totals.avg_run_ms == null
              ? 'No completed runs in the last 7 days'
              : `Across ${nf.format(totals.runs)} runs`
        }
      />
      <StatTile
        label="Spend · last 7 days"
        value={totals ? money(totals.spend_usd) : fallback}
        delta={totals ? spendDelta(totals.spend_usd, totals.spend_prev) : undefined}
        detail={totals ? `${money(totals.spend_prev)} in the previous 7 days` : fallbackDetail}
      />
    </StatStrip>
  );
}

type TabKey = 'all' | 'recent' | 'updated' | 'stale';

const TABS: { key: TabKey; label: string }[] = [
  { key: 'all', label: 'All' },
  { key: 'recent', label: 'Recently run' },
  { key: 'updated', label: 'Recently updated' },
  { key: 'stale', label: 'Not run in 30 days' },
];

const SEVEN_DAYS_MS = 7 * 24 * 60 * 60 * 1000;

function matchesSearch(flow: StudioFlow, needle: string): boolean {
  if (!needle) return true;
  const hay = `${flow.name} ${flow.description ?? ''}`.toLowerCase();
  return hay.includes(needle);
}

type SortKey = 'name' | 'updated' | 'used' | 'spend';

const SORT_OPTIONS: { value: SortKey; label: string }[] = [
  { value: 'name', label: 'Name' },
  { value: 'updated', label: 'Recently updated' },
  { value: 'used', label: 'Most run' },
  { value: 'spend', label: 'Highest spend' },
];

const TRIGGER_TYPE = 'tamtree.manual_trigger';
const AGENT_TYPE = 'tamtree.agent';

export type WorkflowKind = 'pipeline' | 'crew';

export function pipelineStarterDefinition(
  manifests: Map<string, NodeManifest>,
): FlowDefinition {
  const trigger = manifests.get(TRIGGER_TYPE);
  const nodes = trigger ? [newNodeInstance(trigger, { x: 80, y: 160 }, new Set())] : [];
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes,
    connections: [],
    nodes_in_order: nodes.map((node) => node.id),
  };
}

/** WS9 crew journey: Agent root on a blank canvas — no trigger placeholder. */
export function crewStarterDefinition(manifests: Map<string, NodeManifest>): FlowDefinition {
  const agent = manifests.get(AGENT_TYPE);
  const nodes = agent ? [newNodeInstance(agent, { x: 80, y: 160 }, new Set())] : [];
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'crew',
    nodes,
    connections: [],
    nodes_in_order: nodes.map((node) => node.id),
  };
}

/** @deprecated use pipelineStarterDefinition */
export const starterDefinition = pipelineStarterDefinition;

export function starterDefinitionFor(
  kind: WorkflowKind,
  manifests: Map<string, NodeManifest>,
): FlowDefinition {
  return kind === 'crew' ? crewStarterDefinition(manifests) : pipelineStarterDefinition(manifests);
}

/** Plain-language copy for an export refusal — 422 `secret_material_found`
 * means the flow's closure (prompts, skills, configs) carries secret-looking
 * text that must not leave the workspace in a package. */
export function exportErrorMessage(cause: unknown, flowName: string): string {
  if (cause instanceof ApiError && cause.code === 'secret_material_found') {
    const findings = Array.isArray(cause.detail) ? ` Found in: ${cause.detail.join('; ')}.` : '';
    return (
      `“${flowName}” can't be exported — it contains text that looks like a secret.` +
      `${findings} Move secrets into Credentials, then try again.`
    );
  }
  return cause instanceof Error ? cause.message : 'Could not export the workflow.';
}

/** Move-and-tag dialog: full-set assignment via PUT /api/flows/{id}/organization. */
function OrganizeDialog({
  flow,
  folders,
  tags,
  onClose,
}: {
  flow: StudioFlow;
  folders: Folder[];
  tags: Tag[];
  onClose: () => void;
}) {
  const queryClient = useQueryClient();
  const [folderId, setFolderId] = useState<string>(flow.folder_id ?? '');
  const [tagIds, setTagIds] = useState<string[]>(flow.tags.map((tag) => tag.id));
  const [newTag, setNewTag] = useState('');
  const [newFolder, setNewFolder] = useState('');

  const addTag = useMutation({
    mutationFn: () => createTag({ name: newTag.trim() }),
    onSuccess: (tag) => {
      setTagIds((current) => [...current, tag.id]);
      setNewTag('');
      void queryClient.invalidateQueries({ queryKey: ['tags'] });
    },
  });

  const addFolder = useMutation({
    mutationFn: () => createFolder({ name: newFolder.trim() }),
    onSuccess: (folder) => {
      setFolderId(folder.id);
      setNewFolder('');
      void queryClient.invalidateQueries({ queryKey: ['folders'] });
    },
  });

  const save = useMutation({
    mutationFn: () =>
      setFlowOrganization(flow.id, { folder_id: folderId || null, tag_ids: tagIds }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['flows'] });
      onClose();
    },
  });

  const toggleTag = (id: string) =>
    setTagIds((current) =>
      current.includes(id) ? current.filter((tag) => tag !== id) : [...current, id],
    );

  return (
    <Modal
      isOpen
      onClose={onClose}
      title="Organize workflow"
      description={`File “${flow.name}” into a folder and manage its tags.`}
      footer={
        <>
          {save.isError && (
            <p className="mr-auto self-center text-[12.5px] text-critical-ink">
              {save.error instanceof Error ? save.error.message : 'Could not save.'}
            </p>
          )}
          <Button variant="ghost" size="sm" onClick={onClose}>
            Cancel
          </Button>
          <Button size="sm" disabled={save.isPending} onClick={() => save.mutate()}>
            {save.isPending ? 'Saving…' : 'Save'}
          </Button>
        </>
      }
    >
      <div className="space-y-5">
        <div>
          <label htmlFor="organize-folder" className="text-[13px] font-semibold text-ink">
            Folder
          </label>
          <select
            id="organize-folder"
            className={`${fieldClass} mt-1.5`}
            value={folderId}
            onChange={(event) => setFolderId(event.target.value)}
          >
            <option value="">No folder</option>
            {folders.map((folder) => (
              <option key={folder.id} value={folder.id}>
                {folder.name}
              </option>
            ))}
          </select>
          <form
            className="mt-2 flex gap-2"
            onSubmit={(event) => {
              event.preventDefault();
              if (newFolder.trim()) addFolder.mutate();
            }}
          >
            <Input
              aria-label="New folder name"
              placeholder="New folder…"
              value={newFolder}
              onChange={(event) => setNewFolder(event.target.value)}
            />
            <Button
              type="submit"
              variant="ghost"
              size="sm"
              disabled={addFolder.isPending || !newFolder.trim()}
            >
              Add
            </Button>
          </form>
        </div>

        <div>
          <p className="text-[13px] font-semibold text-ink">Tags</p>
          {tags.length === 0 && (
            <p className="mt-1.5 text-[12.5px] text-ink-3">No tags yet — create one below.</p>
          )}
          {tags.length > 0 && (
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              {tags.map((tag) => {
                const on = tagIds.includes(tag.id);
                return (
                  <button
                    key={tag.id}
                    type="button"
                    aria-pressed={on}
                    onClick={() => toggleTag(tag.id)}
                    className={`rounded-full border px-2.5 py-1 text-[12.5px] font-medium ${
                      on
                        ? 'border-brand bg-brand-soft text-brand-ink'
                        : 'border-hairline-2 text-ink-2 hover:bg-surface-2'
                    }`}
                  >
                    {tag.name}
                  </button>
                );
              })}
            </div>
          )}
          <form
            className="mt-2 flex gap-2"
            onSubmit={(event) => {
              event.preventDefault();
              if (newTag.trim()) addTag.mutate();
            }}
          >
            <Input
              aria-label="New tag name"
              placeholder="New tag…"
              value={newTag}
              onChange={(event) => setNewTag(event.target.value)}
            />
            <Button
              type="submit"
              variant="ghost"
              size="sm"
              disabled={addTag.isPending || !newTag.trim()}
            >
              Add tag
            </Button>
          </form>
          {addTag.isError && (
            <p className="mt-1 text-[12.5px] text-critical-ink">
              {addTag.error instanceof Error ? addTag.error.message : 'Could not create the tag.'}
            </p>
          )}
        </div>
      </div>
    </Modal>
  );
}

export function FlowsPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [dialogOpen, setDialogOpen] = useState(false);
  const [kind, setKind] = useState<WorkflowKind>('pipeline');
  const [organizing, setOrganizing] = useState<StudioFlow | null>(null);

  // Filtering moved client-side (listing conformance): one unfiltered
  // workspace fetch, filtered/sorted/searched in the browser. `list_flows`
  // keeps its `folder_id`/`tag_id` server params for other callers, but this
  // page no longer passes them, so the query key drops the filter object.
  const flows = useQuery({ queryKey: ['flows'], queryFn: () => listFlows() });
  const rollup7 = useQuery({ queryKey: ['flows-rollup', 7], queryFn: () => getFlowsRollup(7) });
  // Only the "Not run in 30 days" tab needs this — its definition is pinned
  // to a 30-day window independent of the page's 7-day headline figures.
  const rollup30 = useQuery({ queryKey: ['flows-rollup', 30], queryFn: () => getFlowsRollup(30) });
  const folders = useQuery({ queryKey: ['folders'], queryFn: listFolders });
  const tags = useQuery({ queryKey: ['tags'], queryFn: listTags });
  const manifestsQuery = useQuery({
    queryKey: ['node-types'],
    queryFn: () => api<{ items: NodeManifest[] }>('/api/node-types'),
    staleTime: 5 * 60_000,
  });

  const [search, setSearch] = useState('');
  const [folderFilter, setFolderFilter] = useState('');
  const [tagFilter, setTagFilter] = useState('');
  const [tab, setTab] = useState<TabKey>('all');
  const [sort, setSort] = useState<SortKey>('name');

  const folderName = (id: string | null): string | null =>
    id ? (folders.data?.items.find((folder) => folder.id === id)?.name ?? null) : null;

  const create = useMutation({
    mutationFn: (workflowKind: WorkflowKind) => {
      const manifests = new Map(
        (manifestsQuery.data?.items ?? []).map((manifest) => [manifest.name, manifest]),
      );
      const definition = starterDefinitionFor(workflowKind, manifests);
      return createFlow('Untitled workflow', definition, workflowKind);
    },
    onSuccess: (flow) => {
      setDialogOpen(false);
      void queryClient.invalidateQueries({ queryKey: ['flows'] });
      void navigate(`/flows/${flow.id}/edit`);
    },
  });

  const [exportError, setExportError] = useState<string | null>(null);
  const exportFlow = useMutation({
    mutationFn: (flow: StudioFlow) => downloadFlowExport(flow.id),
    onMutate: () => setExportError(null),
    onError: (cause, flow) => setExportError(exportErrorMessage(cause, flow.name)),
  });

  const duplicate = useMutation({
    mutationFn: (flow: StudioFlow) => duplicateFlow(flow.id),
    onSuccess: (copy) => {
      void queryClient.invalidateQueries({ queryKey: ['flows'] });
      void navigate(`/flows/${copy.id}/edit`);
    },
  });

  const openDialog = () => {
    setKind('pipeline');
    setDialogOpen(true);
  };

  // D1: create stays a modal — the header action always reads "New workflow"
  // with a `Plus` icon (no `Plus`/`X` toggle, since nothing inline opens).
  const headerAction = useMemo(
    () => (
      <Button
        onClick={openDialog}
        disabled={create.isPending || !manifestsQuery.data}
        icon={<Plus className="h-4 w-4" aria-hidden />}
      >
        New workflow
      </Button>
    ),
    [create.isPending, manifestsQuery.data],
  );
  usePageHeader({ title: 'Workflows', icon: GitBranch, action: headerAction });

  const allFlows = useMemo(() => flows.data?.items ?? [], [flows.data]);

  const rollup7ById = useMemo(
    () => new Map((rollup7.data?.items ?? []).map((entry) => [entry.flow_id, entry])),
    [rollup7.data],
  );
  const rollup30ById = useMemo(
    () => new Map((rollup30.data?.items ?? []).map((entry) => [entry.flow_id, entry])),
    [rollup30.data],
  );

  const matchesTab = useMemo(
    () =>
      (flow: StudioFlow, key: TabKey): boolean => {
        switch (key) {
          case 'all':
            return true;
          case 'recent':
            return rollup7ById.get(flow.id)?.last_run_at != null;
          case 'updated':
            return Date.now() - new Date(flow.updated_at).getTime() <= SEVEN_DAYS_MS;
          case 'stale': {
            const entry = rollup30ById.get(flow.id);
            return entry != null && entry.last_run_at == null;
          }
        }
      },
    [rollup7ById, rollup30ById],
  );

  const tabCounts = useMemo(
    () => ({
      all: allFlows.length,
      recent: allFlows.filter((f) => matchesTab(f, 'recent')).length,
      updated: allFlows.filter((f) => matchesTab(f, 'updated')).length,
      stale: allFlows.filter((f) => matchesTab(f, 'stale')).length,
    }),
    [allFlows, matchesTab],
  );

  function compareFlows(a: StudioFlow, b: StudioFlow): number {
    switch (sort) {
      case 'name':
        return a.name.localeCompare(b.name);
      case 'updated':
        return new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime();
      case 'used':
        return (rollup7ById.get(b.id)?.runs ?? 0) - (rollup7ById.get(a.id)?.runs ?? 0);
      case 'spend':
        return (rollup7ById.get(b.id)?.spend_usd ?? 0) - (rollup7ById.get(a.id)?.spend_usd ?? 0);
    }
  }

  /** The filter-empty state's "Clear filters" action. Leaves `sort` alone —
   *  an ordering choice never causes an empty result, so resetting it would
   *  be a surprising no-op from the user's perspective. */
  function clearFilters() {
    setSearch('');
    setFolderFilter('');
    setTagFilter('');
    setTab('all');
  }

  const needle = search.trim().toLowerCase();
  const visibleFlows = useMemo(() => {
    const filtered = allFlows.filter(
      (flow) =>
        matchesSearch(flow, needle) &&
        (folderFilter === '' || flow.folder_id === folderFilter) &&
        (tagFilter === '' || flow.tags.some((tag) => tag.id === tagFilter)) &&
        matchesTab(flow, tab),
    );
    return [...filtered].sort(compareFlows);
  }, [allFlows, needle, folderFilter, tagFilter, tab, sort, matchesTab, rollup7ById]);

  const totals = rollup7.data?.totals;

  return (
    <div className="p-8">
      <p className="max-w-2xl text-sm text-ink-3">
        Build a pipeline or crew on the canvas, test it, then publish it.
      </p>

      {exportError && <p className="mt-4 text-sm text-critical-ink">{exportError}</p>}

      {flows.isLoading && <FlowsStatStrip totals={undefined} rollupFailed={false} />}
      {flows.isError && (
        <p className="mt-6 text-sm text-critical-ink">
          Couldn’t load your workflows — refresh to try again.
        </p>
      )}
      {/* A bare "Loading…" line for the results themselves: the Results zone
       *  stays the pre-existing table until PR3 introduces CardGrid/EntityCard
       *  skeletons shaped to match it. */}
      {flows.isLoading && <p className="mt-6 text-sm text-ink-3">Loading…</p>}

      {flows.data && allFlows.length === 0 && (
        <EmptyState
          className="mt-6"
          title="No workflows yet."
          detail="A workflow is a pipeline or crew you build on the canvas, test, then publish."
          action={
            <div className="mt-4 flex flex-col items-center gap-2">
              <Button
                variant="soft"
                onClick={openDialog}
                disabled={create.isPending || !manifestsQuery.data}
              >
                Create your first workflow
              </Button>
              <Link to="/templates" className="text-xs text-ink-3 underline hover:text-ink-2">
                Or browse workflow templates
              </Link>
            </div>
          }
        />
      )}

      {flows.data && allFlows.length > 0 && (
        <>
          <FlowsStatStrip totals={totals} rollupFailed={rollup7.isError} />

          <ListToolbar
            className="mt-6"
            search={{
              value: search,
              onChange: setSearch,
              placeholder: 'Search workflows…',
              label: 'Search workflows',
            }}
            trailing={
              <FilterChip
                label={`Sort: ${SORT_OPTIONS.find((o) => o.value === sort)?.label}`}
                options={SORT_OPTIONS}
                selected={sort}
                onSelect={(value) => setSort(value as SortKey)}
              />
            }
          >
            <FilterChip
              label="Folder"
              options={[
                { value: '', label: 'Any folder' },
                ...(folders.data?.items ?? []).map((folder) => ({
                  value: folder.id,
                  label: folder.name,
                })),
              ]}
              selected={folderFilter || undefined}
              onSelect={setFolderFilter}
            />
            <FilterChip
              label="Tag"
              options={[
                { value: '', label: 'Any tag' },
                ...(tags.data?.items ?? []).map((tag) => ({ value: tag.id, label: tag.name })),
              ]}
              selected={tagFilter || undefined}
              onSelect={setTagFilter}
            />
          </ListToolbar>

          <Tabs className="mt-3" value={tab} onValueChange={(value) => setTab(value as TabKey)}>
            <TabsList aria-label="Workflow activity" variant="underline">
              {TABS.map((entry) => (
                <TabsTrigger key={entry.key} value={entry.key}>
                  {entry.label} <TabCount count={tabCounts[entry.key]} active={tab === entry.key} />
                </TabsTrigger>
              ))}
            </TabsList>
          </Tabs>

          {visibleFlows.length === 0 ? (
            <EmptyState
              className="mt-6"
              title="No workflows match these filters."
              detail="Try a different search, tab, or filter."
              action={
                <Button className="mt-4" variant="soft" onClick={clearFilters}>
                  Clear filters
                </Button>
              }
            />
          ) : (
        <div className="mt-4 overflow-hidden rounded border border-hairline bg-surface shadow-card">
          <table className="w-full text-left text-[13.5px]">
            <thead>
              <tr className="border-b border-hairline text-[12px] uppercase tracking-wide text-ink-3">
                <th className="px-4.5 py-2.5 font-semibold">Name</th>
                <th className="px-4.5 py-2.5 font-semibold">Type</th>
                <th className="px-4.5 py-2.5 font-semibold">Status</th>
                <th className="px-4.5 py-2.5 font-semibold">Folder &amp; tags</th>
                <th className="px-4.5 py-2.5 font-semibold">Last change</th>
                <th className="px-4.5 py-2.5" />
              </tr>
            </thead>
            <tbody>
              {visibleFlows.map((flow) => (
                <tr
                  key={flow.id}
                  className="cursor-pointer border-b border-hairline last:border-b-0 hover:bg-surface-2"
                  onClick={() => void navigate(`/flows/${flow.id}/edit`)}
                >
                  <td className="px-4.5 py-3 font-medium text-ink">{flow.name}</td>
                  <td className="px-4.5 py-3">
                    <span
                      className={
                        flow.flow_type === 'crew'
                          ? 'rounded-full bg-brand-soft px-2 py-0.5 text-[12px] font-semibold text-brand-ink'
                          : 'rounded-full bg-running-soft px-2 py-0.5 text-[12px] font-semibold text-running-ink'
                      }
                    >
                      {flow.flow_type === 'crew' ? 'AI crew' : 'Step-by-step'}
                    </span>
                  </td>
                  <td className="px-4.5 py-3">
                    {flow.published_version > 0 ? (
                      <span className="rounded-full bg-good-soft px-2 py-0.5 text-[12px] font-semibold text-good-ink">
                        Published v{flow.published_version}
                      </span>
                    ) : (
                      <span className="rounded-full bg-neutral-soft px-2 py-0.5 text-[12px] font-semibold text-ink-2">
                        Draft
                      </span>
                    )}
                  </td>
                  <td className="px-4.5 py-3">
                    <div className="flex flex-wrap items-center gap-1.5">
                      {folderName(flow.folder_id) && (
                        <span className="text-[12.5px] text-ink-2">
                          {folderName(flow.folder_id)}
                        </span>
                      )}
                      {flow.tags.map((tag) => (
                        <span
                          key={tag.id}
                          className="rounded-full bg-surface-2 px-2 py-0.5 text-[12px] font-medium text-ink-2"
                        >
                          {tag.name}
                        </span>
                      ))}
                      {!flow.folder_id && flow.tags.length === 0 && (
                        <span className="text-[12.5px] text-ink-3">—</span>
                      )}
                    </div>
                  </td>
                  <td className="px-4.5 py-3 text-ink-3">{relativeTime(flow.updated_at)}</td>
                  <td className="px-4.5 py-3 text-right">
                    <Button
                      variant="ghost"
                      size="sm"
                      disabled={exportFlow.isPending && exportFlow.variables?.id === flow.id}
                      onClick={(event) => {
                        event.stopPropagation();
                        exportFlow.mutate(flow);
                      }}
                    >
                      {exportFlow.isPending && exportFlow.variables?.id === flow.id
                        ? 'Exporting…'
                        : 'Export'}
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      disabled={duplicate.isPending && duplicate.variables?.id === flow.id}
                      onClick={(event) => {
                        event.stopPropagation();
                        duplicate.mutate(flow);
                      }}
                    >
                      {duplicate.isPending && duplicate.variables?.id === flow.id
                        ? 'Duplicating…'
                        : 'Duplicate'}
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={(event) => {
                        event.stopPropagation();
                        setOrganizing(flow);
                      }}
                    >
                      Organize
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
          )}
        </>
      )}

      {organizing && (
        <OrganizeDialog
          flow={organizing}
          folders={folders.data?.items ?? []}
          tags={tags.data?.items ?? []}
          onClose={() => setOrganizing(null)}
        />
      )}

      {dialogOpen && (
        <NewWorkflowDialog
          kind={kind}
          onKindChange={setKind}
          onCreate={() => create.mutate(kind)}
          onClose={() => setDialogOpen(false)}
          creating={create.isPending}
        />
      )}
    </div>
  );
}
