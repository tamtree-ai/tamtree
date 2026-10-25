/**
 * VersionHistoryDialog — P9.1 flow version history, diff and rollback, and
 * (draft history, H5) a second tab listing the draft's saved checkpoints with
 * Restore — see `DraftHistory`.
 *
 * Lists every published/gating version newest-first; selecting one shows a
 * plain-language structural diff (via `diffDefinitions`) against the currently
 * active version by default, with a compare-base picker (other versions or the
 * unsaved draft). Two ways to act on a version (version clarity B2):
 *
 * - **Restore to draft** copies it into the draft and publishes nothing. Any
 *   version, gate-failed ones included — restoring a blocked version to fix it
 *   is the point. The page does the write (`onRestoreVersion`), because it owns
 *   the unsaved edits that have to be flushed first and the ⌘Z entry after.
 * - **Run tests on vN** (B7) runs the flow's own test cases on that version
 *   and says how they did, right on the row — before you restore or republish it.
 * - **View** (D2b) opens it on the canvas, read-only, leaving the draft alone.
 * - **Republish vN** (was "Roll back") republishes an older *published* version
 *   through the promotion gate — so on success the caller refetches the flow and
 *   resumes `publish-status` polling exactly as after a Publish click.
 */

import { useInfiniteQuery, useMutation, useQuery } from '@tanstack/react-query';
import { useMemo, useState } from 'react';
import { Link } from 'react-router';

import { Button, Label, Modal, SegmentedTabs, fieldClass } from '../components/ui';
import { ApiError } from '../lib/api';
import { TERMINAL_EVAL_RUN } from '../lib/eval-card';
import { flowSuitesKey, getEvalRun, getFlowSuites, triggerEvalRunOn } from '../lib/evals';
import {
  getFlowVersion,
  listFlowVersionPage,
  rollbackFlowVersion,
  type FlowVersion,
  type VersionFilter,
} from '../lib/flows';
import { formatTimestamp } from '../lib/format';
import { cn } from '../lib/utils';
import { diffDefinitions, isEmptyDiff } from './diff';
import { DiffList } from './DiffList';
import { DraftHistory } from './DraftHistory';
import type { FlowDefinition } from './types';

export interface VersionHistoryDialogProps {
  flowId: string;
  /** The unsaved canvas definition, offered as a compare base. */
  currentDraft: FlowDefinition | null;
  onClose: () => void;
  /** Fired after a successful rollback (a new candidate is now gating). */
  onRolledBack: () => void;
  /** Which tab opens first. The save receipt opens Draft history. */
  initialTab?: HistoryTab;
  /** Restore a draft checkpoint (Draft history). Absent: no Draft history tab. */
  onRestoreDraft?: (revisionId: string) => Promise<void>;
  /** A code-managed flow: the restore confirm says the next push overwrites it. */
  managedByCode?: boolean;
  /** B2: put version N into the draft without publishing. Absent: no Restore. */
  onRestoreVersion?: (version: number) => Promise<void>;
  /** B2: the draft has changes the live version doesn't — the restore confirm
   *  says they are kept in Draft history. */
  draftHasChanges?: boolean;
  /** B2: the flow runs child flows; a restore leaves their drafts alone. */
  hasChildren?: boolean;
  /** D2b: open version N on the canvas, read-only. Absent: no View. */
  onViewVersion?: (version: number) => void;
}

export type HistoryTab = 'published' | 'drafts';

type CompareBase = number | 'draft';

/** D2: the filter's words, and what an empty list says under each. */
const FILTERS: { value: VersionFilter; label: string; none: string }[] = [
  { value: 'published', label: 'Published', none: 'No other published versions.' },
  { value: 'gate_failed', label: 'Gate failed', none: 'No other versions failed their gate.' },
  { value: 'all', label: 'All', none: 'No other versions.' },
];

function statusChip(version: FlowVersion): { text: string; className: string } {
  if (version.status === 'pending_gate')
    return { text: 'Gate running…', className: 'bg-warn-soft text-warn-ink' };
  if (version.status === 'blocked')
    return { text: 'Gate blocked', className: 'bg-danger-soft text-danger-ink' };
  if (version.status === 'archived')
    return { text: 'Archived', className: 'bg-surface-2 text-ink-3' };
  // published
  return version.active
    ? { text: 'Live', className: 'bg-good-soft text-good-ink' }
    : { text: 'Published', className: 'bg-brand-soft text-brand-ink' };
}

/** A version the server will run tests on: one that passed its gate (B6). */
const canTest = (version: FlowVersion) =>
  version.status === 'published' || version.status === 'archived';

/** B7: how the row's test run is going, then how it did — and where the cases
 *  live. The run pins this version for the parent only; children run live. */
