/**
 * /flows — the workflows list (P2.6): every draft in the workspace, newest
 * change first, plus the WS9 entry point ("New workflow" → choose pipeline
 * or crew → starter draft → straight into the canvas). P9.3 adds organization:
 * a folder/tag filter bar, folder + tag chips per row, and an Organize dialog
 * that files a flow and edits its tags (with inline tag/folder create).
 *
 * Listing conformance: the whole page converges onto the shared listing-page
 * shape (`AgentsPage.tsx` is the benchmark) — shell header, lede, stat strip,
 * toolbar, tabs, and now the Results zone: one `visibleFlows` array feeding
 * both `CardGrid`/`EntityCard` and the table, `FlowActionsMenu` shared by
 * both views, and client-side pinning via `usePinned('flows')`.
 *
 * D1: create stays the `NewWorkflowDialog` modal (the pipeline/crew fork
 * needs explanatory copy no inline field captures, and ~20 e2e specs depend
 * on it) — the header action always reads "New workflow" with a permanent
 * `Plus` icon, no `Plus`/`X` toggle, since nothing inline opens.
 *
 * D3: `FlowActionsMenu`'s `Remove` is new destructive surface — the listing
 * previously exposed no delete. Confirm-gated and menu-last, same shape as
 * `AgentActionsMenu`'s.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { GitBranch, LayoutGrid, MoreVertical, Pin, Plus, Table2 } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router';

import { FlowInitialTile } from '../components/flows/FlowInitialTile';
import { Badge } from '../components/ui/badge';
import { Button } from '../components/ui/button';
import { CardGrid } from '../components/ui/card-grid';
import { CountChip } from '../components/ui/count-chip';
import { EmptyState } from '../components/ui/empty-state';
import { EntityCard } from '../components/ui/entity-card';
import { FilterChip } from '../components/ui/filter-chip';
import { Identifier } from '../components/ui/identifier';
import { fieldClass, Input } from '../components/ui/input';
import { ListToolbar } from '../components/ui/list-toolbar';
import { Menu, MenuContent, MenuItem, MenuSeparator, MenuTrigger } from '../components/ui/menu';
import { Modal } from '../components/ui/modal';
import { Skeleton } from '../components/ui/skeleton';
import { Sparkline } from '../components/ui/sparkline';
import { StatStrip } from '../components/ui/stat-strip';
import { StatTile } from '../components/ui/stat-tile';
import { TabCount, Tabs, TabsList, TabsTrigger } from '../components/ui/tabs';
import { ViewToggle } from '../components/ui/view-toggle';
import { newNodeInstance } from '../editor/convert';
import type { FlowDefinition, NodeManifest } from '../editor/types';
import { useNow } from '../hooks/useNow';
import { usePageHeader } from '../layouts/AppShell';
import { api, ApiError } from '../lib/api';
import { flowChips, flowStatus, flowTypeLabel } from '../lib/flow-card';
import {
  createFlow,
  deleteFlow,
  duplicateFlow,
  getFlowsRollup,
  listFlows,
  updateFlow,
  type FlowRollupEntry,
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
import { usePinned } from '../lib/pinned';
import { downloadFlowExport } from '../lib/templates';
import { cn } from '../lib/utils';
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
        // R2-F-009/R3-F-006: this used to be a mean over every terminal run —
        // a failure or a run left parked on approval could swing it wildly.
        // It's the median of succeeded runs now; label the number itself so
        // the honesty travels with it, not just the fine print underneath.
        label={
          <span title="Median duration of succeeded runs in the window. Failed, cancelled, and still-running runs are excluded.">
            Avg run time
          </span>
        }
        value={totals ? formatRunTime(totals.avg_run_ms) : fallback}
        detail={
          !totals
            ? fallbackDetail
            : totals.avg_run_ms == null
              ? 'No succeeded runs in the last 7 days'
              : 'Median, succeeded runs only'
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

/** One placeholder card, shape-matched to `EntityCard` so the loading→loaded
 *  swap doesn't jump the layout. Mirrors `AgentCardSkeleton`. */
