/**
 * VersionHistoryDialog — P9.1 flow version history, diff and rollback, and
 * (draft history, H5) a second tab listing the draft's saved checkpoints with
 * Restore — see `DraftHistory`.
 *
 * Lists every published/gating version newest-first; selecting one shows a
 * plain-language structural diff (via `diffDefinitions`) against the currently
 * active version by default, with a compare-base picker (other versions or the
 * unsaved draft). Rolling back to an older *published* version republishes it
 * through the promotion gate — so on success the caller refetches the flow and
 * resumes `publish-status` polling exactly as after a Publish click.
 */

import { useMutation, useQuery } from '@tanstack/react-query';
import { useMemo, useState } from 'react';

import { Button, Label, Modal, SegmentedTabs, fieldClass } from '../components/ui';
import { ApiError } from '../lib/api';
import {
  getFlowVersion,
  listFlowVersions,
  rollbackFlowVersion,
  type FlowVersion,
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
}

export type HistoryTab = 'published' | 'drafts';

type CompareBase = number | 'draft';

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
}: VersionHistoryDialogProps) {
  const [tab, setTab] = useState<HistoryTab>(onRestoreDraft ? initialTab : 'published');
  const versionsQuery = useQuery({
    queryKey: ['flow-versions', flowId],
    queryFn: () => listFlowVersions(flowId),
  });
  const versions = versionsQuery.data?.items ?? [];
  const active = versions.find((v) => v.active) ?? null;

  const [selected, setSelected] = useState<number | null>(null);
  const [base, setBase] = useState<CompareBase | null>(null);
  const [confirming, setConfirming] = useState<number | null>(null);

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

  const rollbackError = rollback.error;
  const friendlyRollbackError =
    rollbackError instanceof ApiError && rollbackError.status === 409
      ? 'That version can’t be rolled back to — it isn’t the last one that passed its gate. Pick another published version.'
      : rollbackError
        ? 'Couldn’t roll back — try again.'
        : null;

  return (
    <Modal
      isOpen
      onClose={onClose}
      title="Version history"
      description={
        tab === 'drafts'
          ? 'Every saved draft from the last 90 days. Restore one to take a change back — your current draft stays in history.'
          : 'Every published version, and what changed between them. Roll back to republish an older one through its gate.'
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
            {!versionsQuery.isLoading && versions.length === 0 && (
              <p className="px-4 py-6 text-sm text-ink-3">
                No published versions yet. Publish this workflow to start its history.
              </p>
            )}
            {versions.map((version) => {
              const chip = statusChip(version);
              const isSelected = version.version === selectedVersion;
              const canRollBack = version.status === 'published' && !version.active;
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
                      </span>
                      <span className="mt-0.5 block text-sm text-ink-3">
                        {formatTimestamp(version.published_at)}
                        {version.published_by && <> · by {version.published_by}</>}
                      </span>
                    </span>
                    {version.eval_score != null && (
                      <span className="shrink-0 tabular-nums text-sm font-semibold text-ink-2">
                        {Math.round(version.eval_score * 100)}%
                      </span>
                    )}
                  </button>
                  {canRollBack && (
                    <div className="px-4 pb-3">
                      {confirming === version.version ? (
                        <div className="flex items-center gap-2">
                          <span className="text-sm text-ink-3">Republish v{version.version}?</span>
                          <span className="ml-auto" />
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => setConfirming(null)}
                            disabled={rollback.isPending}
                          >
                            Cancel
                          </Button>
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => rollback.mutate(version.version)}
                            disabled={rollback.isPending}
                          >
                            {rollback.isPending ? 'Rolling back…' : 'Confirm'}
                          </Button>
                        </div>
                      ) : (
                        <button
                          type="button"
                          className="text-sm font-medium text-brand-ink hover:underline"
                          onClick={() => setConfirming(version.version)}
                        >
                          Roll back to this version
                        </button>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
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