function TestRunLine({
  version,
  suiteId,
  detail,
}: {
  version: number;
  suiteId: string;
  detail: { status: string; results: { passed: boolean }[] } | null;
}) {
  if (!detail || !TERMINAL_EVAL_RUN.has(detail.status)) {
    return <p className="px-4 pb-2 text-sm text-ink-3">Running tests on v{version}…</p>;
  }
  const passed = detail.results.filter((outcome) => outcome.passed).length;
  return (
    <p className="px-4 pb-2 text-sm text-ink-2" data-testid="version-test-result">
      {detail.status === 'failed'
        ? `The test run on v${version} failed. `
        : `${passed} of ${detail.results.length} passed on v${version}. `}
      <Link to={`/evals/${suiteId}`} className="font-medium text-brand-ink hover:underline">
        View results
      </Link>
    </p>
  );
}

function DiffView({
  flowId,
  targetVersion,
  base,
  currentDraft,
}: {
  flowId: string;
  targetVersion: number;
  base: CompareBase;
  currentDraft: FlowDefinition | null;
}) {
  const target = useQuery({
    queryKey: ['flow-version', flowId, targetVersion],
    queryFn: () => getFlowVersion(flowId, targetVersion),
  });
  const baseVersion = useQuery({
    queryKey: ['flow-version', flowId, base],
    queryFn: () => getFlowVersion(flowId, base as number),
    enabled: base !== 'draft',
  });

  const baseDefinition: FlowDefinition | null =
    base === 'draft' ? currentDraft : (baseVersion.data?.definition ?? null);

  const diff = useMemo(() => {
    if (!target.data || !baseDefinition) return null;
    return diffDefinitions(baseDefinition, target.data.definition);
  }, [target.data, baseDefinition]);

  if (target.isLoading || (base !== 'draft' && baseVersion.isLoading)) {
    return <p className="text-sm text-ink-3">Loading…</p>;
  }
  if (base === 'draft' && !currentDraft) {
    return <p className="text-sm text-ink-3">This workflow has no draft to compare against.</p>;
  }
  if (!diff) {
    return <p className="text-sm text-danger-ink">Couldn’t load this version.</p>;
  }
  if (isEmptyDiff(diff)) {
    return <p className="text-sm text-ink-3">No changes — these versions are identical.</p>;
  }

  return <DiffList diff={diff} />;
}