function FlowCardSkeleton() {
  return (
    <div
      aria-hidden
      className="flex min-h-[128px] flex-col gap-3 rounded border border-hairline bg-surface p-4 shadow-card"
    >
      <div className="flex items-start gap-3">
        <Skeleton className="h-10 w-10 shrink-0 rounded-[10px]" />
        <div className="min-w-0 flex-1 space-y-1.5 pt-0.5">
          <Skeleton className="h-3.5 w-2/3" />
          <Skeleton className="h-3 w-full" />
        </div>
      </div>
      <div className="flex gap-1.5">
        <Skeleton className="h-5 w-16 rounded-full" />
        <Skeleton className="h-5 w-14 rounded-full" />
      </div>
      <div className="mt-auto flex items-center justify-between gap-2">
        <Skeleton className="h-3 w-20" />
        <Skeleton className="h-3 w-10" />
      </div>
    </div>
  );
}

const LOADING_CARD_COUNT = 6;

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

type ViewMode = 'cards' | 'table';

const VIEW_KEY = 'tamtree.flows.view';

function storedView(): ViewMode {
  try {
    const value = localStorage.getItem(VIEW_KEY);
    return value === 'cards' || value === 'table' ? value : 'cards';
  } catch {
    return 'cards';
  }
}

function persistView(view: ViewMode) {
  try {
    localStorage.setItem(VIEW_KEY, view);
  } catch {
    // storage unavailable: the choice still applies for this page view
  }
}

const VIEW_OPTIONS: { value: ViewMode; label: string; icon: typeof LayoutGrid }[] = [
  { value: 'cards', label: 'Cards', icon: LayoutGrid },
  { value: 'table', label: 'Table', icon: Table2 },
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

/** R2-F-007/R3-F-004: renaming used to require opening the editor. Mirrors
 *  `OrganizeDialog`'s shape so the listing has one dialog vocabulary. */
function RenameFlowDialog({ flow, onClose }: { flow: StudioFlow; onClose: () => void }) {
  const queryClient = useQueryClient();
  const [name, setName] = useState(flow.name);
  const trimmedName = name.trim();

  const save = useMutation({
    mutationFn: () => updateFlow(flow.id, { name: trimmedName }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['flows'] });
      onClose();
    },
  });

  return (
    <Modal
      isOpen
      onClose={onClose}
      title="Rename workflow"
      footer={
        <>
          {save.isError && (
            <p className="mr-auto self-center text-[12.5px] text-critical-ink">
              {save.error instanceof Error ? save.error.message : 'Could not rename.'}
            </p>
          )}
          <Button variant="ghost" size="sm" onClick={onClose}>
            Cancel
          </Button>
          <Button
            size="sm"
            disabled={save.isPending || !trimmedName}
            onClick={() => save.mutate()}
          >
            {save.isPending ? 'Saving…' : 'Save'}
          </Button>
        </>
      }
    >
      <form
        onSubmit={(event) => {
          event.preventDefault();
          if (trimmedName) save.mutate();
        }}
      >
        <label htmlFor="rename-flow-name" className="text-[13px] font-semibold text-ink">
          Name
        </label>
        <Input
          id="rename-flow-name"
          className="mt-1.5"
          autoFocus
          value={name}
          onFocus={(event) => event.target.select()}
          onChange={(event) => setName(event.target.value)}
        />
      </form>
    </Modal>
  );
}

/** The one action-menu surface for both the card and table views (D3): Open,
 *  Pin/Unpin, Duplicate, Export, Organize, then a confirm-gated destructive
 *  Remove — new surface, since the listing exposed no delete before this.
 *  `triggerClassName` differs by context, same as `AgentActionsMenu`. */
function FlowActionsMenu({
  flow,
  pinned,
  onOpen,
  onTogglePin,
  onDuplicate,
  duplicating,
  onExport,
  exporting,
  onOrganize,
  onRename,
  onRemove,
  removing,
  triggerClassName,
}: {
  flow: StudioFlow;
  pinned: boolean;
  onOpen: () => void;
  onTogglePin: () => void;
  onDuplicate: () => void;
  duplicating: boolean;
  onExport: () => void;
  exporting: boolean;
  onOrganize: () => void;
  onRename: () => void;
  onRemove: () => void;
  removing: boolean;
  triggerClassName?: string;
}) {
  return (
    <Menu>
      <MenuTrigger asChild>
        <button
          type="button"
          aria-label={`Actions for ${flow.name}`}
          className={
            triggerClassName ??
            'rounded-[8px] bg-surface p-1.5 text-ink-3 shadow-card hover:bg-hover hover:text-ink'
          }
        >
          <MoreVertical size={15} aria-hidden />
        </button>
      </MenuTrigger>
      <MenuContent align="end">
        <MenuItem onSelect={onOpen}>Open</MenuItem>
        <MenuItem onSelect={onTogglePin}>{pinned ? 'Unpin' : 'Pin'}</MenuItem>
        <MenuItem onSelect={onRename}>Rename</MenuItem>
        <MenuItem disabled={duplicating} onSelect={onDuplicate}>
          {duplicating ? 'Duplicating…' : 'Duplicate'}
        </MenuItem>
        <MenuItem disabled={exporting} onSelect={onExport}>
          {exporting ? 'Exporting…' : 'Export'}
        </MenuItem>
        <MenuItem onSelect={onOrganize}>Organize</MenuItem>
        <MenuSeparator />
        <MenuItem
          danger
          disabled={removing}
          onSelect={() => {
            if (window.confirm(`Delete “${flow.name}”? This can’t be undone.`)) onRemove();
          }}
        >
          Remove
        </MenuItem>
      </MenuContent>
    </Menu>
  );
}

