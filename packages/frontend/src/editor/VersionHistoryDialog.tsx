/**
 * VersionHistoryDialog — P9.1 flow version history, diff and rollback.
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

import { Button } from '../components/ui/button';
import { fieldClass } from '../components/ui/input';
import { Modal } from '../components/ui/modal';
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
import type { FlowDefinition } from './types';

export interface VersionHistoryDialogProps {
  flowId: string;
  /** The unsaved canvas definition, offered as a compare base. */
  currentDraft: FlowDefinition | null;
  onClose: () => void;
  /** Fired after a successful rollback (a new candidate is now gating). */
  onRolledBack: () => void;
}

type CompareBase = number | 'draft';

function statusChip(version: FlowVersion): { text: string; className: string } {
  if (version.status === 'pending_gate')
    return { text: 'Gate running…', className: 'bg-warning-soft text-warning-ink' };
  if (version.status === 'blocked')
    return { text: 'Gate blocked', className: 'bg-critical-soft text-critical-ink' };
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
    return <p className="text-[12.5px] text-ink-3">Loading…</p>;
  }
  if (base === 'draft' && !currentDraft) {
    return <p className="text-[12.5px] text-ink-3">This workflow has no draft to compare against.</p>;
  }
  if (!diff) {
    return <p className="text-[12.5px] text-critical-ink">Couldn’t load this version.</p>;
  }
  if (isEmptyDiff(diff)) {
    return <p className="text-[12.5px] text-ink-3">No changes — these versions are identical.</p>;
  }

  return (
    <ul className="space-y-1 text-[12.5px] leading-relaxed">
      {diff.nodesAdded.map((n) => (
        <li key={`+n${n.id}`} className="text-good-ink">
          + Added step “{n.label}”
        </li>
      ))}
      {diff.nodesRemoved.map((n) => (
        <li key={`-n${n.id}`} className="text-critical-ink">
          − Removed step “{n.label}”
        </li>
      ))}
      {diff.nodesChanged.map((n) => {
        const parts: string[] = [];
        if (n.typeChanged) parts.push('type');
        if (n.nameChanged) parts.push('name');
        parts.push(...n.changedParams);
        return (
          <li key={`~n${n.id}`} className="text-ink-2">
            ± “{n.label}” — changed: {parts.join(', ')}
          </li>
        );
      })}
      {diff.connectionsAdded.map((c, i) => (
        <li key={`+c${i}`} className="text-good-ink">
          + Connected “{c.fromLabel}” → “{c.toLabel}”
        </li>
      ))}
      {diff.connectionsRemoved.map((c, i) => (
        <li key={`-c${i}`} className="text-critical-ink">
          − Removed link “{c.fromLabel}” → “{c.toLabel}”
        </li>
      ))}
    </ul>
  );
}

export function VersionHistoryDialog({
  flowId,
  currentDraft,
  onClose,
  onRolledBack,
}: VersionHistoryDialogProps) {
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
      description="Every published version, and what changed between them. Roll back to republish an older one through its gate."
      maxWidth={640}
      bodyClassName="p-0"
    >
      <div className="grid max-h-[70vh] grid-cols-[0.42fr_0.58fr] border-t border-hairline">
        {/* Version list */}
        <div className="max-h-[70vh] overflow-y-auto border-r border-hairline">
          {versionsQuery.isLoading && (
            <p className="px-4 py-6 text-[12.5px] text-ink-3">Loading…</p>
          )}
          {!versionsQuery.isLoading && versions.length === 0 && (
            <p className="px-4 py-6 text-[12.5px] text-ink-3">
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
                  'border-b border-hairline last:border-b-0',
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
                      <span className="text-[13.5px] font-semibold text-ink">
                        v{version.version}
                      </span>
                      <span
                        className={cn(
                          'rounded-full px-2 py-0.5 text-[11.5px] font-semibold',
                          chip.className,
                        )}
                      >
                        {chip.text}
                      </span>
                    </span>
                    <span className="mt-0.5 block text-[12px] text-ink-3">
                      {formatTimestamp(version.published_at)}
                      {version.published_by && <> · by {version.published_by}</>}
                    </span>
                  </span>
                  {version.eval_score != null && (
                    <span className="shrink-0 tabular-nums text-[12px] font-semibold text-ink-2">
                      {Math.round(version.eval_score * 100)}%
                    </span>
                  )}
                </button>
                {canRollBack && (
                  <div className="px-4 pb-3">
                    {confirming === version.version ? (
                      <div className="flex items-center gap-2">
                        <span className="text-[12px] text-ink-3">Republish v{version.version}?</span>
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
                          variant="soft"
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
                        className="text-[12px] font-medium text-brand-ink hover:underline"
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
            <p className="mb-3 rounded border border-critical-soft bg-critical-soft px-3 py-2 text-[12.5px] text-critical-ink">
              {friendlyRollbackError}
            </p>
          )}
          {selectedVersion == null ? (
            <p className="text-[12.5px] text-ink-3">
              Select a version to see what changed.
            </p>
          ) : (
            <>
              <div className="mb-3 flex items-center gap-2">
                <label className="text-[12.5px] text-ink-3" htmlFor="compare-base">
                  Compare v{selectedVersion} with
                </label>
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
    </Modal>
  );
}