export function VersionHistoryDialog({
  flowId,
  currentDraft,
  onClose,
  onRolledBack,
  initialTab = 'published',
  onRestoreDraft,
  managedByCode,
  onRestoreVersion,
  draftHasChanges = false,
  hasChildren = false,
  onViewVersion,
}: VersionHistoryDialogProps) {
  const [tab, setTab] = useState<HistoryTab>(onRestoreDraft ? initialTab : 'published');
  /* D2: paged and filtered, with the live and the newest version pinned on
     top by the server whatever the filter. The key extends `['flow-versions',
     flowId]`, so a publish's invalidation refreshes this list too. */
  const [filter, setFilter] = useState<VersionFilter>('published');
  const versionsQuery = useInfiniteQuery({
    queryKey: ['flow-versions', flowId, 'page', filter],
    queryFn: ({ pageParam }) => listFlowVersionPage(flowId, { status: filter, before: pageParam }),
    initialPageParam: null as number | null,
    getNextPageParam: (last) => last.next_before ?? undefined,
  });
  const pinned = versionsQuery.data?.pages[0]?.pinned ?? [];
  const listed = versionsQuery.data?.pages.flatMap((page) => page.items) ?? [];
  const versions = [...pinned, ...listed];
  const newest = pinned.reduce((max, v) => Math.max(max, v.version), 0);
  const active = versions.find((v) => v.active) ?? null;

  const [selected, setSelected] = useState<number | null>(null);
  const [base, setBase] = useState<CompareBase | null>(null);
  /* Which row is asking for a confirm, and for which of its two actions. */
  const [confirming, setConfirming] = useState<{
    version: number;
    action: 'restore' | 'republish';
  } | null>(null);

  // Default: newest version selected, diffed against the live version.
  const selectedVersion = selected ?? versions[0]?.version ?? null;
  const compareBase: CompareBase = base ?? active?.version ?? 'draft';

  const rollback = useMutation({
    mutationFn: (version: number) => rollbackFlowVersion(flowId, version),
    onSuccess: () => {
      onRolledBack();
      onClose();
    },
  });

  /* B7: the flow's own test cases, run on one version from its row. */
  const suites = useQuery({ queryKey: flowSuitesKey(flowId), queryFn: () => getFlowSuites(flowId) });
  const ownSuite = suites.data?.own && suites.data.own.cases.length > 0 ? suites.data.own.suite : null;
  const [testing, setTesting] = useState<{ version: number; evalRunId: string } | null>(null);
  const runTests = useMutation({
    mutationFn: (version: number) => triggerEvalRunOn(ownSuite!.id, flowId, version),
    onSuccess: (run, version) => setTesting({ version, evalRunId: run.id }),
  });
  const testRun = useQuery({
    queryKey: ['eval-run', ownSuite?.id, testing?.evalRunId],
    queryFn: () => getEvalRun(ownSuite!.id, testing!.evalRunId),
    enabled: Boolean(ownSuite && testing),
    refetchInterval: (query) =>
      query.state.data && TERMINAL_EVAL_RUN.has(query.state.data.status) ? false : 1500,
  });
  const testsRunning =
    runTests.isPending ||
    (testing !== null && !(testRun.data && TERMINAL_EVAL_RUN.has(testRun.data.status)));

  const restore = useMutation({
    mutationFn: (version: number) => (onRestoreVersion as (v: number) => Promise<void>)(version),
    onSuccess: () => onClose(),
  });

  const rollbackError = rollback.error;
  const friendlyRollbackError =
    rollbackError instanceof ApiError && rollbackError.status === 409
      ? 'That version can’t be republished — it is already live, or it never passed its gate. Pick another published version, or restore it to the draft instead.'
      : rollbackError
        ? 'Couldn’t republish — try again.'
        : restore.error
          ? 'Couldn’t restore that version into the draft — try again.'
          : null;
  const busy = rollback.isPending || restore.isPending;

  const renderRow = (version: FlowVersion) => {
    const chip = statusChip(version);
    const isSelected = version.version === selectedVersion;
    const canRollBack = version.status === 'published' && !version.active;
    const canRestore = Boolean(onRestoreVersion);
    const asking = confirming?.version === version.version ? confirming.action : null;
    return (
      <div
        key={version.version}
        className={cn(
          'border-b border-line last:border-b-0',
          isSelected && 'bg-surface-2',
        )}
      >
        <button
          type="button"
          className="flex w-full items-center gap-2 px-4 py-3 text-left hover:bg-surface-2"
          onClick={() => {
            setSelected(version.version);
            setConfirming(null);
          }}
        >
          <span className="min-w-0 grow">
            <span className="flex items-center gap-2">
              <span className="text-sm font-semibold text-ink">
                v{version.version}
              </span>
              <span
                className={cn(
                  'rounded-full px-2 py-0.5 text-xs font-semibold',
                  chip.className,
                )}
              >
                {chip.text}
              </span>
              {version.version === newest && !version.active && (
                <span className="text-xs font-semibold text-ink-3">Latest</span>
              )}
            </span>
            <span className="mt-0.5 block text-sm text-ink-3">
              {formatTimestamp(version.published_at)}
              {version.published_by_name && <> · by {version.published_by_name}</>}
            </span>
            {/* C1: why this version exists, in the publisher's words. */}
            {version.note && (
              <span className="mt-0.5 block text-sm text-ink-2" data-testid="version-note">
                {version.note}
              </span>
            )}
          </span>
          {version.eval_score != null && (
            <span className="shrink-0 tabular-nums text-sm font-semibold text-ink-2">
              {Math.round(version.eval_score * 100)}%
            </span>
          )}
        </button>
        {testing?.version === version.version && ownSuite && (
          <TestRunLine
            version={version.version}
            suiteId={ownSuite.id}
            detail={testRun.data ?? null}
          />
        )}
        {(onViewVersion || canRestore || canRollBack || (ownSuite && canTest(version))) && (
          <div className="px-4 pb-3">
            {asking ? (
              <div className="flex flex-col gap-2">
                <p className="text-sm text-ink-2">
                  {asking === 'restore' ? (
                    <>
                      Replace the draft with v{version.version}? Nothing is published.
                      {draftHasChanges && ' Your current draft is kept in Draft history.'}
                      {hasChildren && ' Child workflows keep their own drafts.'}
                    </>
                  ) : (
                    <>Republish v{version.version} through its gate?</>
                  )}
                </p>
                <div className="flex items-center justify-end gap-2">
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => setConfirming(null)}
                    disabled={busy}
                  >
                    Cancel
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() =>
                      asking === 'restore'
                        ? restore.mutate(version.version)
                        : rollback.mutate(version.version)
                    }
                    disabled={busy}
                  >
                    {asking === 'restore'
                      ? restore.isPending
                        ? 'Restoring…'
                        : 'Restore to draft'
                      : rollback.isPending
                        ? 'Republishing…'
                        : `Republish v${version.version}`}
                  </Button>
                </div>
              </div>
            ) : (
              <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
                {onViewVersion && (
                  <button
                    type="button"
                    className="text-sm font-medium text-brand-ink hover:underline"
                    onClick={() => onViewVersion(version.version)}
                  >
                    View
                  </button>
                )}
                {ownSuite && canTest(version) && (
                  <button
                    type="button"
                    className="text-sm font-medium text-brand-ink hover:underline disabled:opacity-50"
                    disabled={testsRunning}
                    onClick={() => runTests.mutate(version.version)}
                  >
                    Run tests on v{version.version}
                  </button>
                )}
                {canRestore && (
                  <button
                    type="button"
                    className="text-sm font-medium text-brand-ink hover:underline"
                    onClick={() => setConfirming({ version: version.version, action: 'restore' })}
                  >
                    Restore to draft
                  </button>
                )}
                {canRollBack && (
                  <button
                    type="button"
                    className="text-sm font-medium text-brand-ink hover:underline"
                    onClick={() =>
                      setConfirming({ version: version.version, action: 'republish' })
                    }
                  >
                    Republish v{version.version}
                  </button>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    );
  };

  return (
    <Modal
      isOpen
      onClose={onClose}
      title="Version history"
      description={
        tab === 'drafts'
          ? 'Every saved draft from the last 90 days. Restore one to take a change back — your current draft stays in history.'
          : 'Every published version, and what changed between them. Restore one into the draft to work from it, or republish an older one through its gate.'
      }
      maxWidth={640}
      bodyClassName="p-0"
    >
      {onRestoreDraft && (
        <div className="px-5 pb-3">
          <SegmentedTabs
            aria-label="History"
            value={tab}
            onChange={setTab}
            options={[
              { value: 'published', label: 'Published' },
              { value: 'drafts', label: 'Draft history' },
            ]}
          />
        </div>
      )}
      {tab === 'drafts' && onRestoreDraft ? (
        <DraftHistory
          flowId={flowId}
          currentDraft={currentDraft}
          managedByCode={managedByCode}
          onRestore={onRestoreDraft}
        />
      ) : (
        <div className="grid max-h-[70vh] grid-cols-[0.42fr_0.58fr] border-t border-line">
          {/* Version list */}
          <div className="max-h-[70vh] overflow-y-auto border-r border-line">
            {versionsQuery.isLoading && (
              <p className="px-4 py-6 text-sm text-ink-3">Loading…</p>
            )}
            {!versionsQuery.isLoading && versions.length === 0 && filter === 'published' && (
              <p className="px-4 py-6 text-sm text-ink-3">
                No published versions yet. Publish this workflow to start its history.
              </p>
            )}
            {pinned.map(renderRow)}
            {!versionsQuery.isLoading && versions.length > 0 && (
              <div className="border-b border-line px-4 py-2">
                <SegmentedTabs
                  aria-label="Show versions"
                  value={filter}
                  onChange={setFilter}
                  options={FILTERS.map(({ value, label }) => ({ value, label }))}
                />
              </div>
            )}
            {listed.map(renderRow)}
            {!versionsQuery.isLoading && versions.length > 0 && listed.length === 0 && (
              <p className="px-4 py-4 text-sm text-ink-3">
                {FILTERS.find((option) => option.value === filter)?.none}
              </p>
            )}
            {versionsQuery.hasNextPage && (
              <div className="px-4 py-3">
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => void versionsQuery.fetchNextPage()}
                  disabled={versionsQuery.isFetchingNextPage}
                >
                  {versionsQuery.isFetchingNextPage ? 'Loading…' : 'Load older'}
                </Button>
              </div>
            )}
          </div>

          {/* Diff panel */}
          <div className="max-h-[70vh] overflow-y-auto px-5 py-4">
            {friendlyRollbackError && (
              <p className="mb-3 rounded border border-danger-soft bg-danger-soft px-3 py-2 text-sm text-danger-ink">
                {friendlyRollbackError}
              </p>
            )}
            {selectedVersion == null ? (
              <p className="text-sm text-ink-3">
                Select a version to see what changed.
              </p>
            ) : (
              <>
                <div className="mb-3 flex items-center gap-2">
                  <Label htmlFor="compare-base">Compare v{selectedVersion} with</Label>
                  <select
                    id="compare-base"
                    className={cn(fieldClass, 'w-40')}
                    value={String(compareBase)}
                    onChange={(event) => {
                      const value = event.target.value;
                      setBase(value === 'draft' ? 'draft' : Number(value));
                    }}
                  >
                    <option value="draft">Current draft</option>
                    {versions
                      .filter((v) => v.version !== selectedVersion)
                      .map((v) => (
                        <option key={v.version} value={v.version}>
                          v{v.version}
                          {v.active ? ' (Live)' : ''}
                        </option>
                      ))}
                  </select>
                </div>
                <DiffView
                  flowId={flowId}
                  targetVersion={selectedVersion}
                  base={compareBase}
                  currentDraft={currentDraft}
                />
              </>
            )}
          </div>
        </div>
      )}
    </Modal>
  );
}