/** The card-only pin affordance — visible on hover/focus like
 *  `FlowActionsMenu`, but stays visible once pinned. Mirrors `PinToggle` on
 *  `AgentsPage`. */
function FlowPinToggle({
  flow,
  pinned,
  onToggle,
}: {
  flow: StudioFlow;
  pinned: boolean;
  onToggle: () => void;
}) {
  return (
    <button
      type="button"
      aria-pressed={pinned}
      aria-label={pinned ? `Unpin ${flow.name}` : `Pin ${flow.name}`}
      onClick={(event) => {
        event.preventDefault();
        event.stopPropagation();
        onToggle();
      }}
      className={cn(
        'rounded-[8px] bg-surface p-1.5 shadow-card transition-opacity hover:bg-hover',
        pinned
          ? 'text-brand opacity-100'
          : 'text-ink-3 opacity-0 hover:text-ink group-hover:opacity-100 group-focus-within:opacity-100',
      )}
    >
      <Pin size={15} aria-hidden fill={pinned ? 'currentColor' : 'none'} />
    </button>
  );
}

function FlowCard({
  flow,
  entry,
  pinned,
  onTogglePin,
  onDuplicate,
  duplicating,
  onExport,
  exporting,
  onOrganize,
  onRename,
  onRemove,
  removing,
}: {
  flow: StudioFlow;
  entry: FlowRollupEntry | undefined;
  pinned: boolean;
  onTogglePin: () => void;
  onDuplicate: () => void;
  duplicating: boolean;
  onExport: () => void;
  exporting: boolean;
  onOrganize: () => void;
  onRename: () => void;
  onRemove: () => void;
  removing: boolean;
}) {
  const navigate = useNavigate();
  const status = flowStatus(flow);
  const runs = entry?.runs ?? 0;
  const hasRuns = (entry?.runs_by_day ?? []).some((v) => v > 0);

  return (
    <EntityCard
      to={`/flows/${flow.id}/edit`}
      tone={status.tone === 'critical' ? 'critical' : 'neutral'}
      leading={<FlowInitialTile flow={flow} />}
      title={flow.name}
      badge={<Identifier>v{flow.published_version}</Identifier>}
      // R2-F-012/R3-F-008: omit the slot rather than fill it with "No
      // description yet" — `EntityCard` already renders nothing when
      // `description` is falsy.
      description={flow.description}
      chips={
        <>
          <Badge tone={status.tone}>{status.label}</Badge>
          {flow.managed_by === 'code' && <Badge tone="neutral">Code-managed</Badge>}
          {flowChips(flow, entry).map((chip) => (
            <CountChip key={chip.label} count={chip.count} label={chip.label} tone={chip.tone} />
          ))}
        </>
      }
      footer={
        <>
          <span className="truncate">{flowTypeLabel(flow)}</span>
          {hasRuns && (
            <div className="mx-2 w-14 shrink-0">
              <Sparkline
                values={entry?.runs_by_day ?? []}
                ariaLabel={`${runs} run${runs === 1 ? '' : 's'} over the last 7 days`}
                formatValue={(v) => `${v} run${v === 1 ? '' : 's'}`}
              />
            </div>
          )}
          <span className="shrink-0 tabular-nums">
            {runs} run{runs === 1 ? '' : 's'}
          </span>
        </>
      }
      pin={<FlowPinToggle flow={flow} pinned={pinned} onToggle={onTogglePin} />}
      actions={
        <FlowActionsMenu
          flow={flow}
          pinned={pinned}
          onOpen={() => navigate(`/flows/${flow.id}/edit`)}
          onTogglePin={onTogglePin}
          onDuplicate={onDuplicate}
          duplicating={duplicating}
          onExport={onExport}
          exporting={exporting}
          onOrganize={onOrganize}
          onRename={onRename}
          onRemove={onRemove}
          removing={removing}
        />
      }
    />
  );
}

function FlowsTable({
  flows,
  pinned,
  onTogglePin,
  onDuplicate,
  duplicatingId,
  onExport,
  exportingId,
  onOrganize,
  onRename,
  onRemove,
  removingId,
}: {
  flows: StudioFlow[];
  pinned: Set<string>;
  onTogglePin: (id: string) => void;
  onDuplicate: (flow: StudioFlow) => void;
  duplicatingId: string | undefined;
  onExport: (flow: StudioFlow) => void;
  exportingId: string | undefined;
  onOrganize: (flow: StudioFlow) => void;
  onRename: (flow: StudioFlow) => void;
  onRemove: (id: string) => void;
  removingId: string | undefined;
}) {
  const navigate = useNavigate();
  const now = useNow();
  return (
    <div className="mt-4 overflow-hidden rounded border border-hairline bg-surface shadow-card">
      <table className="w-full text-left text-[13.5px]">
        <thead>
          <tr className="border-b border-hairline text-[12px] uppercase tracking-wide text-ink-3">
            <th className="px-4.5 py-2.5 font-semibold">Name</th>
            <th className="px-4.5 py-2.5 font-semibold">Description</th>
            <th className="px-4.5 py-2.5 font-semibold">Type</th>
            <th className="px-4.5 py-2.5 font-semibold">Status</th>
            <th className="px-4.5 py-2.5 font-semibold">Updated</th>
            <th className="px-4.5 py-2.5" />
          </tr>
        </thead>
        <tbody>
          {flows.map((flow) => {
            const status = flowStatus(flow);
            return (
              <tr
                key={flow.id}
                className="cursor-pointer border-b border-hairline last:border-b-0 hover:bg-surface-2"
                onClick={() => navigate(`/flows/${flow.id}/edit`)}
              >
                <td className="px-4.5 py-3 font-medium text-ink">
                  <div className="flex items-center gap-2.5">
                    <FlowInitialTile flow={flow} size="sm" />
                    <span className="truncate">{flow.name}</span>
                    {pinned.has(flow.id) && (
                      <>
                        <Pin size={13} aria-hidden fill="currentColor" className="shrink-0 text-brand" />
                        <span className="sr-only">Pinned</span>
                      </>
                    )}
                  </div>
                </td>
                <td className="max-w-xs truncate px-4.5 py-3 text-ink-3">{flow.description}</td>
                <td className="px-4.5 py-3 text-ink-2">{flowTypeLabel(flow)}</td>
                <td className="px-4.5 py-3">
                  <Badge tone={status.tone}>{status.label}</Badge>
                </td>
                <td className="px-4.5 py-3 text-ink-2">{relativeTime(flow.updated_at, now)}</td>
                <td className="px-4.5 py-3 text-right" onClick={(event) => event.stopPropagation()}>
                  <FlowActionsMenu
                    flow={flow}
                    pinned={pinned.has(flow.id)}
                    onOpen={() => navigate(`/flows/${flow.id}/edit`)}
                    onTogglePin={() => onTogglePin(flow.id)}
                    onDuplicate={() => onDuplicate(flow)}
                    duplicating={duplicatingId === flow.id}
                    onExport={() => onExport(flow)}
                    exporting={exportingId === flow.id}
                    onOrganize={() => onOrganize(flow)}
                    onRename={() => onRename(flow)}
                    onRemove={() => onRemove(flow.id)}
                    removing={removingId === flow.id}
                    triggerClassName="rounded-[8px] p-1.5 text-ink-3 hover:bg-hover hover:text-ink"
                  />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function FlowsPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [dialogOpen, setDialogOpen] = useState(false);
  const [kind, setKind] = useState<WorkflowKind>('pipeline');
  const [organizing, setOrganizing] = useState<StudioFlow | null>(null);
  const [renaming, setRenaming] = useState<StudioFlow | null>(null);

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
  const [view, setView] = useState<ViewMode>(storedView);
  const { pinned, toggle: togglePin, prune: prunePinned } = usePinned('flows');

  const invalidate = () => void queryClient.invalidateQueries({ queryKey: ['flows'] });

  const create = useMutation({
    mutationFn: ({ kind: workflowKind, name }: { kind: WorkflowKind; name: string }) => {
      const manifests = new Map(
        (manifestsQuery.data?.items ?? []).map((manifest) => [manifest.name, manifest]),
      );
      const definition = starterDefinitionFor(workflowKind, manifests);
      return createFlow(name, definition, workflowKind);
    },
    onSuccess: (flow) => {
      setDialogOpen(false);
      invalidate();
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
      invalidate();
      void navigate(`/flows/${copy.id}/edit`);
    },
  });

  const remove = useMutation({
    mutationFn: (id: string) => deleteFlow(id),
    onSuccess: invalidate,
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

  // A pin surviving the flow it points to is harmless (it just never
  // matches), but worth sweeping once the real roster is known.
  useEffect(() => {
    if (flows.data) prunePinned(allFlows.map((flow) => flow.id));
  }, [flows.data, allFlows, prunePinned]);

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
    // Pinned flows sort above everything else within the current sort, never
    // instead of it — partition, sort each half, concatenate. Filters still
    // apply first, so a filtered-out pinned flow stays hidden.
    const pinnedFlows = filtered.filter((flow) => pinned.has(flow.id)).sort(compareFlows);
    const unpinnedFlows = filtered.filter((flow) => !pinned.has(flow.id)).sort(compareFlows);
    return [...pinnedFlows, ...unpinnedFlows];
  }, [allFlows, needle, folderFilter, tagFilter, tab, sort, matchesTab, rollup7ById, pinned]);

  const totals = rollup7.data?.totals;

  return (
    <div className="p-8">
      <p className="max-w-2xl text-sm text-ink-3">
        Build a pipeline or crew on the canvas, test it, then publish it.
      </p>

      {exportError && <p className="mt-4 text-sm text-critical-ink">{exportError}</p>}

      {flows.isLoading && (
        <>
          <FlowsStatStrip totals={undefined} rollupFailed={false} />
          <CardGrid className="mt-6">
            {Array.from({ length: LOADING_CARD_COUNT }).map((_, index) => (
              <FlowCardSkeleton key={index} />
            ))}
          </CardGrid>
        </>
      )}
      {flows.isError && (
        <p className="mt-6 text-sm text-critical-ink">
          Couldn’t load your workflows — refresh to try again.
        </p>
      )}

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
              <>
                <ViewToggle
                  value={view}
                  onChange={(value) => {
                    setView(value);
                    persistView(value);
                  }}
                  options={VIEW_OPTIONS}
                  aria-label="Workflows view"
                />
                <FilterChip
                  label={`Sort: ${SORT_OPTIONS.find((o) => o.value === sort)?.label}`}
                  options={SORT_OPTIONS}
                  selected={sort}
                  onSelect={(value) => setSort(value as SortKey)}
                />
              </>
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
          ) : view === 'cards' ? (
            <CardGrid className="mt-4">
              {visibleFlows.map((flow) => (
                <FlowCard
                  key={flow.id}
                  flow={flow}
                  entry={rollup7ById.get(flow.id)}
                  pinned={pinned.has(flow.id)}
                  onTogglePin={() => togglePin(flow.id)}
                  onDuplicate={() => duplicate.mutate(flow)}
                  duplicating={duplicate.isPending && duplicate.variables?.id === flow.id}
                  onExport={() => exportFlow.mutate(flow)}
                  exporting={exportFlow.isPending && exportFlow.variables?.id === flow.id}
                  onOrganize={() => setOrganizing(flow)}
                  onRename={() => setRenaming(flow)}
                  onRemove={() => remove.mutate(flow.id)}
                  removing={remove.isPending && remove.variables === flow.id}
                />
              ))}
            </CardGrid>
          ) : (
            <FlowsTable
              flows={visibleFlows}
              pinned={pinned}
              onTogglePin={togglePin}
              onDuplicate={(flow) => duplicate.mutate(flow)}
              duplicatingId={duplicate.isPending ? duplicate.variables?.id : undefined}
              onExport={(flow) => exportFlow.mutate(flow)}
              exportingId={exportFlow.isPending ? exportFlow.variables?.id : undefined}
              onOrganize={setOrganizing}
              onRename={setRenaming}
              onRemove={(id) => remove.mutate(id)}
              removingId={remove.isPending ? remove.variables : undefined}
            />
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

      {renaming && <RenameFlowDialog flow={renaming} onClose={() => setRenaming(null)} />}

      {dialogOpen && (
        <NewWorkflowDialog
          kind={kind}
          onKindChange={setKind}
          onCreate={(name) => create.mutate({ kind, name })}
          onClose={() => setDialogOpen(false)}
          creating={create.isPending}
        />
      )}
    </div>
  );
}
